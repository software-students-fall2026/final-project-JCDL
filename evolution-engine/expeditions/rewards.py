"""What a blob gains on an expedition (docs/game-spec.md, sections 10 and 12).

This file starts with the breakthrough chance, which the checkpoint odds in
expeditions/rules.py need. The rest of the rewards are added by #56.
"""

from expeditions.curves import evaluate
from genes import table


def rank_position(rank):
    """A rank as a number: 0 for a Rookie up to 6 for a Grandmaster."""
    return table.RANKS.index(rank)


def breakthrough_chance(blob, ready, config):
    """The chance of a breakthrough for a blob that lives, before luck and fatigue.

    Rarer for a blob far above the checkpoint, rarer at each rank, likelier
    with Talent, and never for a Grandmaster (rules 2 and 6, section 10).
    """
    if blob["rank"] == table.RANKS[-1]:
        return 0.0
    settings = config["expeditions"]["breakthrough"]
    chance = (
        evaluate(settings["curve"], ready)
        * evaluate(settings["rank_curve"], rank_position(blob["rank"]))
        * (1 + settings["talent_weight"] * blob["hidden"]["talent"])
    )
    return max(0.0, min(1.0, chance))
