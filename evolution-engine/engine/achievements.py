"""Deity points: earning them through achievements, and opening a biome with them.

`award` is the one way any feature earns an achievement (game spec, section
11). Each achievement is earned once for each item it names (a checkpoint,
a rank, a generation number), or once per world when it names none. The
points it pays come from `config.deity.achievements` and are kept on the
entry, so later tuning does not change the past.
"""

from engine.actions import NOT_UNDERSTOOD, Rejected
from engine.events import add_event
from engine.registry import action_handler

ALREADY_OPEN = "That biome is already open."
TOO_FEW_POINTS = "There are not enough deity points for that."


def award(ctx, key, item=None, points=None):
    """Earn achievement `key` for `item` in the context's world, if not yet earned.

    `ctx` is a step's or a handler's context. `points` overrides the config's
    payment, for an achievement that pays more some times (such as every
    fifth generation). Returns the points paid, 0 when it was already earned.

    The entry and the points are written in one update that only matches a
    world without that entry, so an achievement is never paid twice. The
    news comes after it.
    """
    if points is None:
        points = ctx.config["deity"]["achievements"][key]
    entry = {"key": key, "item": item, "points": points, "earned_at": ctx.now}
    found = ctx.db.worlds.update_one(
        {
            "_id": ctx.world["_id"],
            "achievements": {"$not": {"$elemMatch": {"key": key, "item": item}}},
        },
        {"$push": {"achievements": entry}, "$inc": {"deity_points": points}},
    )
    if found.modified_count == 0:
        return 0
    ctx.world["deity_points"] = ctx.world.get("deity_points", 0) + points
    ctx.world["achievements"] = [*ctx.world.get("achievements", []), entry]
    add_event(ctx, "achievement", (), key)
    return points


@action_handler("open_biome")
def open_biome(ctx):
    """Spend deity points to open a biome for this world's expeditions."""
    biome = ctx.payload.get("biome")
    if biome not in ctx.config["expeditions"]["biomes"]:
        raise Rejected(NOT_UNDERSTOOD)
    world = ctx.db.worlds.find_one({"_id": ctx.world["_id"]})
    if biome in world.get("open_biomes", []):
        raise Rejected(ALREADY_OPEN)
    cost = ctx.config["deity"]["costs"]["open_biome"]
    if world.get("deity_points", 0) < cost:
        raise Rejected(TOO_FEW_POINTS)
    ctx.db.worlds.update_one(
        {"_id": world["_id"]},
        {"$push": {"open_biomes": biome}, "$inc": {"deity_points": -cost}},
    )
