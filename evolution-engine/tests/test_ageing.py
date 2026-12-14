"""Tests for ageing, life stages, death of old age and a world ending."""

import copy
import random
from datetime import datetime, timedelta

import pytest
from bson import ObjectId

from engine import ageing, friends, loop
from engine.actions import ActionContext
from engine.clock import StepContext, advance_world
from engine.config import DEFAULT_CONFIG
from engine.create_world import create_world
from engine.features import FEATURES, load_features
from engine.registry import REGISTRY, Registry

NOW = datetime(2026, 12, 12, 12, 0, 0)

# A short life, so the numbers are easy to read: child until 100, adult
# until 400, dead at 500.
CHILD_ENDS, ELDER_STARTS, LIFE_ENDS = 100, 400, 500


def _config(speed=1):
    """The default config with a short life and the given world speed."""
    config = copy.deepcopy(DEFAULT_CONFIG)
    config["life"] = {"child_seconds": 100, "adult_seconds": 300, "elder_seconds": 100}
    config["blobs"]["age_curve"] = {"at_birth": 0.3, "at_death": 0.6}
    config["time"]["speed"] = speed
    return config


def _blob(**changes):
    """A young adult at home with 10 in every base stat, as `blobs` stores it."""
    blob = {
        "world_id": "world-1",
        "base": {"strength": 10, "speed": 10, "health": 10, "stamina": 10},
        "evolved": {},
        "stats_now": {"strength": 10, "speed": 10, "health": 10, "stamina": 10},
        "age": 200,
        "life_stage": "adult",
        "health_now": 10,
        "fatigue": 0,
        "love_level": "stranger",
        "location": "home",
        "expedition_id": None,
        "friends": [],
        "alive": True,
        "died_at": None,
        "death_cause": None,
    }
    blob.update(changes)
    return blob


def _add(db, **changes):
    """Store a blob and return its id."""
    return db.blobs.insert_one(_blob(**changes)).inserted_id


def _friend(blob_id, strength=3.0, tier="acquaintances"):
    """One entry of a blob's `friends`, as the data contract stores it."""
    return {"blob_id": blob_id, "strength": strength, "tier": tier}


def _step(db, world_id="world-1", game_seconds=10, config=None):
    """What a tick step gets for one step of a world."""
    world = db.worlds.find_one({"_id": world_id}) or {"_id": world_id}
    return StepContext(
        db, world, NOW, config or _config(), 1, game_seconds, random.Random(1)
    )


def _events(db, world_id="world-1"):
    """A world's news as (type, blob_ids, detail), in the order it was added."""
    found = db.events.find({"world_id": world_id}).sort("_id", 1)
    return [(event["type"], event["blob_ids"], event["detail"]) for event in found]


# The pure rules.


def test_a_life_is_as_long_as_its_three_stages():
    """The lifespan is childhood, adulthood and the elder stage added up."""
    assert ageing.lifespan_seconds(_blob(), _config()) == LIFE_ENDS


@pytest.mark.parametrize(
    "age, stage",
    [
        (0, "child"),
        (CHILD_ENDS - 1, "child"),
        (CHILD_ENDS, "adult"),
        (ELDER_STARTS - 1, "adult"),
        (ELDER_STARTS, "elder"),
        (LIFE_ENDS, "elder"),
    ],
)
def test_the_life_stage_follows_the_age(age, stage):
    """A stage starts at the exact age the one before it ends."""
    assert ageing.life_stage(age, _config()) == stage


@pytest.mark.parametrize(
    "age, share",
    [
        (0, 0.3),
        (50, 0.65),
        (CHILD_ENDS, 1.0),
        (250, 1.0),
        (ELDER_STARTS, 1.0),
        (450, 0.8),
        (LIFE_ENDS, 0.6),
    ],
)
def test_stats_rise_in_childhood_and_fall_as_an_elder(age, share):
    """The share of full strength at birth, halfway up, level, halfway down, at death."""
    assert ageing.age_factor(age, _blob(), _config()) == pytest.approx(share)


def test_a_life_with_no_elder_stage_ends_at_the_death_share():
    """With an elder stage of no length the fall still ends where the config says."""
    config = _config()
    config["life"]["elder_seconds"] = 0
    assert ageing.age_factor(ELDER_STARTS, _blob(), config) == pytest.approx(0.6)


