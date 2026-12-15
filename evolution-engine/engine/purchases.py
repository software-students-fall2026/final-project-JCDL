"""Spending deity points: a bigger love pool, more room, and a Beloved blob.

These are three of the purchases in the game spec, section 11. Opening a
biome is in engine/achievements.py. Matchmake needs the code that adds
children to a world, so it comes with breeding.

Each handler checks every rule first. The points are then taken in one
update that only matches a world that still has enough, so a world never
goes below zero. What was bought is written in that same update when it is
on the world. A Beloved blob is written after the points, so if the engine
stops between the two the player has lost the points, and no blob is ever
made Beloved for free.
"""

from engine.achievements import TOO_FEW_POINTS, award
from engine.actions import NO_BLOB_FOUND, Rejected
from engine.events import add_event
from engine.love import BELOVED, HOME
from engine.registry import action_handler

LOVED = "loved"

BLOB_DEAD = "That blob has died."
ALREADY_BELOVED = "That blob is already Beloved."
NOT_LOVED = "Only a blob that is Loved can be made Beloved."
NOT_AT_HOME = "That blob is away. A blob can only be made Beloved at home."


def cost_of(config, purchase, bought=0):
    """The deity points `purchase` costs a world that has bought it `bought` times.

    A cost in the config is a number, or a mapping with `first` and `step`
    for one that rises by `step` each time it is bought.
    """
    cost = config["deity"]["costs"][purchase]
    if isinstance(cost, dict):
        return cost["first"] + cost["step"] * bought
    return cost


def room_added(config, expansions):
    """The room the next expansion adds to a Meadow expanded `expansions` times.

    Each expansion adds more than the last (`config.meadow`).
    """
    meadow = config["meadow"]
    return meadow["first_room"] + meadow["room_step"] * expansions


def spend(ctx, cost, gains=None):
    """Take `cost` deity points from the context's world, or reject the action.

    `gains` are world fields to raise in the same update, so the points and
    what they bought are never written apart.
    """
    changes = {"deity_points": -cost, **(gains or {})}
    found = ctx.db.worlds.update_one(
        {"_id": ctx.world["_id"], "deity_points": {"$gte": cost}},
        {"$inc": changes},
    )
    # matched, not modified: a purchase tuned to cost 0 changes nothing.
    if found.matched_count == 0:
        raise Rejected(TOO_FEW_POINTS)
    for key, amount in changes.items():
        ctx.world[key] = ctx.world.get(key, 0) + amount


@action_handler("raise_love_cap")
def raise_love_cap(ctx):
    """Spend deity points to raise the cap on the world's love pool.

    The pool itself is not filled: it refills up to the new cap over time.
    """
    raises = ctx.world.get("love_cap_raises", 0)
    spend(
        ctx,
        cost_of(ctx.config, "raise_love_cap", raises),
        {"love_cap": ctx.config["love"]["cap_raise"], "love_cap_raises": 1},
    )


@action_handler("expand_meadow")
def expand_meadow(ctx):
    """Spend deity points to make room for more blobs in the Meadow."""
    expansions = ctx.world.get("meadow_expansions", 0)
    spend(
        ctx,
        cost_of(ctx.config, "expand_meadow", expansions),
        {"capacity": room_added(ctx.config, expansions), "meadow_expansions": 1},
    )


@action_handler("make_beloved")
def make_beloved(ctx):
    """Spend deity points to make a Loved blob at home Beloved, for good.

    The blob is looked up by its id and the action's world together, so a
    blob of another world is never found.
    """
    if "blob_id" not in ctx.payload:
        raise Rejected(NO_BLOB_FOUND)
    blob = ctx.db.blobs.find_one(
        {"_id": ctx.payload["blob_id"], "world_id": ctx.world["_id"]},
        {"love_level": 1, "location": 1, "alive": 1},
    )
    if blob is None:
        raise Rejected(NO_BLOB_FOUND)
    if not blob["alive"]:
        raise Rejected(BLOB_DEAD)
    if blob["love_level"] == BELOVED:
        raise Rejected(ALREADY_BELOVED)
    if blob["love_level"] != LOVED:
        raise Rejected(NOT_LOVED)
    if blob["location"] != HOME:
        raise Rejected(NOT_AT_HOME)
    spend(ctx, cost_of(ctx.config, "make_beloved"))
    ctx.db.blobs.update_one({"_id": blob["_id"]}, {"$set": {"love_level": BELOVED}})
    add_event(ctx, "love_level_changed", [blob["_id"]], BELOVED)
    award(ctx, "first_beloved")
