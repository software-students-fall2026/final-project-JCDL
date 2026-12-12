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
# The Checkpoint result and Outcome values these functions read.
RESULTS = ("died", "grew", "breakthrough", "wild_mate")
DIED = "died"
TURNED_BACK = "turned_back"


def _settings(config):
    """The expeditions group of the config."""
    return config["expeditions"]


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
    settings = config["expeditions"]["breakthrough"]
    chance = (
        evaluate(settings["curve"], ready)
        * evaluate(settings["rank_curve"], rank_position(blob["rank"]))
        * (1 + settings["talent_weight"] * blob["hidden"]["talent"])
    )
    return max(0.0, min(1.0, chance))


def stat_growth(blob, checkpoint, config, rng, breakthrough=False):
    """How much each tested stat grows at a checkpoint (rules 1, 2, 8 and 9).

    A stat well below its recommended level grows most, one far above it
    hardly at all. Children grow faster, and a breakthrough multiplies it.
    One draw per recommended stat, made even for a stat the blob lacks.
    """
    settings = _settings(config)
    growth = settings["growth"]
    factor = 1.0
    if blob["life_stage"] == "child":
        factor *= growth["child_factor"]
    if breakthrough:
        factor *= settings["breakthrough"]["jump_factor"]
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
    share = _settings(config)["evolved"]["regen_health_share"]
    return (blob["health_now"] - damage) / most <= share


def new_evolved_stats(blob, checkpoint, damage, config, rng):
    """The evolved stats a blob gains at a checkpoint, and the value each starts at.

    `blob` is the blob as it arrived, before the damage. A blob that lives
    through a hazard it has no stat for may gain that stat. A blob the damage
    brought close to death may gain Regen. When Regen is both tested and
    earned by a near death, the larger chance counts. One draw per evolved
    stat, always all five (rule 6, section 4).
    """
    settings = _settings(config)["evolved"]
    gained = {}
    for stat in table.EVOLVED_STATS:
        draw = rng.random()
        if stat in blob["stats_now"]:
            continue
        chance = 0.0
        if checkpoint["recommended"].get(stat):
            chance = settings["gain_chance"]
        if stat == "regen" and _near_death(blob, damage, config):
            chance = max(chance, settings["regen_gain_chance"])
        if draw < chance:
            gained[stat] = settings["start_value"]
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
    growth = stat_growth(blob, checkpoint, config, rng, result == "breakthrough")
    evolved = new_evolved_stats(blob, checkpoint, outcome["damage"], config, rng)
    if result == "died":
        return {"gains": {}, "rank": blob["rank"]}
    if result == "wild_mate":
        return {"gains": evolved, "rank": blob["rank"]}
    rank = next_rank(blob["rank"]) if result == "breakthrough" else blob["rank"]
    return {"gains": {**growth, **evolved}, "rank": rank}


def stamina_growth(blob, checkpoints_cleared, outcome, config):
    """The Stamina a living blob gains from a whole trip (rule 5).

    Each checkpoint cleared adds some. A blob that turned back exhausted gains
    only a share of it, and a dead one none. `outcome` is the trip's Outcome
    string, not the dict face_checkpoint returns. `blob` is not used
    yet. It is in the signature ai/decisions.md lists, so a later rule can
    scale the gain by the blob without changing every caller.
    """
    del blob
    if outcome == DIED:
        return 0.0
    settings = _settings(config)["stamina"]
    gain = settings["per_checkpoint"] * checkpoints_cleared
    if outcome == TURNED_BACK:
        gain *= settings["exhausted_factor"]
    return gain
