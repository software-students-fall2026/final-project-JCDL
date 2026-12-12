"""Tests for the wake-up loop and starting the engine."""

from datetime import datetime, timedelta

import mongomock
import pytest
from pymongo.errors import ServerSelectionTimeoutError

from engine import __main__ as main_module
from engine import loop
from engine.config import DEFAULT_CONFIG
from engine.db import connect
from engine.registry import Registry

NOW = datetime(2026, 12, 12, 12, 0, 0)


def _registry_that_records():
    registry = Registry()
    registry.calls = []

    @registry.action_handler("name_blob")
    def handle(ctx):
        registry.calls.append(("action", ctx.action["_id"]))

    @registry.tick_step(order=10)
    def step(ctx):
        registry.calls.append(("step", ctx.world["_id"], ctx.config))

    return registry


def test_a_tick_handles_actions_before_moving_worlds(db, add_world):
    """A tick handles actions before moving worlds."""
    world = add_world()
    world_id = world["_id"]
    db.worlds.insert_one({"user_id": 2, "status": "ended"})
    db.config.insert_one({"_id": "config", "time": {"speed": 1}})
    action_id = db.actions.insert_one(
        {
            "user_id": world["user_id"],
            "world_id": world_id,
            "type": "name_blob",
            "payload": {},
            "created_at": NOW,
            "status": "pending",
        }
    ).inserted_id
    registry = _registry_that_records()
    loop.run_tick(db, NOW, registry)
    assert registry.calls[0] == ("action", action_id)
    assert registry.calls[1][:2] == ("step", world_id)
    assert registry.calls[1][2]["life"] == DEFAULT_CONFIG["life"]


def test_the_first_tick_stores_the_default_config(db, add_world):
    """The first tick stores the default config and plays by it."""
    add_world()
    registry = _registry_that_records()
    loop.run_tick(db, NOW, registry)
    assert registry.calls[0][2]["life"] == DEFAULT_CONFIG["life"]
    assert db.config.count_documents({}) == 1


def test_run_forever_wakes_up_on_the_interval(db, monkeypatch):
    """Run forever wakes up on the interval."""
    ticks, sleeps = [], []
    monkeypatch.setattr(loop, "run_tick", lambda *args: ticks.append(args))
    loop.run_forever(db, 2, Registry(), ticks=3, sleep=sleeps.append)
    assert len(ticks) == 3
    assert len(sleeps) == 3
    assert all(0 <= seconds <= 2 for seconds in sleeps)


def test_a_failed_tick_does_not_stop_the_loop(db, monkeypatch):
    """A failed tick does not stop the loop."""
    calls = []

    def broken(*args):
        calls.append(args)
        raise RuntimeError("database down")

    monkeypatch.setattr(loop, "run_tick", broken)
    loop.run_forever(db, 0, Registry(), ticks=2, sleep=lambda _: None)
    assert len(calls) == 2


def test_connect_reads_the_database_from_the_environment(monkeypatch):
    """Connect reads the database from the environment."""
    monkeypatch.setenv("MONGO_URI", "mongodb://example:27017")
    monkeypatch.setenv("MONGO_DBNAME", "blob_test")
    database = connect(mongomock.MongoClient)
    assert database.name == "blob_test"


def test_main_starts_the_loop_with_the_tick_from_the_environment(monkeypatch):
    """Main starts the loop with the tick from the environment."""
    seen = {}
    monkeypatch.setenv("TICK_SECONDS", "0.5")
    monkeypatch.setattr(main_module, "connect", lambda: "the-db")
    monkeypatch.setattr(
        main_module, "load_features", lambda: seen.setdefault("loaded", True)
    )

    def fake_run_forever(db, tick_seconds, ticks=None):
        seen.update(db=db, tick=tick_seconds, ticks=ticks)

    monkeypatch.setattr(main_module, "run_forever", fake_run_forever)
    main_module.main(ticks=1)
    assert seen == {"loaded": True, "db": "the-db", "tick": 0.5, "ticks": 1}


