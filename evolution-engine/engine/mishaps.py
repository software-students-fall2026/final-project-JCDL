"""Mishaps: rare deaths by chance, at any age (spec section 7).

Any living blob except a Beloved one can die in a mishap. The chance comes
from `config.mishaps`: a chance per game day for the blob's life stage (an
elder's is the highest, then a child's, and an adult's the lowest), lowered
by the blob's love (`love_shield`, the same protection that slows its
ageing) and cut to `away_share` of it while the blob is away. The engine
stores only the death cause `mishap`; the web app picks the reason the news
shows.

`mishap_chance` is pure. Only the tick step touches MongoDB.
"""

import math

from engine.ageing import BELOVED, die, life_stage, love_shield
from engine.registry import tick_step

MISHAP = "mishap"
HOME = "home"
DAY = 24 * 60 * 60


def mishap_chance(blob, game_seconds, config):
    """The chance that this blob has a mishap in a step of this length.

    The chance per day is treated as a steady rate, so one step of a day
    and twenty-four steps of an hour give the same chance in total, at any
    game speed.
    """
    if blob["love_level"] == BELOVED:
        return 0.0
    settings = config["mishaps"]
    rate = settings["chance_per_day"][life_stage(blob["age"], config, blob)]
    if blob["location"] != HOME:
        rate *= settings["away_share"]
    rate *= 1.0 - love_shield(blob.get("love", 0), config)
    return 1.0 - math.exp(-max(0.0, rate) * max(0.0, game_seconds) / DAY)


# After ageing (10), so a blob that died of old age has no mishap as well.
# Before trips (25), so a blob that dies away has its trip closed this step.
@tick_step(order=12)
def mishaps(ctx):
    """Roll every living blob of the world for a mishap.

    Blobs are taken in the order of their ids, and each gets one roll from
    the step's seeded generator, so the same world and step give the same
    mishaps.
    """
    found = ctx.db.blobs.find({"world_id": ctx.world["_id"], "alive": True})
    for blob in list(found.sort("_id", 1)):
        if ctx.rng.random() < mishap_chance(blob, ctx.game_seconds, ctx.config):
            die(ctx, blob, {}, MISHAP)