def test_stats_now_covers_base_and_evolved_stats_the_blob_has():
    """Every stat is scaled, and an evolved stat the blob lacks stays missing."""
    blob = _blob(
        base={"strength": 12.5, "speed": 8, "health": 10, "stamina": 9.99},
        evolved={"regen": 5},
    )
    assert ageing.stats_at(blob, 0.5) == {
        "strength": 6.25,
        "speed": 4.0,
        "health": 5.0,
        "stamina": 5.0,
        "regen": 2.5,
    }
    assert "evasion" not in ageing.stats_at(blob, 0.5)


def test_an_adult_has_its_full_stats_unchanged():
    """At full strength stats_now is base and evolved exactly, with no rounding."""
    blob = _blob(base={"strength": 10.123, "speed": 8, "health": 10, "stamina": 9})
    blob["evolved"] = {"evasion": 3.456}
    assert ageing.stats_at(blob, 1.0) == {**blob["base"], "evasion": 3.456}


@pytest.mark.parametrize(
    "love_level, location, ages",
    [
        ("beloved", "home", False),
        ("beloved", "travelling", True),
        ("beloved", "resting", True),
        ("loved", "home", True),
    ],
)
def test_only_a_beloved_blob_at_home_stops_ageing(love_level, location, ages):
    """Time stands still for a Beloved blob at home, and for no one else."""
    blob = _blob(love_level=love_level, location=location)
    assert ageing.is_ageing(blob) is ages


def test_growing_older_reports_the_end_of_life():
    """A blob is at the end of its life once its age reaches its lifespan."""
    config = _config()
    _, died = ageing.grow_older(_blob(age=480), 19, config)
    assert died is False
    changes, died = ageing.grow_older(_blob(age=480), 50, config)
    assert died is True
    assert (changes["age"], changes["life_stage"]) == (LIFE_ENDS, "elder")
    assert changes["stats_now"]["strength"] == 6.0


@pytest.mark.parametrize(
    "value, old_limit, new_limit, health",
    [
        (5, 10, 10, 5),
        (12, 10, 10, 10),
        (3, 3, 6.5, 6.5),
        (4, 3, 6.5, 6.5),
        (1.5, 3, 6.5, 5.0),
        (10, 10, 6, 6),
        (11, 10, 6, 6),
        (7, 10, 6, 6),
        (5, 10, 6, 5),
        (0, 10, 6, 0),
        (0, 0, 6, 6),
    ],
)
def test_health_rises_with_its_limit_and_is_only_cut_down_to_it(
    value, old_limit, new_limit, health
):
    """A rise is added in full, a fall only cuts, and never above the new limit."""
    assert ageing.aged_health(value, old_limit, new_limit) == pytest.approx(health)


@pytest.mark.parametrize(
    "old_limit, new_limit", [(0.05, 0.21), (0.09, 0.34), (0.09, 0.41), (3.7, 4.4)]
)
def test_health_at_its_old_limit_lands_exactly_on_the_new_one(old_limit, new_limit):
    """Full health stays full to the last digit.

    Adding the rise instead leaves the first three pairs a hair under the limit.
    """
    assert ageing.aged_health(old_limit, old_limit, new_limit) == new_limit


# The tick steps, against the database.


def test_a_blob_ages_by_the_game_time_of_the_step(db):
    """One step adds its game seconds to the age and nothing else changes."""
    blob_id = _add(db, age=200)
    ageing.age_blobs(_step(db, game_seconds=10))
    blob = db.blobs.find_one({"_id": blob_id})
    assert (blob["age"], blob["life_stage"], blob["alive"]) == (210, "adult", True)
    assert blob["stats_now"] == blob["base"]
    assert _events(db) == []


@pytest.mark.parametrize("speed, aged", [(1, 2), (10, 20)])
def test_a_faster_world_ages_its_blobs_faster(db, add_world, speed, aged):
    """Two real seconds of clock age a blob by two game seconds times the speed."""
    world = add_world()
    blob_id = _add(db, world_id=world["_id"], age=200)
    registry = Registry()
    registry.tick_step(order=10)(ageing.age_blobs)
    advance_world(db, world, NOW, _config(speed), registry)
    assert db.blobs.find_one({"_id": blob_id})["age"] == pytest.approx(200 + aged)


