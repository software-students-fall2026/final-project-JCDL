"""Tests for healing and fatigue recovery at home."""

import copy
import random
from datetime import datetime

import pytest

from engine import recovery
from engine.clock import StepContext
from engine.config import DEFAULT_CONFIG
from engine.features import FEATURES, load_features
from engine.registry import REGISTRY
from expeditions import rules

NOW = datetime(2026, 12, 12, 12, 0, 0)
HOUR = 3600


def _blob(**changes):
    """A hurt and tired adult at home with a limit of 10, as `blobs` stores it."""
    blob = {
        "world_id": "world-1",
        "stats_now": {"strength": 10, "speed": 10, "health": 10, "stamina": 10},
        "health_now": 4,
        "fatigue": 6,
        "location": "home",
        "alive": True,
    }
    blob.update(changes)
    return blob


def _add(db, **changes):
    """Store a blob and return its id."""
    return db.blobs.insert_one(_blob(**changes)).inserted_id


def _step(db, game_seconds=HOUR, config=None, world_id="world-1"):
    """What a tick step gets for one step of a world, with the default config."""
    return StepContext(
        db,
        {"_id": world_id},
        NOW,
        config or DEFAULT_CONFIG,
        1,
        game_seconds,
        random.Random(1),
    )


def _state(db, blob_id):
    """A stored blob's health and fatigue."""
    blob = db.blobs.find_one({"_id": blob_id})
    return blob["health_now"], blob["fatigue"]


def _count_writes(db, monkeypatch):
    """Record every update_one on blobs, and still do it."""
    writes = []
    real = db.blobs.update_one

    def update_one(*args, **kwargs):
        writes.append(args)
        return real(*args, **kwargs)

    monkeypatch.setattr(db.blobs, "update_one", update_one)
    return writes


# Health.


def test_a_hurt_blob_at_home_heals_at_the_heal_rules_rate(db):
    """With the default config, an hour at home gives back 0.0828 of 10 Health."""
    blob_id = _add(db)
    recovery.recover_at_home(_step(db))
    health, _ = _state(db, blob_id)
    assert health == pytest.approx(4 + HOUR * 0.0000023 * 10)
    assert health == rules.heal(_blob(), HOUR, DEFAULT_CONFIG)


def test_healing_adds_up_step_after_step(db):
    """Small steps are not rounded away: 60 one-minute steps heal a full hour."""
    blob_id = _add(db)
    for _ in range(60):
        recovery.recover_at_home(_step(db, game_seconds=60))
    health, _ = _state(db, blob_id)
    assert health == pytest.approx(4.0828)


def test_a_blob_with_regen_heals_faster(db):
    """Each point of Regen adds the config's bonus to the healing rate."""
    stats = {"strength": 10, "speed": 10, "health": 10, "stamina": 10, "regen": 5}
    plain = _add(db)
    regen = _add(db, stats_now=stats)
    recovery.recover_at_home(_step(db))
    gained = _state(db, plain)[0] - 4
    assert _state(db, regen)[0] - 4 == pytest.approx(gained * 1.5)


def test_health_never_rises_above_the_blobs_health(db):
    """A nearly healed blob stops exactly at stats_now.health."""
    blob_id = _add(db, health_now=9.99)
    recovery.recover_at_home(_step(db, game_seconds=10 * HOUR))
    assert _state(db, blob_id)[0] == 10


# Fatigue.


def test_a_tired_blob_at_home_recovers_at_the_home_rate(db):
    """With the default config, an hour at home takes away 1.8 of 10 Stamina."""
    blob_id = _add(db)
    recovery.recover_at_home(_step(db))
    _, fatigue = _state(db, blob_id)
    assert fatigue == pytest.approx(6 - HOUR * 0.00005 * 10)
    assert fatigue == rules.recover(_blob(), HOUR, DEFAULT_CONFIG)


def test_fatigue_never_falls_below_zero(db):
    """A blob that rests for longer than it needs ends at exactly 0."""
    blob_id = _add(db, fatigue=0.5)
    recovery.recover_at_home(_step(db, game_seconds=10 * HOUR))
    assert _state(db, blob_id)[1] == 0


