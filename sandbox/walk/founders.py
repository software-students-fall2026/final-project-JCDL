"""The founders a world starts with, as the walkthrough's measuring stick."""

import math

from adapters.expeditions import default_config, make_blob
from walk.decisions import BASE_STATS

HIDDEN = default_config()["blobs"]["hidden_ranges"]


def _bell(low, high):
    """Shares for each whole value from low to high, highest in the middle."""
    middle, width = (low + high) / 2, max(0.5, (high - low) / 6)
    weights = [
        math.exp(-0.5 * ((value - middle) / width) ** 2)
        for value in range(low, high + 1)
    ]
    return [weight / sum(weights) for weight in weights]


def distribution(decisions):
    """How likely each founder stat value is: a list of (value, share)."""
    low, high = decisions["f_lo"], decisions["f_hi"]
    values = range(low, high + 1)
    if decisions["f_shape"] == "bell":
        return list(zip(values, _bell(low, high)))
    return [(value, 1 / len(values)) for value in values]


def typical(decisions):
    """The stat value of a middling founder."""
    return (decisions["f_lo"] + decisions["f_hi"]) / 2


def share_at_least(decisions, level):
    """The share of founder stats at or above a level."""
    return sum(share for value, share in distribution(decisions) if value >= level)


def typical_blob(decisions):
    """A founder with the middle value in every base stat, and no luck."""
    return make_blob(**{stat: typical(decisions) for stat in BASE_STATS})


def roll(decisions, rng):
    """One founder, rolled the way the decisions say."""
    values, shares = zip(*distribution(decisions))
    stats = {stat: rng.choices(values, shares)[0] for stat in BASE_STATS}
    return make_blob(
        **stats,
        luck=rng.randint(*HIDDEN["luck"]),
        talent=rng.randint(*HIDDEN["talent"]),
    )
