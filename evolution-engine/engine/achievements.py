"""Deity points: earning them through achievements, and opening a biome with them.

`award` is the one way any feature earns an achievement (game spec, section
11). Each achievement is earned once for each item it names (a checkpoint,
a rank, a generation number), or once per world when it names none. The
points it pays come from `config.deity.achievements` and are kept on the
entry, so later tuning does not change the past.

A payment in the config is a number, or it can depend on the item. A
mapping pays by the item itself (a rank). A list pays by a number: the one
at the end of the item when it has one (`whispering_woods:2` takes the
second entry), and otherwise how many times the world has earned that
achievement, this time included (the third evolved stat found takes the
third entry). A new generation pays by its place in its five.

`award_for_births` earns everything a birth can earn. The code that adds
children to a world calls it.
"""

from engine.actions import NOT_UNDERSTOOD, Rejected
from engine.events import add_event
from engine.registry import action_handler
from genes.table import EVOLVED_STATS

ALREADY_OPEN = "That biome is already open."
TOO_FEW_POINTS = "There are not enough deity points for that."


def payment(config, key, item=None, earned=0):
    """The deity points achievement `key` pays for `item`, from `config`.

    A number pays the same for every item. A list pays by the item's number
    after its last colon, counted from 1. An item with no number there takes
    the entry after the `earned` times the world has earned `key` before.
    The list's last entry pays for any number past its end. A mapping pays
    by the item, and 0 for an item it does not name.
    """
    pays = config["deity"]["achievements"][key]
    if isinstance(pays, list):
        end = str(item).rsplit(":", 1)[-1]
        number = int(end) if end.isdigit() else earned + 1
        return pays[min(max(number, 1), len(pays)) - 1]
    if isinstance(pays, dict):
        return pays.get(item, 0)
    return pays


def generation_payment(config, generation):
    """The deity points a new generation pays, from `config`.

    A list pays by the generation's place in its five, so its last entry
    pays for the fifth, the tenth and so on. A number pays that for every
    generation, and `new_generation_fifth`, when the config has it, for
    every fifth: the shape a config stored before the list has.
    """
    pays = config["deity"]["achievements"]
    each = pays["new_generation"]
    if isinstance(each, list):
        return each[(generation - 1) % len(each)]
    if generation % 5 == 0:
        return pays.get("new_generation_fifth", each)
    return each


def holds_every_evolved_stat(evolved):
    """Whether a blob's evolved stats, by key, are all the evolved stats there are."""
    return all(key in evolved for key in EVOLVED_STATS)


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
        before = sum(entry["key"] == key for entry in ctx.world.get("achievements", []))
        points = payment(ctx.config, key, item, before)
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


def award_for_births(ctx, children):
    """Earn what the birth of `children` can earn. Returns the points paid.

    Call it once for each breeding, after the children are stored, with the
    `blobs` documents of the children. It earns a new generation for each
    generation number not seen before (`generation_payment`), the first big
    mutation, the first blob to hold
    every evolved stat, and the Meadow full for the first time. The Meadow
    is full when its living blobs, those away included, fill its capacity.
    """
    paid = 0
    for generation in sorted({child["generation"] for child in children}):
        points = generation_payment(ctx.config, generation)
        paid += award(ctx, "new_generation", generation, points)
    if any(child["mutations"] for child in children):
        paid += award(ctx, "first_big_mutation")
    if any(holds_every_evolved_stat(child["evolved"]) for child in children):
        paid += award(ctx, "all_evolved_stats")
    if children:
        living = ctx.db.blobs.count_documents(
            {"world_id": ctx.world["_id"], "alive": True}
        )
        world = ctx.db.worlds.find_one({"_id": ctx.world["_id"]}, {"capacity": 1})
        if living >= world["capacity"]:
            paid += award(ctx, "meadow_full")
    return paid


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
