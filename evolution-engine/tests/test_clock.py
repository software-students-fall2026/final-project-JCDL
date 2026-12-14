"""Tests for each world's clock: steps, seeded rolls, the cap and the pause."""

from datetime import datetime, timedelta

from engine import clock
from engine.clock import plan_advance, split
from engine.config import DEFAULT_CONFIG
from engine.rng import rng_for
from engine.registry import Registry

NOW = datetime(2026, 12, 12, 12, 0, 0)
TIME = {
    "speed": 1,
    "away_cap_seconds": 2 * 24 * 3600,
    "resume_slack_seconds": 60,
    "max_step_seconds": 3600,
    "max_steps_per_tick": 50,
}
CAP = timedelta(seconds=TIME["away_cap_seconds"])


def _recording_registry():
    """A registry whose one step records what it was given."""
    registry = Registry()
    registry.seen = []

    @registry.tick_step(order=10)
    def record(ctx):
        registry.seen.append(ctx)

    return registry


# plan_advance: the pure rule


def test_a_player_who_is_here_moves_the_world_to_now():
    """While the player plays, the world runs from its last tick to now."""
    plan = plan_advance(
        NOW - timedelta(seconds=2), NOW - timedelta(seconds=1), NOW, TIME
    )
    assert plan == (NOW - timedelta(seconds=2), NOW, timedelta(0))


def test_a_player_away_less_than_the_cap_still_moves_the_world():
    """The world lives on while the player is away, up to the cap."""
    seen = NOW - timedelta(days=1)
    plan = plan_advance(NOW - timedelta(seconds=2), seen, NOW, TIME)
    assert plan.end == NOW
    assert plan.paused == timedelta(0)


def test_the_world_stops_at_the_cap():
    """Past the cap on time away the world goes no further."""
    seen = NOW - timedelta(days=3)
    plan = plan_advance(NOW - timedelta(days=2, hours=1), seen, NOW, TIME)
    assert plan.end == seen + CAP


def test_a_paused_world_stays_put():
    """Once at the cap, later wake-ups do not move it."""
    seen = NOW - timedelta(days=3)
    plan = plan_advance(seen + CAP, seen, NOW, TIME)
    assert plan.start == plan.end == seen + CAP


def test_a_returning_player_resumes_the_world_from_where_it_paused():
    """The paused time is skipped and reported, so timers can be shifted."""
    paused_at = NOW - timedelta(days=5)
    back = NOW - timedelta(seconds=1)
    plan = plan_advance(paused_at, back, NOW, TIME)
    assert plan.paused == back - paused_at
    assert (plan.start, plan.end) == (back, NOW)


def test_a_load_just_after_a_tick_is_not_a_pause():
    """A page load a few seconds after the last tick shifts nothing."""
    plan = plan_advance(
        NOW - timedelta(seconds=3), NOW - timedelta(seconds=1), NOW, TIME
    )
    assert plan.paused == timedelta(0)
    plan = plan_advance(NOW - timedelta(seconds=30), NOW, NOW, TIME)
    assert plan.paused == timedelta(0)


def test_a_world_without_a_player_is_frozen():
    """A world whose account is being deleted does not move."""
    plan = plan_advance(NOW - timedelta(hours=1), None, NOW, TIME)
    assert plan.start == plan.end


def test_split_makes_steps_no_longer_than_the_limit_in_game_time():
    """A long gap becomes several steps; game speed makes each step shorter."""
    start = NOW - timedelta(hours=2, minutes=30)
    assert split(start, NOW, TIME) == [
        start + timedelta(hours=1),
        start + timedelta(hours=2),
        NOW,
    ]
    fast = {**TIME, "speed": 3600}
    assert len(split(NOW - timedelta(seconds=3), NOW, fast)) == 3
    assert not split(NOW, NOW, TIME)


# advance_world: steps, seeds and storage


def test_each_wake_up_moves_last_tick_at_and_step(db, add_world):
    """A normal tick is one step, stored on the world."""
    world = add_world()
    assert clock.advance_world(db, world, NOW, DEFAULT_CONFIG, Registry()) == 1
    stored = db.worlds.find_one()
    assert (stored["last_tick_at"], stored["step"]) == (NOW, 1)


