"""Tests for mishaps: rare deaths by chance, at any age."""

import copy
import math
import random
from datetime import timedelta

import pytest
from bson import ObjectId
from test_ageing import NOW, _add, _blob, _events, _friend, _step
from test_trips import WOODS, _trip
from test_trips import _blob as _trip_blob
from test_trips import _config as _trip_config
from test_trips import _step as _trip_step
from test_trips import _world as _trip_world

from engine import mishaps, trips
from engine.actions import ActionContext
from engine.clock import StepContext
from engine.config import DEFAULT_CONFIG
from engine.features import FEATURES

DAY = 24 * 3600
# Ages in the short life of tests/test_ageing.py: a child, an adult, an elder.
AGES = {"child": 50, "adult": 200, "elder": 450}


def _config(child=0.005, adult=0.002, elder=0.02):
    """The default config, with the short life and these chances per day."""
    config = copy.deepcopy(DEFAULT_CONFIG)
    config["life"].update(
        {"child_seconds": 100, "adult_seconds": 300, "elder_seconds": 100}
    )
    config["mishaps"]["chance_per_day"] = {
        "child": child,
        "adult": adult,
        "elder": elder,
    }
    return config


def _rate(chance, seconds):
    """The steady rate per day behind a chance over `seconds`."""
    return -math.log(1 - chance) * DAY / seconds


# The pure rule.


def test_an_adult_is_least_likely_and_an_elder_most_likely():
    """Adult < child < elder, at the default chances."""
    config = _config()
    chances = {
        stage: mishaps.mishap_chance(_blob(age=age), DAY, config)
        for stage, age in AGES.items()
    }
    assert chances["adult"] < chances["child"] < chances["elder"]
    assert _rate(chances["adult"], DAY) == pytest.approx(0.002)
    assert _rate(chances["child"], DAY) == pytest.approx(0.005)
    assert _rate(chances["elder"], DAY) == pytest.approx(0.02)


def test_the_default_chances_are_small_and_ordered():
    """The agreed starting values: a mishap is rare at every age."""
    per_day = DEFAULT_CONFIG["mishaps"]["chance_per_day"]
    assert per_day["adult"] < per_day["child"] < per_day["elder"] <= 0.02
    assert DEFAULT_CONFIG["mishaps"]["away_share"] == 0.1


def test_a_beloved_blob_never_has_a_mishap():
    """At home or away, whatever its age or love."""
    config = _config(1, 1, 1)
    for location in ("home", "travelling"):
        blob = _blob(age=450, love_level="beloved", location=location, love=0)
        assert mishaps.mishap_chance(blob, DAY, config) == 0


@pytest.mark.parametrize("love, share", [(0, 1.0), (30, 0.56), (40, 0.21)])
def test_love_lowers_the_chance(love, share):
    """The chance's rate falls with the same shield that slows ageing."""
    config = _config()
    chance = mishaps.mishap_chance(_blob(love=love), DAY, config)
    assert _rate(chance, DAY) == pytest.approx(0.002 * share, rel=0.02)


def test_high_love_leaves_no_chance_at_all():
    """From 45 love a blob has no mishap."""
    assert mishaps.mishap_chance(_blob(love=45), DAY, _config(1, 1, 1)) == 0


def test_a_blob_away_has_a_tenth_of_the_chance():
    """An expedition has its own dangers, so a mishap there is much rarer."""
    config = _config()
    home = mishaps.mishap_chance(_blob(location="home"), DAY, config)
    away = mishaps.mishap_chance(_blob(location="travelling"), DAY, config)
    assert _rate(away, DAY) == pytest.approx(_rate(home, DAY) * 0.1)


def test_one_long_step_and_many_short_ones_give_the_same_chance():
    """The chance does not depend on how the day is cut into steps."""
    config = _config()
    blob = _blob(age=450)
    one_day = mishaps.mishap_chance(blob, DAY, config)
    one_hour = mishaps.mishap_chance(blob, 3600, config)
    assert 1 - (1 - one_hour) ** 24 == pytest.approx(one_day)


def test_no_game_time_gives_no_chance():
    """A step of no game time, or a frozen world, has no mishaps."""
    assert mishaps.mishap_chance(_blob(age=450), 0, _config(1, 1, 1)) == 0


def test_a_lifetime_with_no_love_rarely_ends_in_a_mishap():
    """About 4% of blobs that never get love have a mishap in a default life."""
    config = copy.deepcopy(DEFAULT_CONFIG)
    life = config["life"]
    blob = _blob(love=0)
    survive = 1.0
    for age, seconds in (
        (0, life["child_seconds"]),
        (life["child_seconds"], life["adult_seconds"]),
        (life["child_seconds"] + life["adult_seconds"], life["elder_seconds"]),
    ):
        blob["age"] = age
        survive *= 1 - mishaps.mishap_chance(blob, seconds, config)
    assert 0.02 < 1 - survive < 0.05


