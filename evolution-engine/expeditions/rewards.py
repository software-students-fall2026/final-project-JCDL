"""What a blob gains on an expedition (docs/game-spec.md, sections 10 and 12).

Stat growth, rank, new evolved stats and Stamina. Each function is pure, and a
function that takes `rng` makes the same number of draws whatever the blob and
whatever the result, so the next draw from the same seed never depends on what
happened before. The checkpoint result names are the Checkpoint result values
in docs/data-contract.md.
"""

from expeditions.curves import evaluate
from genes import table

# Every stat a checkpoint can recommend, in the order the draws are made.
STAT_ORDER = table.BASE_STATS + table.EVOLVED_STATS
# The Checkpoint result values (data contract). `died` is also an Outcome.
DIED = "died"
GREW = "grew"
BREAKTHROUGH = "breakthrough"
WILD_MATE = "wild_mate"
RESULTS = (DIED, GREW, BREAKTHROUGH, WILD_MATE)


def settings(config):
    """The expeditions group of the config."""
    return config["expeditions"]


def clamp(value, low=0.0, high=1.0):
    """Keep a number between two bounds."""
    return max(low, min(high, value))


def _spread(rng, spread):
    """A factor within `spread` of 1, from one draw."""
    return 1 + spread * (2 * rng.random() - 1)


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
    group = settings(config)["breakthrough"]
    chance = (
        evaluate(group["curve"], ready)
        * evaluate(group["rank_curve"], rank_position(blob["rank"]))
        * (1 + group["talent_weight"] * blob["hidden"]["talent"])
    )
    return clamp(chance)


def stat_growth(blob, checkpoint, config, rng, breakthrough=False):
    """How much each tested stat grows at a checkpoint (rules 1, 2, 8 and 9).

    A stat well below its recommended level grows most, one far above it
    hardly at all. Children grow faster, and a breakthrough multiplies it.
    One draw per recommended stat, made even for a stat the blob lacks.
    """
    group = settings(config)
    growth = group["growth"]
    factor = 1.0
    if blob["life_stage"] == "child":
        factor *= growth["child_factor"]
    if breakthrough:
        factor *= group["breakthrough"]["jump_factor"]
    gains = {}
    for stat in STAT_ORDER:
        if stat not in checkpoint["recommended"]:
            continue
        spread = _spread(rng, growth["spread"])
        recommended = checkpoint["recommended"][stat]
        value = blob["stats_now"].get(stat)
        if value is None or recommended <= 0:
            continue
        amount = recommended * evaluate(growth["curve"], value / recommended)
        gains[stat] = max(0.0, amount * spread * factor)
    return gains


def next_rank(rank):
    """The rank one above, or the same rank for a Grandmaster (section 10)."""
    return table.RANKS[min(rank_position(rank) + 1, len(table.RANKS) - 1)]


def _near_death(blob, damage, config):
    """Whether the damage brought the blob down to its Regen threshold."""
    most = blob["stats_now"]["health"]
    if damage <= 0 or most <= 0:
        return False
    share = settings(config)["evolved"]["regen_health_share"]
    return (blob["health_now"] - damage) / most <= share


def new_evolved_stats(blob, checkpoint, damage, config, rng):
    """The evolved stats a blob gains at a checkpoint, and the value each starts at.

    `blob` is the blob as it arrived, before the damage. A blob that lives
    through a hazard it has no stat for may gain that stat. A blob the damage
    brought close to death may gain Regen. When Regen is both tested and
    earned by a near death, the larger chance counts. One draw per evolved
    stat, always all five (rule 6, section 4).
    """
    group = settings(config)["evolved"]
    gained = {}
    for stat in table.EVOLVED_STATS:
        draw = rng.random()
        if stat in blob["stats_now"]:
            continue
        chance = 0.0
        if checkpoint["recommended"].get(stat):
            chance = group["gain_chance"]
        if stat == "regen" and _near_death(blob, damage, config):
            chance = max(chance, group["regen_gain_chance"])
        if draw < chance:
            gained[stat] = group["start_value"]
    return gained


def checkpoint_gains(blob, checkpoint, outcome, config, rng):
    """What a blob gains from a checkpoint, given what face_checkpoint returned.

    Returns `{"gains": {...}, "rank": ...}`. `gains` mixes base and evolved
    keys; a key the blob has no evolved value for is a new stat. Every draw is made whatever the
    result: one per recommended stat for growth, then five for evolved stats.
    """
    result = outcome["result"]
    if result not in RESULTS:
        raise ValueError(f"unknown checkpoint result {result!r}")
    growth = stat_growth(blob, checkpoint, config, rng, result == BREAKTHROUGH)
    evolved = new_evolved_stats(blob, checkpoint, outcome["damage"], config, rng)
    if result == DIED:
        return {"gains": {}, "rank": blob["rank"]}
    if result == WILD_MATE:
        return {"gains": evolved, "rank": blob["rank"]}
    rank = next_rank(blob["rank"]) if result == BREAKTHROUGH else blob["rank"]
    return {"gains": {**growth, **evolved}, "rank": rank}


def stamina_growth(blob, checkpoints_cleared, outcome, config, exhausted=False):
    """The Stamina a living blob gains from a whole trip (rule 5).

    Each checkpoint cleared adds some. A blob that set off for home with its
    fatigue at its limit (`exhausted`) gains only a share of it, and a dead
    one none. `outcome` is the trip's Outcome string. `blob` is not used yet:
    it is in the signature ai/decisions.md lists, so a later rule can scale
    the gain by the blob without changing every caller.
    """
    del blob
    if outcome == DIED:
        return 0.0
    group = settings(config)["stamina"]
    gain = group["per_checkpoint"] * checkpoints_cleared
    if exhausted:
        gain *= group["exhausted_factor"]
    return gain