def test_a_step_gets_game_time_from_the_speed(db, add_world):
    """Two real seconds at speed 300 are 600 game seconds."""
    world = add_world()
    config = {**DEFAULT_CONFIG, "time": {**DEFAULT_CONFIG["time"], "speed": 300}}
    registry = _recording_registry()
    clock.advance_world(db, world, NOW, config, registry)
    (ctx,) = registry.seen
    assert (ctx.step, ctx.game_seconds, ctx.now) == (1, 600, NOW)


def test_the_same_seed_and_step_give_the_same_rolls(db, add_world):
    """A step's rolls come from the world's seed, the step number and the step's name."""
    registry = _recording_registry()
    for _ in range(2):
        clock.advance_world(db, add_world(), NOW, DEFAULT_CONFIG, registry)
    first, second = (ctx.rng.random() for ctx in registry.seen)
    assert first == second == rng_for(11, 1, "record").random()


def test_different_steps_roll_different_numbers(db, add_world):
    """The rolls of step 1 and step 2 differ."""
    two_hours_ago = NOW - timedelta(hours=2)
    world = add_world(last_seen_at=two_hours_ago, last_tick_at=two_hours_ago)
    registry = _recording_registry()
    clock.advance_world(db, world, NOW, DEFAULT_CONFIG, registry)
    rolls = [ctx.rng.random() for ctx in registry.seen]
    assert len(rolls) == 2
    assert rolls[0] != rolls[1]


def test_a_world_at_the_cap_runs_no_steps(db, add_world):
    """A paused world neither steps nor counts."""
    seen = NOW - timedelta(days=3)
    world = add_world(last_seen_at=seen, last_tick_at=seen + CAP, step=9)
    assert clock.advance_world(db, world, NOW, DEFAULT_CONFIG, Registry()) == 0
    assert db.worlds.find_one()["step"] == 9


def test_coming_back_shifts_the_waiting_timers_by_the_paused_time(db, add_world):
    """Rests and trips carry on as if the paused time never happened."""
    paused_at = NOW - timedelta(days=4)
    back = NOW - timedelta(seconds=1)
    world = add_world(last_seen_at=back, last_tick_at=paused_at)
    bred = paused_at - timedelta(hours=1)
    due = paused_at + timedelta(hours=1)
    db.blobs.insert_many(
        [
            {"world_id": world["_id"], "alive": True, "last_bred_at": bred},
            {"world_id": world["_id"], "alive": True, "last_bred_at": None},
            {"world_id": world["_id"], "alive": False, "last_bred_at": bred},
        ]
    )
    db.expeditions.insert_many(
        [
            {
                "world_id": world["_id"],
                "status": "running",
                "stretch_started_at": paused_at - timedelta(hours=2),
                "next_change_at": due,
            },
            {"world_id": world["_id"], "status": "finished", "next_change_at": None},
        ]
    )
    clock.advance_world(db, world, NOW, DEFAULT_CONFIG, Registry())
    shift = back - paused_at
    living = db.blobs.find_one({"alive": True, "last_bred_at": {"$ne": None}})
    assert living["last_bred_at"] == bred + shift
    assert db.blobs.find_one({"alive": False})["last_bred_at"] == bred
    running = db.expeditions.find_one({"status": "running"})
    assert running["next_change_at"] == due + shift
    assert running["stretch_started_at"] == paused_at - timedelta(hours=2) + shift
    stored = db.worlds.find_one()
    assert (stored["last_tick_at"], stored["step"]) == (NOW, 1)


def test_other_worlds_timers_are_not_shifted(db, add_world):
    """Only the returning player's world is shifted."""
    paused_at = NOW - timedelta(days=4)
    world = add_world(last_seen_at=NOW, last_tick_at=paused_at)
    other = add_world()
    bred = NOW - timedelta(hours=5)
    db.blobs.insert_one({"world_id": other["_id"], "alive": True, "last_bred_at": bred})
    clock.advance_world(db, world, NOW, DEFAULT_CONFIG, Registry())
    assert db.blobs.find_one()["last_bred_at"] == bred


def test_a_failing_step_is_skipped_and_the_clock_still_moves(db, add_world):
    """A broken step does not stop the world's clock."""
    registry = Registry()

    @registry.tick_step(order=10)
    def broken(_ctx):
        raise RuntimeError("bug")

    world = add_world()
    clock.advance_world(db, world, NOW, DEFAULT_CONFIG, registry)
    assert db.worlds.find_one()["step"] == 1