def test_a_child_grows_up_into_an_adult(db):
    """Crossing the end of childhood gives full stats, full health and one event."""
    child = {"strength": 9.3, "speed": 9.3, "health": 9.3, "stamina": 9.3}
    blob_id = _add(db, age=90, life_stage="child", stats_now=child, health_now=9.3)
    ageing.age_blobs(_step(db, game_seconds=10))
    blob = db.blobs.find_one({"_id": blob_id})
    assert (blob["age"], blob["life_stage"]) == (CHILD_ENDS, "adult")
    assert blob["stats_now"] == blob["base"]
    assert blob["health_now"] == 10
    assert _events(db) == [("grew_up", [blob_id], "adult")]


def test_a_growing_child_has_rising_stats_and_no_event(db):
    """Inside childhood the stats rise and nothing is added to the news."""
    blob_id = _add(db, age=0, life_stage="child", health_now=3, evolved={"regen": 4})
    ageing.age_blobs(_step(db, game_seconds=50))
    blob = db.blobs.find_one({"_id": blob_id})
    assert blob["life_stage"] == "child"
    assert blob["stats_now"] == {
        "strength": 6.5,
        "speed": 6.5,
        "health": 6.5,
        "stamina": 6.5,
        "regen": 2.6,
    }
    assert blob["health_now"] == 6.5
    assert _events(db) == []


def test_an_adult_grows_old(db):
    """Crossing into the elder stage adds one grew_up event with the new stage."""
    blob_id = _add(db, age=395)
    ageing.age_blobs(_step(db, game_seconds=5))
    blob = db.blobs.find_one({"_id": blob_id})
    assert (blob["life_stage"], blob["stats_now"]) == ("elder", blob["base"])
    assert _events(db) == [("grew_up", [blob_id], "elder")]


def test_an_elder_weakens_and_its_health_and_fatigue_follow(db):
    """An elder's stats fall, and health and fatigue over the limit come down to it."""
    blob_id = _add(db, age=440, life_stage="elder", health_now=10, fatigue=9.5)
    ageing.age_blobs(_step(db, game_seconds=10))
    blob = db.blobs.find_one({"_id": blob_id})
    assert blob["stats_now"] == {
        "strength": 8.0,
        "speed": 8.0,
        "health": 8.0,
        "stamina": 8.0,
    }
    assert (blob["health_now"], blob["fatigue"]) == (8.0, 8.0)
    assert _events(db) == []


def test_a_child_at_full_health_stays_at_full_health_as_it_grows(db):
    """Step by step through childhood, health_now is exactly stats_now.health."""
    newborn = {"strength": 3.0, "speed": 3.0, "health": 3.0, "stamina": 3.0}
    blob_id = _add(db, age=0, life_stage="child", stats_now=newborn, health_now=3.0)
    seen = []
    for _ in range(10):
        ageing.age_blobs(_step(db, game_seconds=10))
        blob = db.blobs.find_one({"_id": blob_id})
        assert blob["health_now"] == blob["stats_now"]["health"]
        seen.append(blob["health_now"])
    assert seen == sorted(seen) and seen[0] == 3.7
    assert (blob["life_stage"], blob["health_now"]) == ("adult", 10)


def test_a_hurt_child_stays_hurt_by_the_same_points_while_it_grows(db):
    """A child 1.5 short of full health is still 1.5 short when its Health has risen."""
    blob_id = _add(db, age=0, life_stage="child", health_now=1.5, fatigue=0.75)
    ageing.age_blobs(_step(db, game_seconds=50))
    blob = db.blobs.find_one({"_id": blob_id})
    assert blob["stats_now"]["health"] == 6.5
    assert blob["health_now"] == pytest.approx(5.0)
    assert blob["fatigue"] == 0.75


def test_growing_up_never_tires_a_child(db):
    """Through childhood a rested child stays rested and a tired one gets no more tired."""
    rested = _add(db, age=0, life_stage="child", health_now=3.0, fatigue=0)
    tired = _add(db, age=0, life_stage="child", health_now=3.0, fatigue=3.0)
    for _ in range(10):
        ageing.age_blobs(_step(db, game_seconds=10))
        assert db.blobs.find_one({"_id": rested})["fatigue"] == 0
        assert db.blobs.find_one({"_id": tired})["fatigue"] == 3.0
    assert db.blobs.find_one({"_id": tired})["stats_now"]["stamina"] == 10


