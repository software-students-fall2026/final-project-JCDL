"""The player's speed button (data contract, `worlds.speed` and "Changing speed").

A player can run their own world faster or slower. The speed changes game
time only: every rule reads it through `config["time"]["speed"]`, which the
clock and the action queue set to the world's own speed (engine/clock.py,
`world_config`). How the blobs move on screen is the web app's and never
depends on it.

Times that wait on the clock are stored as real times, worked out at the
speed in force when they were set. So when the speed changes, each of them
is rescaled, `doomed_at` included, and the game time between it and the
world's clock stays the same: a blob halfway through a stretch is still
halfway through it, and a doomed blob still dies before the checkpoint.

The pivot is the world's clock, `last_tick_at`, not the real time now. Game
time up to `last_tick_at` was already counted at the old speed, and the clock
covers the rest at the new speed, so no stretch is counted at the wrong one.

Crash safety: the new speed is written before the times are rescaled, as
with a pause. A crash in between can lose a rescale, never apply it twice,
because a retried action finds the world already at its new speed.
"""

from engine.actions import Rejected
from engine.clock import TIMERS
from engine.registry import action_handler

NOT_A_CHOICE = "That speed is not one of the choices."


def rescaled(stored, pivot, old_speed, new_speed):
    """A stored real time moved so the game time between it and pivot is kept.

    Works the same for a time still to come and one already past.
    """
    return pivot + (stored - pivot) * (old_speed / new_speed)


def _is_choice(speed, choices):
    """Say whether the requested speed is one the config offers."""
    if isinstance(speed, bool) or not isinstance(speed, (int, float)):
        return False
    return speed in choices


def rescale_timers(db, world_id, pivot, old_speed, new_speed):
    """Rescale every waiting time of a world for its new speed, around pivot."""
    for collection, field, which in TIMERS:
        query = {"world_id": world_id, field: {"$ne": None}, **which}
        for document in db[collection].find(query, {field: 1}):
            moved = rescaled(document[field], pivot, old_speed, new_speed)
            db[collection].update_one(
                {"_id": document["_id"]}, {"$set": {field: moved}}
            )


@action_handler("set_speed")
def set_speed(ctx):
    """Run the world's clock at the speed the player picked.

    ctx.config already carries the world's current speed. Picking the speed
    the world already runs at changes nothing. A world whose old speed is 0
    or less was frozen, so no game time was counting down and its times keep
    the real time they have.
    """
    speed = ctx.payload.get("speed")
    if not _is_choice(speed, ctx.config["time"]["speed_choices"]):
        raise Rejected(NOT_A_CHOICE)
    old_speed = ctx.config["time"]["speed"]
    if speed == old_speed and ctx.world.get("speed") is not None:
        return
    ctx.db.worlds.update_one({"_id": ctx.world["_id"]}, {"$set": {"speed": speed}})
    if old_speed > 0 and speed != old_speed:
        pivot = ctx.world.get("last_tick_at") or ctx.now
        rescale_timers(ctx.db, ctx.world["_id"], pivot, old_speed, speed)