# The tick step.


def test_a_mishap_kills_the_blob_with_its_own_cause(db):
    """The death fields, the news and nothing else changed about the blob."""
    blob_id = _add(db, age=200, health_now=7.5)
    mishaps.mishaps(_step(db, game_seconds=DAY, config=_config(1e9, 1e9, 1e9)))
    blob = db.blobs.find_one({"_id": blob_id})
    assert (blob["alive"], blob["died_at"], blob["death_cause"]) == (
        False,
        NOW,
        "mishap",
    )
    assert (blob["location"], blob["expedition_id"], blob["friends"]) == (
        None,
        None,
        [],
    )
    assert (blob["age"], blob["health_now"]) == (200, 7.5)
    assert _events(db) == [("died", [blob_id], "mishap")]


def test_a_mishap_ends_the_blobs_friendships(db):
    """The friend loses the friendship, and the news tells of it."""
    friend = _add(db, love_level="beloved")
    unlucky = _add(db, friends=[_friend(friend)])
    db.blobs.update_one({"_id": friend}, {"$set": {"friends": [_friend(unlucky)]}})
    mishaps.mishaps(_step(db, game_seconds=DAY, config=_config(1e9, 1e9, 1e9)))
    assert db.blobs.find_one({"_id": friend})["friends"] == []
    assert db.blobs.find_one({"_id": friend})["alive"] is True
    assert _events(db) == [
        ("friendship_ended", [unlucky, friend], None),
        ("died", [unlucky], "mishap"),
    ]


def test_no_chance_means_no_mishap(db):
    """With every chance at 0 nobody dies."""
    ids = [_add(db, age=age) for age in AGES.values()]
    mishaps.mishaps(_step(db, game_seconds=100 * DAY, config=_config(0, 0, 0)))
    assert all(db.blobs.find_one({"_id": blob_id})["alive"] for blob_id in ids)
    assert _events(db) == []


def test_dead_blobs_and_other_worlds_are_left_alone(db):
    """Only the world's living blobs are rolled."""
    dead = _add(db, alive=False, location=None, death_cause="old_age")
    other = _add(db, world_id="world-2")
    mishaps.mishaps(_step(db, game_seconds=DAY, config=_config(1e9, 1e9, 1e9)))
    assert db.blobs.find_one({"_id": dead})["death_cause"] == "old_age"
    assert db.blobs.find_one({"_id": other})["alive"] is True


def test_the_same_step_gives_the_same_mishaps(db):
    """The rolls come from the step's seeded generator, in id order."""
    config = _config(0.5, 0.5, 0.5)

    def survivors(seed):
        db.blobs.delete_many({})
        db.events.delete_many({})
        for age in [200] * 20:
            _add(db, age=age)
        ctx = StepContext(
            db, {"_id": "world-1"}, NOW, config, 1, DAY, random.Random(seed)
        )
        mishaps.mishaps(ctx)
        return [blob["alive"] for blob in db.blobs.find().sort("_id", 1)]

    assert survivors(3) == survivors(3)
    assert 0 < sum(survivors(3)) < 20


def test_a_mishap_on_a_trip_ends_the_trip(db):
    """The blob dies out there, and the trip step closes its trip."""
    world = _trip_world(db)
    blob = _trip_blob(db, world)
    config = _trip_config(die=False)
    config["mishaps"]["chance_per_day"] = {"child": 1e9, "adult": 1e9, "elder": 1e9}
    # An action id of its own, so the trip tests' fixed ids are left alone.
    payload = {"blob_id": blob["_id"], "biome": WOODS, "checkpoint": 1}
    action = {"_id": ObjectId(), "type": "send_expedition", "payload": payload}
    trips.send_expedition(ActionContext(db, action, world, NOW, config))
    ctx = StepContext(db, world, NOW, config, 4, 600, random.Random(1))
    mishaps.mishaps(ctx)
    assert db.blobs.find_one({"_id": blob["_id"]})["death_cause"] == "mishap"
    _trip_step(db, world, NOW + timedelta(minutes=10), 600, config)
    trip = _trip(db, blob)
    assert (trip["status"], trip["outcome"]) == ("finished", "died")


def test_the_engine_loads_mishaps():
    """The module is a named feature."""
    assert "engine.mishaps" in FEATURES