def test_a_healthy_elder_stays_at_full_health_as_its_health_falls(db):
    """An elder at 10 of 10 whose Health falls to 8 is at 8 of 8."""
    blob_id = _add(db, age=400, life_stage="elder", health_now=10, fatigue=0)
    ageing.age_blobs(_step(db, game_seconds=50))
    blob = db.blobs.find_one({"_id": blob_id})
    assert (blob["stats_now"]["health"], blob["health_now"]) == (8.0, 8.0)
    assert blob["fatigue"] == 0


def test_a_hurt_elder_under_its_new_limits_is_left_as_it_was(db):
    """An elder at 7 of 10 stays at 7 when its Health falls to 8, and so does fatigue."""
    blob_id = _add(db, age=400, life_stage="elder", health_now=7, fatigue=5)
    ageing.age_blobs(_step(db, game_seconds=50))
    blob = db.blobs.find_one({"_id": blob_id})
    assert (blob["stats_now"]["health"], blob["stats_now"]["stamina"]) == (8.0, 8.0)
    assert (blob["health_now"], blob["fatigue"]) == (7, 5)


def test_a_stat_gained_as_a_child_adds_only_what_age_adds(db):
    """The rise comes from the age, not the stored stats_now: no heal for a gained stat."""
    base = {"strength": 10, "speed": 10, "health": 12, "stamina": 12}
    stored = {"strength": 3.0, "speed": 3.0, "health": 3.0, "stamina": 3.0}
    blob_id = _add(
        db,
        age=0,
        life_stage="child",
        base=base,
        stats_now=stored,
        health_now=3.0,
        fatigue=1,
    )
    ageing.age_blobs(_step(db, game_seconds=50))
    blob = db.blobs.find_one({"_id": blob_id})
    assert blob["stats_now"]["health"] == 7.8
    assert blob["health_now"] == pytest.approx(3.0 + (7.8 - 3.6))
    assert blob["fatigue"] == 1


def test_a_step_across_two_stages_moves_health_by_the_net_change(db):
    """A child that turns elder in one step gains what its Health gained overall."""
    blob_id = _add(db, age=90, life_stage="child", health_now=5, fatigue=9.5)
    ageing.age_blobs(_step(db, game_seconds=320))
    blob = db.blobs.find_one({"_id": blob_id})
    assert (blob["life_stage"], blob["stats_now"]["health"]) == ("elder", 9.6)
    assert blob["health_now"] == pytest.approx(5.3)
    assert blob["fatigue"] == 9.5


def test_a_stat_gained_since_the_last_step_does_not_heal_the_blob(db):
    """Only age moves health: a higher base Health leaves health_now alone."""
    base = {"strength": 10, "speed": 10, "health": 12, "stamina": 12}
    blob_id = _add(db, age=200, base=base, health_now=10, fatigue=4)
    ageing.age_blobs(_step(db, game_seconds=10))
    blob = db.blobs.find_one({"_id": blob_id})
    assert (blob["stats_now"]["health"], blob["stats_now"]["stamina"]) == (12, 12)
    assert (blob["health_now"], blob["fatigue"]) == (10, 4)


def test_a_blob_that_skips_a_stage_gets_one_event(db):
    """A step longer than adulthood takes a child straight to elder, with one event."""
    blob_id = _add(db, age=90, life_stage="child")
    ageing.age_blobs(_step(db, game_seconds=320))
    assert db.blobs.find_one({"_id": blob_id})["life_stage"] == "elder"
    assert _events(db) == [("grew_up", [blob_id], "elder")]


def test_a_beloved_blob_at_home_does_not_age(db):
    """A Beloved blob at home is left exactly as it was, even at the end of life."""
    blob_id = _add(db, age=499, life_stage="elder", love_level="beloved")
    before = db.blobs.find_one({"_id": blob_id})
    ageing.age_blobs(_step(db, game_seconds=50))
    assert db.blobs.find_one({"_id": blob_id}) == before
    assert _events(db) == []


def test_a_beloved_blob_on_an_expedition_ages(db):
    """Away from home a Beloved blob ages like any other."""
    blob_id = _add(db, age=200, love_level="beloved", location="travelling")
    ageing.age_blobs(_step(db, game_seconds=10))
    assert db.blobs.find_one({"_id": blob_id})["age"] == 210