def test_a_failing_step_does_not_stop_other_worlds_or_steps(db, add_world):
    """One step failing for one world leaves every other step and world running."""
    add_world(n=1)
    add_world(n=2)
    registry = Registry()
    ran = []

    @registry.tick_step(order=10)
    def breaks_on_first(ctx):
        if ctx.world["n"] == 1:
            raise RuntimeError("bug")
        ran.append(("first", ctx.world["n"]))

    @registry.tick_step(order=20)
    def second(ctx):
        ran.append(("second", ctx.world["n"]))

    loop.advance_worlds(db, NOW, DEFAULT_CONFIG, registry)
    assert sorted(ran) == [("first", 2), ("second", 1), ("second", 2)]


def test_each_step_sees_what_the_step_before_changed(db, add_world):
    """A step reads the world fresh, after the earlier steps wrote to it."""
    add_world(count=0)
    registry = Registry()
    seen = []

    @registry.tick_step(order=10)
    def count(ctx):
        ctx.db.worlds.update_one({"_id": ctx.world["_id"]}, {"$inc": {"count": 1}})

    @registry.tick_step(order=20)
    def look(ctx):
        seen.append(ctx.world["count"])

    loop.advance_worlds(db, NOW, DEFAULT_CONFIG, registry)
    assert seen == [1]


def test_main_refuses_a_tick_of_zero(monkeypatch):
    """A zero or negative tick would spin the loop, so it is refused."""
    monkeypatch.setenv("TICK_SECONDS", "0")
    monkeypatch.setattr(main_module, "load_features", lambda: None)
    with pytest.raises(ValueError):
        main_module.main(ticks=1)


def test_advance_worlds_counts_the_active_worlds(db, add_world):
    """Every active world is moved, ended ones are left alone, broken ones not counted."""
    add_world()
    add_world()
    db.worlds.insert_one({"status": "ended"})
    db.worlds.insert_one({"status": "active"})
    assert loop.advance_worlds(db, NOW, DEFAULT_CONFIG, Registry()) == 2


def test_a_timer_an_action_sets_is_not_shifted_by_the_pause(db, add_world):
    """The pause is skipped before the actions, so a new timer keeps its time."""
    world = add_world(last_seen_at=NOW, last_tick_at=NOW - timedelta(days=3))
    due = NOW + timedelta(hours=3)
    registry = Registry()

    @registry.action_handler("send_expedition")
    def send(ctx):
        ctx.db.expeditions.insert_one(
            {
                "world_id": ctx.world["_id"],
                "status": "running",
                "stretch_started_at": ctx.now,
                "next_change_at": due,
            }
        )

    db.actions.insert_one(
        {
            "user_id": world["user_id"],
            "world_id": world["_id"],
            "type": "send_expedition",
            "payload": {},
            "created_at": NOW,
            "status": "pending",
        }
    )
    loop.run_tick(db, NOW, registry)
    trip = db.expeditions.find_one()
    assert (trip["stretch_started_at"], trip["next_change_at"]) == (NOW, due)
    assert db.actions.find_one()["status"] == "done"


def test_a_failing_queue_does_not_stop_the_clocks(db, add_world, monkeypatch):
    """If the actions cannot be handled, the worlds still move forward."""
    add_world()

    def fail(*_args, **_kwargs):
        raise ServerSelectionTimeoutError("database gone")

    monkeypatch.setattr(loop, "handle_pending", fail)
    loop.run_tick(db, NOW, Registry())
    assert db.worlds.find_one()["step"] == 1


def test_a_world_that_fails_to_resume_does_not_stop_the_others(
    db, add_world, monkeypatch
):
    """A world whose resume fails is logged and skipped."""
    add_world()

    def fail(*_args, **_kwargs):
        raise RuntimeError("broken world")

    monkeypatch.setattr(loop, "resume_world", fail)
    loop.resume_worlds(db, NOW, DEFAULT_CONFIG)
