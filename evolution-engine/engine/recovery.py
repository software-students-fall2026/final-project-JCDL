"""Healing and fatigue recovery at home (spec sections 5 and 6).

On every step a living blob at home gets some health back and loses some
fatigue. The two rules are `heal` and `recover` in expeditions/rules.py,
which the trip code uses for a blob that is away. This module only applies
them at home.
"""

from engine.registry import tick_step
from expeditions import rules

HOME = "home"
FIELDS = {"stats_now": 1, "health_now": 1, "fatigue": 1, "location": 1}


def recovered(blob, game_seconds, config):
    """The fields that change when a blob spends some game time at home.

    The values are not rounded: one step gives back so little that rounding
    would lose it. Empty when the blob is at full health with no fatigue.
    Time never runs backwards, so a negative time counts as none.
    """
    seconds = max(0.0, game_seconds)
    after = {
        "health_now": rules.heal(blob, seconds, config),
        "fatigue": rules.recover(blob, seconds, config),
    }
    return {key: value for key, value in after.items() if value != blob[key]}


# After ageing (10), so that healing uses the limits ageing just set and a
# blob that died this step is skipped. Before any step that brings a blob
# home from a trip, so that a blob is not healed twice for one step.
@tick_step(order=15)
def recover_at_home(ctx):
    """Heal and rest every living blob of the world that is at home."""
    query = {"world_id": ctx.world["_id"], "alive": True, "location": HOME}
    for blob in list(ctx.db.blobs.find(query, FIELDS)):
        changes = recovered(blob, ctx.game_seconds, ctx.config)
        if changes:
            ctx.db.blobs.update_one({"_id": blob["_id"]}, {"$set": changes})
