"""Deity points: earning them through achievements, and opening a biome with them.

`award` is the one way any feature earns an achievement (game spec, section
11). Each achievement is earned once for each item it names (a checkpoint,
a rank, a generation number), or once per world when it names none. The
points it pays come from `config.deity.achievements` and are kept on the
entry, so later tuning does not change the past.

A payment in the config is a number, or it can depend on the item: a list
pays by the number at the end of the item (`whispering_woods:2` takes the
second entry), and a mapping pays by the item itself (a rank).
"""

from engine.actions import NOT_UNDERSTOOD, Rejected
from engine.events import add_event
from engine.registry import action_handler

ALREADY_OPEN = "That biome is already open."
TOO_FEW_POINTS = "There are not enough deity points for that."


def payment(config, key, item=None):
    """The deity points achievement `key` pays for `item`, from `config`.

    A number pays the same for every item. A list pays by the item's number
    after its last colon, counted from 1, and its last entry pays for any
    number past its end. A mapping pays by the item, and 0 for an item it
    does not name.
    """
    pays = config["deity"]["achievements"][key]
    if isinstance(pays, list):
        number = int(str(item).rsplit(":", 1)[-1])
        return pays[min(number, len(pays)) - 1]
    if isinstance(pays, dict):
        return pays.get(item, 0)
    return pays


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
        points = payment(ctx.config, key, item)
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
