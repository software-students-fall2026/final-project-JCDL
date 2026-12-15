"""Each world's clock (data contract, `worlds.last_tick_at` and `step`).

On every wake-up the engine moves each active world from `last_tick_at`
towards now, one step at a time, and runs every registered tick step for
each step. Game time is real time multiplied by the world's speed:
`worlds.speed`, or `config.time.speed` while that is null.

The long-break rule (ai/decisions.md, "A 2-second tick, and the world pauses
after the cap on time away"):

- A world lives on while its player is away, for `time.away_cap_seconds`
  of game time after `users.last_seen_at`. Then it pauses.
- When the player comes back, the engine moves every stored time that waits
  on the clock forward by how long the world was paused, so nothing fires in
  one burst. TIMERS lists those fields.
- A world counts as paused only when the player came back more than
  `time.resume_slack_seconds` after its clock stopped. This also covers the
  engine being down while the player was playing: that time is skipped too,
  as if the world had been paused. If the engine is down while the player is
  away and the player comes back before it restarts, the whole gap is
  skipped, because only the latest `last_seen_at` is stored.
- The cap is in game seconds, so a faster clock reaches it sooner in real
  time (#82). The slack is real seconds. Changing
  `time.speed` changes the pace of every world with no speed of its own from
  the next step on, and times already stored keep the real time they were
  given. A player who changes their own world's speed goes through the
  `set_speed` action instead (engine/speed.py), which rescales those times.

Crash safety: the clock is written before anything that depends on it. The
paused time is skipped on the world before timers are shifted, so a crash can
lose a shift but never shift twice. A step's number is saved before its tick
steps run, so a crash can skip a step's rolls but never apply them twice.

One wake-up runs at most `time.max_steps_per_tick` steps per world, so a long
catch-up never holds up the action queue or other worlds. The rest follows on
the next wake-ups.

plan_advance decides how far a world moves. It is pure, so the rule can be
tested and tuned without a database.
"""

import logging
from datetime import datetime, timedelta
from typing import NamedTuple

from engine.rng import rng_for

LOG = logging.getLogger(__name__)

# Every stored time that waits on a world's clock: the collection, the field,
# and which documents of the world to shift. Add a row for a new timer.
TIMERS = (
    ("blobs", "last_bred_at", {"alive": True}),
    ("expeditions", "stretch_started_at", {"status": "running"}),
    ("expeditions", "next_change_at", {"status": "running"}),
    ("expeditions", "doomed_at", {"status": "running"}),
)


def world_speed(world, config):
    """How many game seconds pass in one real second in this world."""
    speed = world.get("speed")
    return config["time"]["speed"] if speed is None else speed


def world_config(config, world):
    """The config as this world sees it: `time.speed` is the world's own speed.

    Every rule reads the pace from `config["time"]["speed"]`, so handing it
    this copy is all a rule needs to run at the world's speed.
    """
    speed = world.get("speed")
    time_config = config.get("time")
    if speed is None or time_config is None or speed == time_config.get("speed"):
        return config
    return {**config, "time": {**time_config, "speed": speed}}


class Advance(NamedTuple):
    """How far a world moves this wake-up, in real time."""

    start: datetime
    end: datetime
    paused: timedelta


class StepContext(NamedTuple):
    """What a tick step gets for one world and one step.

    `now` is the real time at the end of the step. `game_seconds` is how much
    game time the step covers. `rng` is the step's own seeded generator: a
    step that rolls should take its own stream with `rng_for(world["seed"],
    step, "its name")` or use this one, never an unseeded one.
    """

    db: object
    world: dict
    now: object
    config: dict
    step: int
    game_seconds: float
    rng: object