def test_fatigue_goes_much_faster_than_health_comes_back(db):
    """Spec section 5: fatigue goes away quickly at home, health slowly."""
    blob_id = _add(db)
    recovery.recover_at_home(_step(db))
    health, fatigue = _state(db, blob_id)
    assert 6 - fatigue > 10 * (health - 4)


# Who the step leaves alone.


@pytest.mark.parametrize("location", ["travelling", "resting"])
def test_a_blob_that_is_away_is_left_to_the_trip_code(db, location):
    """Only blobs at home are healed and rested here (#58 does the others)."""
    blob_id = _add(db, location=location)
    recovery.recover_at_home(_step(db))
    assert _state(db, blob_id) == (4, 6)


def test_a_dead_blob_is_left_alone(db):
    """A dead blob keeps the health and fatigue it died with."""
    blob_id = _add(db, alive=False, location=None)
    still_home = _add(db, alive=False)
    recovery.recover_at_home(_step(db))
    assert _state(db, blob_id) == (4, 6)
    assert _state(db, still_home) == (4, 6)


def test_a_blob_of_another_world_is_left_alone(db):
    """The step changes only the world it was called for."""
    mine = _add(db)
    other = _add(db, world_id="world-2")
    recovery.recover_at_home(_step(db))
    assert _state(db, mine) != (4, 6)
    assert _state(db, other) == (4, 6)


# Writes.


def test_a_blob_that_changes_is_written_once_with_only_its_two_fields(db, monkeypatch):
    """One write per blob, and it sets nothing but health_now and fatigue."""
    blob_id = _add(db)
    writes = _count_writes(db, monkeypatch)
    recovery.recover_at_home(_step(db))
    assert len(writes) == 1
    assert writes[0][0] == {"_id": blob_id}
    assert set(writes[0][1]["$set"]) == {"health_now", "fatigue"}


def test_a_healthy_rested_blob_gets_no_write(db, monkeypatch):
    """A blob at full health with no fatigue has nothing to change."""
    blob_id = _add(db, health_now=10, fatigue=0)
    writes = _count_writes(db, monkeypatch)
    recovery.recover_at_home(_step(db))
    assert not writes
    assert _state(db, blob_id) == (10, 0)


def test_a_step_of_no_game_time_changes_nothing(db, monkeypatch):
    """A step that covers no game time heals nobody and writes nothing."""
    blob_id = _add(db)
    writes = _count_writes(db, monkeypatch)
    recovery.recover_at_home(_step(db, game_seconds=0))
    assert not writes
    assert _state(db, blob_id) == (4, 6)


def test_only_what_changed_is_written(db, monkeypatch):
    """A rested blob that is still hurt has only its health written."""
    blob_id = _add(db, fatigue=0)
    writes = _count_writes(db, monkeypatch)
    recovery.recover_at_home(_step(db))
    assert set(writes[0][1]["$set"]) == {"health_now"}
    assert _state(db, blob_id)[1] == 0


def test_negative_game_time_counts_as_none(db, monkeypatch):
    """Time never runs backwards, so a negative step hurts and tires nobody."""
    blob_id = _add(db)
    writes = _count_writes(db, monkeypatch)
    recovery.recover_at_home(_step(db, game_seconds=-HOUR))
    assert not writes
    assert _state(db, blob_id) == (4, 6)


def test_the_rates_come_from_the_config(db):
    """A config with other numbers heals and rests a blob at those numbers."""
    config = copy.deepcopy(DEFAULT_CONFIG)
    config["expeditions"]["healing"]["per_second"] = 0.0001
    config["expeditions"]["fatigue"]["home_recovery_per_second"] = 0.0001
    blob_id = _add(db)
    recovery.recover_at_home(_step(db, game_seconds=1000, config=config))
    assert _state(db, blob_id) == (pytest.approx(5), pytest.approx(5))


# Where the step sits.


def test_the_step_runs_after_ageing_and_before_love():
    """Order 15: healing uses the limits ageing just set (ageing is 10, love 20)."""
    assert "engine.recovery" in FEATURES
    load_features()
    orders = {step.name: step.order for step in REGISTRY.steps()}
    assert orders["recover_at_home"] == 15
    assert orders["age_blobs"] < orders["recover_at_home"] < orders["tend_love"]