def test_a_world_whose_player_is_gone_does_not_move(db, add_world):
    """With no user document, the world is frozen."""
    world = add_world()
    db.users.delete_many({})
    assert clock.advance_world(db, world, NOW, DEFAULT_CONFIG, Registry()) == 0


def test_a_clock_running_ahead_never_moves_the_world_into_the_future():
    """A last_seen_at after now is treated as now."""
    plan = plan_advance(
        NOW - timedelta(seconds=2), NOW + timedelta(minutes=5), NOW, TIME
    )
    assert plan.end == NOW
    assert plan.paused == timedelta(0)


def test_a_speed_of_zero_freezes_the_world():
    """A speed of 0 or less moves nothing and divides by nothing."""
    plan = plan_advance(NOW - timedelta(hours=1), NOW, NOW, {**TIME, "speed": 0})
    assert plan.start == plan.end


def test_a_long_catch_up_is_spread_over_wake_ups(db, add_world):
    """At most max_steps_per_tick steps per wake-up; the rest come next time."""
    start = NOW - timedelta(hours=10)
    world = add_world(last_seen_at=start, last_tick_at=start)
    config = {
        **DEFAULT_CONFIG,
        "time": {**DEFAULT_CONFIG["time"], "max_steps_per_tick": 4},
    }
    assert clock.advance_world(db, world, NOW, config, Registry()) == 4
    stored = db.worlds.find_one()
    assert stored["last_tick_at"] == start + timedelta(hours=4)
    assert clock.advance_world(db, stored, NOW, config, Registry()) == 4


def test_a_crash_after_the_skip_never_shifts_twice(db, add_world, monkeypatch):
    """The clock is moved before the timers, so a retry finds no pause."""
    paused_at = NOW - timedelta(days=4)
    world = add_world(last_seen_at=NOW - timedelta(seconds=1), last_tick_at=paused_at)
    bred = paused_at - timedelta(hours=1)
    db.blobs.insert_one({"world_id": world["_id"], "alive": True, "last_bred_at": bred})

    def crash(*_args):
        raise RuntimeError("engine stopped")

    monkeypatch.setattr(clock, "shift_timers", crash)
    try:
        clock.advance_world(db, world, NOW, DEFAULT_CONFIG, Registry())
    except RuntimeError:
        pass
    monkeypatch.undo()
    clock.advance_world(db, db.worlds.find_one(), NOW, DEFAULT_CONFIG, Registry())
    assert db.blobs.find_one()["last_bred_at"] == bred


def test_a_step_is_saved_before_it_runs(db, add_world):
    """A step that crashes the engine is not rolled again with the same numbers."""
    registry = Registry()
    seen_steps = []

    @registry.tick_step(order=10)
    def look(ctx):
        seen_steps.append(ctx.db.worlds.find_one()["step"])

    clock.advance_world(db, add_world(), NOW, DEFAULT_CONFIG, registry)
    assert seen_steps == [1]


def test_a_world_at_speed_zero_does_not_crash(db, add_world):
    """A speed of 0 freezes the world in advance_world too, with no error."""
    world = add_world()
    config = {**DEFAULT_CONFIG, "time": {**DEFAULT_CONFIG["time"], "speed": 0}}
    assert clock.advance_world(db, world, NOW, config, Registry()) == 0
    assert not split(NOW, NOW, {**TIME, "speed": 0})


def test_a_world_that_ends_runs_no_more_steps(db, add_world):
    """Once a step ends the world, the rest of the catch-up does not run."""
    registry = Registry()
    seen = []

    @registry.tick_step(order=10)
    def end_the_world(ctx):
        seen.append(ctx.step)
        ctx.db.worlds.update_one(
            {"_id": ctx.world["_id"]}, {"$set": {"status": "ended"}}
        )

    @registry.tick_step(order=20)
    def never(ctx):
        seen.append(("never", ctx.step))

    world = add_world(
        last_tick_at=NOW - timedelta(hours=5), last_seen_at=NOW - timedelta(hours=6)
    )
    assert clock.advance_world(db, world, NOW, DEFAULT_CONFIG, registry) == 1
    assert seen == [1]


def test_the_cap_on_time_away_counts_game_time():
    """#82: at speed 300 the two game days run out after 576 real seconds."""
    seen = NOW - timedelta(days=1)
    plan = plan_advance(seen, seen, NOW, {**TIME, "speed": 300})
    assert plan.end == seen + timedelta(seconds=2 * 24 * 3600 / 300)
