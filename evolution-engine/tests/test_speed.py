"""Tests for the speed button: set_speed, rescaling and each world's own pace."""

import copy
from datetime import datetime, timedelta

import pytest

from engine import clock, speed
from engine.actions import handle_action
from engine.clock import world_config
from engine.config import DEFAULT_CONFIG
from engine.registry import Registry

NOW = datetime(2026, 12, 14, 12, 0, 0)


def _config(default_speed=1):
    config = copy.deepcopy(DEFAULT_CONFIG)
    config["time"]["speed"] = default_speed
    return config


@pytest.fixture(name="speed_registry")
def fixture_speed_registry():
    """A registry holding only the set_speed handler."""
    registry = Registry()
    registry.action_handler("set_speed")(speed.set_speed)
    return registry


def _world(add_world, **fields):
    """A world whose clock and player were last here at NOW, unless given."""
    fields.setdefault("last_seen_at", NOW)
    fields.setdefault("last_tick_at", NOW)
    return add_world(**fields)


def _set(db, add_action, registry, world, value, config=None):
    """Queue and handle a set_speed action. Returns its stored document."""
    action_id = add_action(
        "set_speed",
        user_id=world["user_id"],
        world_id=world["_id"],
        payload={"speed": value},
    )
    action = db.actions.find_one({"_id": action_id})
    handle_action(db, action, NOW, config or _config(), registry)
    return db.actions.find_one({"_id": action_id})


# The pure rules


def test_a_time_to_come_keeps_its_game_time_left():
    """An hour of game time left at 1x is twelve real seconds at 300x."""
    due = NOW + timedelta(hours=1)
    assert speed.rescaled(due, NOW, 1, 300) == NOW + timedelta(seconds=12)


def test_a_past_time_keeps_its_game_time_gone():
    """A blob that bred a game hour ago still bred a game hour ago."""
    bred = NOW - timedelta(seconds=12)
    assert speed.rescaled(bred, NOW, 300, 1) == NOW - timedelta(hours=1)


def test_a_world_with_no_speed_runs_at_the_default():
    """Null means config time.speed."""
    assert world_config(_config(5), {"speed": None})["time"]["speed"] == 5
    assert world_config(_config(5), {})["time"]["speed"] == 5
    assert world_config(_config(5), {"speed": 60})["time"]["speed"] == 60


def test_world_config_changes_only_the_speed():
    """Every other setting is the config's own."""
    config = _config()
    seen = world_config(config, {"speed": 300})
    assert seen["time"]["speed"] == 300
    assert seen["love"] is config["love"]
    assert config["time"]["speed"] == 1
    assert world_config(config, {"speed": None}) is config


# The set_speed handler


@pytest.mark.parametrize("bad", [2, "300", None, True, [300]])
def test_a_speed_that_is_not_a_choice_is_rejected(
    db, add_world, add_action, speed_registry, bad
):
    """Only the speeds in time.speed_choices can be picked."""
    world = _world(
        add_world,
    )
    done = _set(db, add_action, speed_registry, world, bad)
    assert done["status"] == "rejected"
    assert done["reason"] == speed.NOT_A_CHOICE
    assert "speed" not in db.worlds.find_one({"_id": world["_id"]})


def test_picking_a_speed_stores_it_and_rescales_every_timer(
    db, add_world, add_action, speed_registry
):
    """Trips and the rest between breedings keep their game time."""
    world = _world(
        add_world,
    )
    blob = db.blobs.insert_one(
        {
            "world_id": world["_id"],
            "alive": True,
            "last_bred_at": NOW - timedelta(hours=1),
        }
    ).inserted_id
    trip = db.expeditions.insert_one(
        {
            "world_id": world["_id"],
            "status": "running",
            "stretch_started_at": NOW - timedelta(hours=2),
            "next_change_at": NOW + timedelta(hours=2),
            "doomed_at": NOW + timedelta(hours=1),
        }
    ).inserted_id
    done = _set(db, add_action, speed_registry, world, 300)
    assert done["status"] == "done"
    assert db.worlds.find_one({"_id": world["_id"]})["speed"] == 300
    assert db.blobs.find_one({"_id": blob})["last_bred_at"] == NOW - timedelta(
        seconds=12
    )
    stored = db.expeditions.find_one({"_id": trip})
    assert stored["stretch_started_at"] == NOW - timedelta(seconds=24)
    assert stored["next_change_at"] == NOW + timedelta(seconds=24)
    # The doomed blob still dies halfway, before it reaches the checkpoint.
    assert stored["doomed_at"] == NOW + timedelta(seconds=12)


def test_times_are_rescaled_around_the_world_clock(
    db, add_world, add_action, speed_registry
):
    """The pivot is last_tick_at: game time up to it was counted at the old speed."""
    tick = NOW - timedelta(seconds=10)
    world = _world(add_world, last_tick_at=tick)
    trip = db.expeditions.insert_one(
        {
            "world_id": world["_id"],
            "status": "running",
            "next_change_at": tick + timedelta(hours=1),
        }
    ).inserted_id
    _set(db, add_action, speed_registry, world, 300)
    assert db.expeditions.find_one({"_id": trip})["next_change_at"] == tick + timedelta(
        seconds=12
    )


