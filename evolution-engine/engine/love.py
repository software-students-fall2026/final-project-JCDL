"""Love: the pool, fading love, love levels and giving love (spec section 8).

On every step a world's love pool refills up to its cap, and the love of
every living blob fades, at home or away. A blob's love level follows its
love between Stranger and Loved. Beloved is the god's choice: love alone
never reaches it, and a blob that has it keeps it. The `give_love` action
moves love from the pool to a blob at home.

This module only keeps `love` and `love_level` right. What each level does
for a blob (`config.love.level_effects`) is read by the code it helps:
lifespan, pairing and luck.

The rule functions at the top are pure. Only the tick step and the handler
touch MongoDB.

Crash safety, the rule engine/clock.py states: the state is written first and
the news last, so a crash can lose a `love_level_changed` event but never add
one twice.
"""

import math

from engine.actions import NO_BLOB_FOUND, Rejected
from engine.events import add_event
from engine.registry import action_handler, tick_step

HOUR = 60 * 60
HOME = "home"
STRANGER, BELOVED = "stranger", "beloved"
# The levels love alone reaches above Stranger, lowest first.
EARNED_LEVELS = ("liked", "cared_for", "loved")

BAD_AMOUNT = "Love has to be given in an amount above zero."
BLOB_DEAD = "That blob has died."
NOT_AT_HOME = "That blob is away. Love can only be given at home."
POOL_SHORT = "There is not enough love in the pool."


def _hours(game_seconds):
    """A step's game time in hours, never below zero."""
    return max(0.0, game_seconds) / HOUR


def refilled(pool, cap, game_seconds, config):
    """The love pool after a step of this length, never past the cap.

    A pool that is already at its cap or above it is left as it is, so
    refilling never takes love away.
    """
    if pool >= cap:
        return pool
    rate = max(0.0, config["love"]["refill_per_hour"])
    return min(cap, pool + rate * _hours(game_seconds))


def faded(love, game_seconds, config):
    """A blob's love after a step of this length, never below zero."""
    rate = max(0.0, config["love"]["fade_per_hour"])
    return max(0, love - rate * _hours(game_seconds))


def level_for(love, current_level, config):
    """The love level of a blob that holds this much love.

    A level starts exactly at its number in `config.love.level_starts`.
    Beloved is kept for life and is never reached from here.
    """
    if current_level == BELOVED:
        return BELOVED
    starts = config["love"]["level_starts"]
    level = STRANGER
    for name in EARNED_LEVELS:
        if love >= starts[name]:
            level = name
    return level


def gift_that_fits(love, amount, config):
    """The part of a gift a blob can still hold, up to `most_per_blob`."""
    return max(0, min(amount, config["love"]["most_per_blob"] - love))


def _is_amount(amount):
    """Whether a payload's amount is a real number above zero."""
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        return False
    return math.isfinite(amount) and amount > 0


def _set_love(ctx, blob, love, level):
    """Store a blob's love and level, then tell the player if the level changed."""
    ctx.db.blobs.update_one(
        {"_id": blob["_id"]}, {"$set": {"love": love, "love_level": level}}
    )
    if level != blob["love_level"]:
        add_event(ctx, "love_level_changed", [blob["_id"]], level)


@tick_step(order=20)
def tend_love(ctx):
    """Refill the world's love pool and fade the love of its living blobs.

    This runs after ageing, so a blob that died in this step is left alone,
    and before friends and pairing, so they see this step's love levels.
    Blobs are taken in the order of their ids.
    """
    world = ctx.world
    pool = refilled(world["love_pool"], world["love_cap"], ctx.game_seconds, ctx.config)
    if pool != world["love_pool"]:
        ctx.db.worlds.update_one({"_id": world["_id"]}, {"$set": {"love_pool": pool}})
    found = ctx.db.blobs.find(
        {"world_id": world["_id"], "alive": True}, {"love": 1, "love_level": 1}
    )
    for blob in list(found.sort("_id", 1)):
        love = faded(blob["love"], ctx.game_seconds, ctx.config)
        level = level_for(love, blob["love_level"], ctx.config)
        if (love, level) != (blob["love"], blob["love_level"]):
            _set_love(ctx, blob, love, level)


@action_handler("give_love")
def give_love(ctx):
    """Move love from the pool to a blob at home.

    Every check comes before the first write, so a rejection changes
    nothing. The blob is looked up by its id and the action's world
    together, so a blob of another world is never found.

    The pool must hold the whole amount. A blob takes only what it can still
    hold, and the pool pays only for that.

    The pool is written before the blob. If the engine stops between the two
    the player has lost that love, and no blob ever gets love for free.
    """
    payload = ctx.payload
    if "blob_id" not in payload:
        raise Rejected(NO_BLOB_FOUND)
    amount = payload.get("amount")
    if not _is_amount(amount):
        raise Rejected(BAD_AMOUNT)
    blob = ctx.db.blobs.find_one(
        {"_id": payload["blob_id"], "world_id": ctx.world["_id"]},
        {"love": 1, "love_level": 1, "location": 1, "alive": 1},
    )
    if blob is None:
        raise Rejected(NO_BLOB_FOUND)
    if not blob["alive"]:
        raise Rejected(BLOB_DEAD)
    if blob["location"] != HOME:
        raise Rejected(NOT_AT_HOME)
    pool = ctx.world["love_pool"]
    if pool < amount:
        raise Rejected(POOL_SHORT)

    given = gift_that_fits(blob["love"], amount, ctx.config)
    if given <= 0:
        return
    love = blob["love"] + given
    ctx.db.worlds.update_one(
        {"_id": ctx.world["_id"]}, {"$set": {"love_pool": pool - given}}
    )
    _set_love(ctx, blob, love, level_for(love, blob["love_level"], ctx.config))