def test_a_blob_dies_of_old_age_at_the_end_of_its_life(db):
    """Death sets the contract's death fields and adds one died event."""
    blob_id = _add(db, age=495, life_stage="elder", health_now=6.2, fatigue=3.1)
    ageing.age_blobs(_step(db, game_seconds=10))
    blob = db.blobs.find_one({"_id": blob_id})
    assert (blob["alive"], blob["died_at"], blob["death_cause"]) == (
        False,
        NOW,
        "old_age",
    )
    assert (blob["location"], blob["expedition_id"]) == (None, None)
    assert blob["friends"] == []
    assert (blob["age"], blob["life_stage"]) == (LIFE_ENDS, "elder")
    assert blob["stats_now"]["strength"] == 6.0
    assert _events(db) == [("died", [blob_id], "old_age")]


def test_a_dead_blob_keeps_health_and_fatigue_inside_its_last_stats(db):
    """The death write cuts health down to the last limit and leaves low fatigue alone."""
    blob_id = _add(db, age=495, life_stage="elder", health_now=6.2, fatigue=3.1)
    ageing.age_blobs(_step(db, game_seconds=10))
    blob = db.blobs.find_one({"_id": blob_id})
    assert blob["alive"] is False
    assert (blob["stats_now"]["health"], blob["stats_now"]["stamina"]) == (6.0, 6.0)
    assert blob["health_now"] == 6.0
    assert blob["fatigue"] == 3.1


def test_a_blob_that_dies_of_old_age_on_a_trip_is_no_longer_on_it(db):
    """A blob that dies away from home has no location and no expedition."""
    blob_id = _add(
        db, age=495, life_stage="elder", location="travelling", expedition_id="trip-1"
    )
    ageing.age_blobs(_step(db, game_seconds=10))
    blob = db.blobs.find_one({"_id": blob_id})
    assert (blob["alive"], blob["death_cause"]) == (False, "old_age")
    assert (blob["location"], blob["expedition_id"]) == (None, None)


def test_the_length_of_a_life_comes_from_one_function(db, monkeypatch):
    """A longer lifespan_seconds alone moves the death and stretches the fall."""
    monkeypatch.setattr(ageing, "lifespan_seconds", lambda _blob, _config: 600)
    blob_id = _add(db, age=495, life_stage="elder")
    ageing.age_blobs(_step(db, game_seconds=5))
    blob = db.blobs.find_one({"_id": blob_id})
    assert (blob["alive"], blob["age"]) == (True, 500)
    assert blob["stats_now"]["strength"] == 8.0
    ageing.age_blobs(_step(db, game_seconds=100))
    blob = db.blobs.find_one({"_id": blob_id})
    assert (blob["alive"], blob["age"]) == (False, 600)
    assert blob["stats_now"]["strength"] == 6.0


def test_a_death_ends_the_blobs_friendships(db):
    """Both sides lose the friendship, with one friendship_ended event per friend."""
    first = _add(db, age=200)
    second = _add(db, age=200)
    other = _add(db, age=200, friends=[_friend(first)])
    dying = _add(
        db, age=495, life_stage="elder", friends=[_friend(first), _friend(second)]
    )
    db.blobs.update_one(
        {"_id": first}, {"$set": {"friends": [_friend(dying), _friend(other)]}}
    )
    db.blobs.update_one({"_id": second}, {"$set": {"friends": [_friend(dying)]}})
    ageing.age_blobs(_step(db, game_seconds=10))
    assert db.blobs.find_one({"_id": dying})["friends"] == []
    assert db.blobs.find_one({"_id": first})["friends"] == [_friend(other)]
    assert db.blobs.find_one({"_id": second})["friends"] == []
    assert db.blobs.find_one({"_id": other})["friends"] == [_friend(first)]
    assert _events(db) == [
        ("friendship_ended", [dying, first], None),
        ("friendship_ended", [dying, second], None),
        ("died", [dying], "old_age"),
    ]


def test_two_friends_dying_together_end_their_friendship_once(db):
    """Friends that die in the same step add one friendship_ended, not two."""
    first = _add(db, age=495, life_stage="elder")
    second = _add(db, age=495, life_stage="elder", friends=[_friend(first)])
    db.blobs.update_one({"_id": first}, {"$set": {"friends": [_friend(second)]}})
    ageing.age_blobs(_step(db, game_seconds=10))
    assert _events(db) == [
        ("friendship_ended", [first, second], None),
        ("died", [first], "old_age"),
        ("died", [second], "old_age"),
    ]