# Together with ageing, in the order the engine runs them.


def _short_life():
    """A life of 500 seconds (elder from 400) and rates that are easy to read.

    A blob heals 1% of its Health and loses 1% of its Stamina in fatigue
    each second at home.
    """
    config = copy.deepcopy(DEFAULT_CONFIG)
    config["life"].update(
        {"child_seconds": 100, "adult_seconds": 300, "elder_seconds": 100}
    )
    config["blobs"]["age_curve"] = {"at_birth": 0.3, "at_death": 0.6}
    config["expeditions"]["healing"]["per_second"] = 0.01
    config["expeditions"]["fatigue"]["home_recovery_per_second"] = 0.01
    return config


def _whole_blob(**changes):
    """A hurt and tired blob with every field ageing reads."""
    fields = {
        "base": {"strength": 10, "speed": 10, "health": 10, "stamina": 10},
        "evolved": {},
        "age": 200,
        "life_stage": "adult",
        "love_level": "stranger",
        "expedition_id": None,
        "friends": [],
        "died_at": None,
        "death_cause": None,
    }
    fields.update(changes)
    return _blob(**fields)


def _age_then_recover(db, game_seconds=10):
    """Run ageing and recovery for one step, in the order the engine does."""
    load_features()
    ctx = _step(db, game_seconds=game_seconds, config=_short_life())
    for step in REGISTRY.steps():
        if step.name in ("age_blobs", "recover_at_home"):
            step.run(ctx)


def test_an_elder_rests_at_the_limits_ageing_just_set(db):
    """An elder whose stats fell to 8 this step heals and rests as a blob of 8."""
    blob_id = db.blobs.insert_one(
        _whole_blob(age=440, life_stage="elder", health_now=7.9, fatigue=5)
    ).inserted_id
    _age_then_recover(db)
    blob = db.blobs.find_one({"_id": blob_id})
    assert (blob["stats_now"]["health"], blob["stats_now"]["stamina"]) == (8.0, 8.0)
    # 10 seconds at 1% of 8 a second is 0.8: health stops at 8, fatigue loses 0.8.
    assert blob["health_now"] == 8.0
    assert blob["fatigue"] == pytest.approx(4.2)


def test_a_hurt_child_heals_on_top_of_what_growing_gave_it(db):
    """A child's health rises with its Health, and then it heals as well."""
    newborn = {"strength": 3.0, "speed": 3.0, "health": 3.0, "stamina": 3.0}
    blob_id = db.blobs.insert_one(
        _whole_blob(
            age=0, life_stage="child", stats_now=newborn, health_now=1.5, fatigue=0
        )
    ).inserted_id
    _age_then_recover(db, game_seconds=50)
    blob = db.blobs.find_one({"_id": blob_id})
    assert blob["stats_now"]["health"] == 6.5
    # Growing adds 3.5, and 50 seconds at 1% of 6.5 a second adds 3.25, which
    # would pass 6.5, so the child is fully healed.
    assert blob["health_now"] == 6.5


def test_a_blob_that_dies_of_old_age_this_step_is_not_rested(db):
    """Ageing runs first, so a blob that dies keeps the fatigue it died with."""
    blob_id = db.blobs.insert_one(
        _whole_blob(age=495, life_stage="elder", health_now=5, fatigue=3.1)
    ).inserted_id
    _age_then_recover(db)
    blob = db.blobs.find_one({"_id": blob_id})
    assert blob["alive"] is False
    assert (blob["health_now"], blob["fatigue"]) == (5, 3.1)


def test_a_beloved_blob_at_home_does_not_age_but_still_heals(db):
    """Being Beloved stops ageing at home, not healing or resting."""
    blob_id = db.blobs.insert_one(_whole_blob(love_level="beloved")).inserted_id
    _age_then_recover(db)
    blob = db.blobs.find_one({"_id": blob_id})
    assert blob["age"] == 200
    assert blob["health_now"] == pytest.approx(5)
    assert blob["fatigue"] == pytest.approx(5)