def test_a_finished_trip_and_a_dead_blob_are_left_alone(
    db, add_world, add_action, speed_registry
):
    """Only the times TIMERS names, of living blobs and running trips, move."""
    world = _world(
        add_world,
    )
    ended = NOW - timedelta(hours=5)
    blob = db.blobs.insert_one(
        {"world_id": world["_id"], "alive": False, "last_bred_at": ended}
    ).inserted_id
    trip = db.expeditions.insert_one(
        {"world_id": world["_id"], "status": "ended", "next_change_at": ended}
    ).inserted_id
    _set(db, add_action, speed_registry, world, 60)
    assert db.blobs.find_one({"_id": blob})["last_bred_at"] == ended
    assert db.expeditions.find_one({"_id": trip})["next_change_at"] == ended


def test_slowing_down_rescales_from_the_world_speed(
    db, add_world, add_action, speed_registry
):
    """The old speed is the world's own, not the config default."""
    world = _world(add_world, speed=60)
    trip = db.expeditions.insert_one(
        {
            "world_id": world["_id"],
            "status": "running",
            "next_change_at": NOW + timedelta(seconds=60),
        }
    ).inserted_id
    _set(db, add_action, speed_registry, world, 4)
    assert db.expeditions.find_one({"_id": trip})["next_change_at"] == NOW + timedelta(
        seconds=900
    )


def test_picking_the_same_speed_changes_nothing(
    db, add_world, add_action, speed_registry
):
    """A retried action finds the speed already set and never rescales twice."""
    world = _world(add_world, speed=300)
    due = NOW + timedelta(seconds=30)
    trip = db.expeditions.insert_one(
        {"world_id": world["_id"], "status": "running", "next_change_at": due}
    ).inserted_id
    done = _set(db, add_action, speed_registry, world, 300)
    assert done["status"] == "done"
    assert db.expeditions.find_one({"_id": trip})["next_change_at"] == due


def test_picking_the_default_stores_it_without_rescaling(
    db, add_world, add_action, speed_registry
):
    """A world at the default that picks the default now has its own speed."""
    world = _world(
        add_world,
    )
    due = NOW + timedelta(seconds=30)
    trip = db.expeditions.insert_one(
        {"world_id": world["_id"], "status": "running", "next_change_at": due}
    ).inserted_id
    _set(db, add_action, speed_registry, world, 1)
    assert db.worlds.find_one({"_id": world["_id"]})["speed"] == 1
    assert db.expeditions.find_one({"_id": trip})["next_change_at"] == due


def test_a_frozen_world_rescales_from_speed_one(
    db, add_world, add_action, speed_registry
):
    """At a speed of 0 a trip still got its times at speed 1 (trips._speed)."""
    config = _config(0)
    world = _world(
        add_world,
    )
    due = NOW + timedelta(seconds=30)
    trip = db.expeditions.insert_one(
        {"world_id": world["_id"], "status": "running", "next_change_at": due}
    ).inserted_id
    _set(db, add_action, speed_registry, world, 4, config)
    assert db.worlds.find_one({"_id": world["_id"]})["speed"] == 4
    assert db.expeditions.find_one({"_id": trip})["next_change_at"] == NOW + timedelta(
        seconds=7.5
    )


def test_the_handler_is_registered():
    """The real registry finds set_speed once the features load."""
    # pylint: disable=import-outside-toplevel
    from engine.features import load_features
    from engine.registry import REGISTRY

    load_features(["engine.speed"])
    assert "set_speed" in REGISTRY.handlers


# The clock runs each world at its own speed


def test_a_step_covers_game_time_at_the_world_speed(db, add_world):
    """Two real seconds at 300x are 600 game seconds."""
    registry = Registry()
    seen = []
    registry.tick_step(order=10)(seen.append)
    world = _world(
        add_world, speed=300, last_seen_at=NOW, last_tick_at=NOW - timedelta(seconds=2)
    )
    clock.advance_world(db, world, NOW, _config(), registry)
    assert sum(ctx.game_seconds for ctx in seen) == pytest.approx(600)
    assert all(ctx.config["time"]["speed"] == 300 for ctx in seen)


def test_the_cap_on_time_away_shrinks_with_the_world_speed(db, add_world):
    """At 300x the two-day cap is under ten real minutes."""
    away = NOW - timedelta(hours=1)
    world = _world(add_world, speed=300, last_seen_at=away, last_tick_at=away)
    plan = clock.resume_world(db, world, NOW, _config())
    cap = DEFAULT_CONFIG["time"]["away_cap_seconds"] / 300
    assert plan.end == away + timedelta(seconds=cap)