def test_a_crash_after_the_death_is_written_never_repeats_the_news(db, monkeypatch):
    """The state is written first, so the next step adds nothing for a dead blob."""
    friend = _add(db, age=200)
    dying = _add(db, age=495, life_stage="elder", friends=[_friend(friend)])
    db.blobs.update_one({"_id": friend}, {"$set": {"friends": [_friend(dying)]}})

    def crash(*_args):
        raise RuntimeError("the engine stopped")

    monkeypatch.setattr(friends, "add_event", crash)
    with pytest.raises(RuntimeError):
        ageing.age_blobs(_step(db, game_seconds=10))
    monkeypatch.undo()
    assert db.blobs.find_one({"_id": dying})["alive"] is False
    assert db.blobs.find_one({"_id": friend})["friends"] == []
    ageing.age_blobs(_step(db, game_seconds=10))
    assert _events(db) == []


def test_a_crash_between_the_two_blob_writes_repairs_itself(db, monkeypatch):
    """Friends are cleaned first, so a crash never leaves a dead blob in a list."""
    friend = _add(db, age=200)
    dying = _add(db, age=495, life_stage="elder", friends=[_friend(friend)])
    db.blobs.update_one({"_id": friend}, {"$set": {"friends": [_friend(dying)]}})

    update_one = db.blobs.update_one

    def crash_on_the_death(query, update):
        if update["$set"].get("alive") is False:
            raise RuntimeError("the engine stopped")
        return update_one(query, update)

    monkeypatch.setattr(db.blobs, "update_one", crash_on_the_death)
    with pytest.raises(RuntimeError):
        ageing.age_blobs(_step(db, game_seconds=10))
    monkeypatch.undo()
    assert db.blobs.find_one({"_id": friend})["friends"] == []
    blob = db.blobs.find_one({"_id": dying})
    assert (blob["alive"], blob["friends"]) == (True, [_friend(friend)])
    assert _events(db) == []

    ageing.age_blobs(_step(db, game_seconds=10))
    blob = db.blobs.find_one({"_id": dying})
    assert (blob["alive"], blob["friends"]) == (False, [])
    assert db.blobs.find_one({"_id": friend})["friends"] == []
    assert _events(db) == [
        ("friendship_ended", [dying, friend], None),
        ("died", [dying], "old_age"),
    ]


def test_dead_blobs_and_other_worlds_are_left_alone(db):
    """A step changes only the living blobs of its own world."""
    dead = _add(db, age=300, alive=False, location=None, death_cause="expedition")
    elsewhere = _add(db, world_id="world-2", age=200)
    before = [db.blobs.find_one({"_id": blob_id}) for blob_id in (dead, elsewhere)]
    ageing.age_blobs(_step(db, game_seconds=10))
    after = [db.blobs.find_one({"_id": blob_id}) for blob_id in (dead, elsewhere)]
    assert after == before


def test_the_world_ends_when_no_blob_is_alive(db):
    """An active world with only dead blobs is ended, with one world_ended event."""
    db.worlds.insert_one({"_id": "world-1", "status": "active", "ended_at": None})
    _add(db, alive=False, location=None)
    ageing.end_empty_world(_step(db))
    world = db.worlds.find_one({"_id": "world-1"})
    assert (world["status"], world["ended_at"]) == ("ended", NOW)
    assert _events(db) == [("world_ended", [], None)]


def test_a_world_is_ended_before_its_ending_is_news(db, add_world, monkeypatch):
    """The state is written first, so a crash can never add world_ended twice."""
    world = add_world(ended_at=None)
    _add(db, world_id=world["_id"], alive=False, location=None)

    def crash(*_args):
        raise RuntimeError("the engine stopped")

    monkeypatch.setattr(ageing, "add_event", crash)
    with pytest.raises(RuntimeError):
        ageing.end_empty_world(_step(db, world["_id"]))
    monkeypatch.undo()
    stored = db.worlds.find_one({"_id": world["_id"]})
    assert (stored["status"], stored["ended_at"]) == ("ended", NOW)

    registry = Registry()
    registry.tick_step(order=90)(ageing.end_empty_world)
    advance_world(db, stored, NOW + timedelta(seconds=2), _config(), registry)
    assert _events(db, world["_id"]) == []