def plan_advance(last_tick_at, last_seen_at, now, time_config):
    """Work out how far a world moves, and how long it was paused.

    last_seen_at is when the player last loaded the world, or None when the
    player is gone (an account being deleted), which freezes the world.
    """
    if last_seen_at is None or time_config["speed"] <= 0:
        return Advance(last_tick_at, last_tick_at, timedelta(0))
    # A clock running ahead must never move the world into the future.
    last_seen_at = min(last_seen_at, now)
    start = last_tick_at
    paused = timedelta(0)
    gap = last_seen_at - last_tick_at
    if gap > timedelta(seconds=time_config["resume_slack_seconds"]):
        paused = gap
        start = last_seen_at
    cap = time_config["away_cap_seconds"] / time_config["speed"]
    limit = last_seen_at + timedelta(seconds=cap)
    end = max(start, min(now, limit))
    return Advance(start, end, paused)


def split(start, end, time_config):
    """Split real time into steps of at most max_step_seconds of game time.

    Returns the end time of each step, at most max_steps_per_tick of them,
    and none when there is no time to cover (so a speed of 0 divides by
    nothing).
    """
    if start >= end:
        return []
    longest = timedelta(seconds=time_config["max_step_seconds"] / time_config["speed"])
    ends = []
    while start < end and len(ends) < time_config["max_steps_per_tick"]:
        start = min(end, start + longest)
        ends.append(start)
    return ends


def shift_timers(db, world_id, paused):
    """Move every waiting time of a world forward by the paused time."""
    for collection, field, which in TIMERS:
        query = {"world_id": world_id, field: {"$ne": None}, **which}
        for document in db[collection].find(query, {field: 1}):
            db[collection].update_one(
                {"_id": document["_id"]}, {"$set": {field: document[field] + paused}}
            )


def _run_steps(db, world_id, timing, config, steps):
    """Run every tick step for one step of one world. A failing step is skipped.

    timing is the step number and the real times it starts and ends. Returns
    False once the world has ended, and runs no further step for it.
    """
    step, started, ended = timing
    for registered in steps:
        world = db.worlds.find_one({"_id": world_id})
        if world is None or world["status"] != "active":
            return False
        seen = world_config(config, world)
        ctx = StepContext(
            db,
            world,
            ended,
            seen,
            step,
            (ended - started).total_seconds() * seen["time"]["speed"],
            rng_for(world["seed"], step, registered.name),
        )
        try:
            registered.run(ctx)
        except Exception:  # pylint: disable=broad-exception-caught
            LOG.exception("Step %s failed for world %s", registered.name, world_id)
    world = db.worlds.find_one({"_id": world_id}, {"status": 1})
    return world is not None and world["status"] == "active"


def resume_world(db, world, now, config):
    """Skip a paused world's paused time and shift its timers. Returns the plan.

    The loop calls this for every world before it handles the actions, so a
    timer a handler sets from `now` is never shifted by a pause that ended
    before it was set. advance_world calls it again, which then finds no
    pause.
    """
    config = world_config(config, world)
    user = db.users.find_one({"_id": world["user_id"]}, {"last_seen_at": 1})
    last_seen_at = None if user is None else user.get("last_seen_at")
    plan = plan_advance(world["last_tick_at"], last_seen_at, now, config["time"])
    if plan.start != world["last_tick_at"]:
        db.worlds.update_one(
            {"_id": world["_id"]}, {"$set": {"last_tick_at": plan.start}}
        )
    if plan.paused:
        shift_timers(db, world["_id"], plan.paused)
    return plan


def advance_world(db, world, now, config, registry):
    """Move one world's clock forward and run the tick steps. Returns the steps run."""
    plan = resume_world(db, world, now, config)
    steps = registry.steps()
    step = world["step"]
    previous = plan.start
    for ends in split(plan.start, plan.end, world_config(config, world)["time"]):
        step += 1
        db.worlds.update_one(
            {"_id": world["_id"]}, {"$set": {"last_tick_at": ends, "step": step}}
        )
        if not _run_steps(db, world["_id"], (step, previous, ends), config, steps):
            break
        previous = ends
    return step - world["step"]