def test_the_world_goes_on_while_one_blob_lives(db):
    """One living blob keeps the world active, whatever happened to the others."""
    db.worlds.insert_one({"_id": "world-1", "status": "active", "ended_at": None})
    _add(db, alive=False, location=None)
    _add(db, location="travelling")
    ageing.end_empty_world(_step(db))
    world = db.worlds.find_one({"_id": "world-1"})
    assert (world["status"], world["ended_at"]) == ("active", None)
    assert _events(db) == []


def test_a_world_with_no_blobs_yet_is_not_ended(db):
    """A world still waiting for its founders is left alone."""
    db.worlds.insert_one({"_id": "world-1", "status": "active", "ended_at": None})
    _add(db, world_id="world-2", alive=False, location=None)
    ageing.end_empty_world(_step(db))
    assert db.worlds.find_one({"_id": "world-1"})["status"] == "active"
    assert _events(db) == []


def test_the_last_death_ends_the_world_in_the_same_step(db, add_world):
    """The clock runs both steps in order, and stops the world once it has ended."""
    world = add_world(ended_at=None)
    blob_id = _add(db, world_id=world["_id"], age=499, life_stage="elder")
    registry = Registry()
    registry.tick_step(order=90)(ageing.end_empty_world)
    registry.tick_step(order=10)(ageing.age_blobs)
    advance_world(db, world, NOW, _config(), registry)
    world = db.worlds.find_one({"_id": world["_id"]})
    assert (world["status"], world["ended_at"], world["step"]) == ("ended", NOW, 1)
    assert _events(db, world["_id"]) == [
        ("died", [blob_id], "old_age"),
        ("world_ended", [], None),
    ]


def test_the_engine_loads_ageing_and_runs_it_before_the_world_can_end():
    """The module is a named feature, and its steps run in the planned order."""
    assert "engine.ageing" in FEATURES
    load_features()
    names = [step.name for step in REGISTRY.steps()]
    assert names.index("age_blobs") < names.index("end_empty_world")
    orders = {step.name: step.order for step in REGISTRY.steps()}
    assert (orders["age_blobs"], orders["end_empty_world"]) == (10, 90)


def test_founders_live_their_whole_lives_and_the_world_ends(db):
    """End to end: a new world's founders grow old, die, and the world ends.

    The real loop runs with the default lifespan at 3600 times real speed, so
    one real second is one game hour and one step. The cap on time away is
    raised so the world never pauses. Founders start as adults within the
    first fifth of adulthood, so each turns elder and dies at its own time.
    """
    load_features()
    user_id = ObjectId()
    db.users.insert_one({"_id": user_id, "last_seen_at": NOW})
    db.config.insert_one(
        {
            "_id": "config",
            "time": {"speed": 3600, "away_cap_seconds": 30 * 24 * 3600},
            "friends": {"meet_chance_per_hour": 0},
            "breeding": {"pair_chance_per_hour": 0},
        }
    )
    action = {"_id": ObjectId(), "user_id": user_id, "type": "create_world"}
    world_id = create_world(ActionContext(db, action, None, NOW, DEFAULT_CONFIG), 5)
    start = {blob["_id"]: blob["age"] for blob in db.blobs.find()}
    assert all(24 * 3600 <= age <= 48 * 3600 for age in start.values())

    loop.run_tick(db, NOW + timedelta(seconds=50))
    loop.run_tick(db, NOW + timedelta(seconds=100))
    assert _events(db, world_id) == []
    for blob in db.blobs.find():
        assert blob["age"] == pytest.approx(start[blob["_id"]] + 100 * 3600)

    for seconds in (150, 200):
        loop.run_tick(db, NOW + timedelta(seconds=seconds))
    world = db.worlds.find_one({"_id": world_id})
    founders = list(db.blobs.find({"world_id": world_id}))
    assert len(founders) == 4
    for blob in founders:
        assert (blob["alive"], blob["death_cause"]) == (False, "old_age")
        assert blob["age"] == 7 * 24 * 3600
    assert world["status"] == "ended"
    assert world["ended_at"] == max(blob["died_at"] for blob in founders)
    kinds = sorted(kind for kind, _, _ in _events(db, world_id))
    assert kinds == sorted(["grew_up"] * 4 + ["died"] * 4 + ["world_ended"])
