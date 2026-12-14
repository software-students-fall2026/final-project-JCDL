"""What happens at and between checkpoints (docs/game-spec.md, section 12).

The checkpoint roll, damage, health, fatigue and travel time. Each function
says which of the spec's ten rules it carries out. The roll for a checkpoint
is made when the blob sets off towards it (`roll_on_departure`), and the
damage when it gets there (`land`).

Every function is pure. A function that takes `rng` makes the same number of
draws whatever the blob, so the next draw from the same seed never depends on
what happened before. Times are game seconds.
"""

from expeditions.curves import evaluate
from expeditions.rewards import (
    BREAKTHROUGH,
    DIED,
    GREW,
    WILD_MATE,
    breakthrough_chance,
    clamp,
    rank_position,
    settings,
)
from genes import table

# The order the roll checks the results in. Fixed, so a seed repeats.
ROLL_ORDER = (DIED, BREAKTHROUGH, WILD_MATE, GREW)


def checkpoint_at(biome, number, config):
    """The definition of checkpoint `number` (1 to 3) of a biome."""
    checkpoints = settings(config)["biomes"][biome]["checkpoints"]
    if not 1 <= number <= len(checkpoints):
        raise ValueError(f"{biome} has no checkpoint {number}")
    return checkpoints[number - 1]


def readiness(blob, checkpoint, config):
    """How ready a blob is for a checkpoint. 1.0 is exactly the recommended stats.

    The weighted average of each tested stat over its recommended level, each
    capped. A hazard the blob lacks counts as 0. Uses stats_now, so age is
    counted in (rules 1, 2, 6 and 8).
    """
    group = settings(config)["readiness"]
    total = weights = 0.0
    for key, level in checkpoint["recommended"].items():
        weight = group["hazard_weight"] if key in table.EVOLVED_STATS else 1.0
        ratio = blob["stats_now"].get(key, 0) / level if level > 0 else 1.0
        total += weight * min(ratio, group["ratio_cap"])
        weights += weight
    return total / weights if weights else 1.0


def tiredness(blob, config):
    """How much fatigue hurts: 0 until it passes a share of the limit, up to 1 (rule 5).

    A blob with no Stamina counts as at its limit.
    """
    stamina = blob["stats_now"]["stamina"]
    share = blob["fatigue"] / stamina if stamina > 0 else 1.0
    return clamp(evaluate(settings(config)["fatigue"]["hurt_curve"], share))


def luck_push(blob, config):
    """The push luck and love give toward good outcomes (rule 4)."""
    effects = config["love"]["level_effects"][blob["love_level"]]
    luck = blob["hidden"]["luck"] + effects["luck"]
    return settings(config)["odds"]["luck_weight"] * luck


def _ready_after_rank(blob, checkpoint, config):
    """Readiness, with rank making up part of any shortfall (rule 3)."""
    ready = readiness(blob, checkpoint, config)
    if ready < 1:
        curve = settings(config)["odds"]["rank_relief_curve"]
        relief = clamp(evaluate(curve, rank_position(blob["rank"])))
        ready += relief * (1 - ready)
    return ready


def checkpoint_odds(blob, checkpoint, room, config):
    """The chance of each result at a checkpoint. They add up to 1 (rules 1 to 6).

    `room` is how many more blobs the Meadow can hold. With no room there is
    no wild mate. Dying uses readiness lowered by fatigue, so a tired blob
    dies more easily. Breakthrough and wild mate use readiness before
    fatigue, which only scales them down.
    """
    odds = settings(config)["odds"]
    ready = _ready_after_rank(blob, checkpoint, config)
    tired = tiredness(blob, config)
    luck = luck_push(blob, config)
    rank_death = evaluate(odds["rank_death_curve"], rank_position(blob["rank"]))
    died = clamp(
        evaluate(odds["death_curve"], ready * (1 - tired)) * rank_death * (1 - luck)
    )
    alive = 1 - died
    boost = (1 - tired) * (1 + luck)
    breakthrough = alive * breakthrough_chance(blob, ready, config) * boost
    wild = 0.0
    if room > 0:
        wild = alive * clamp(evaluate(odds["wild_mate_curve"], ready)) * boost
    if breakthrough + wild > alive:
        scale = alive / (breakthrough + wild)
        breakthrough, wild = breakthrough * scale, wild * scale
    return {
        DIED: died,
        BREAKTHROUGH: breakthrough,
        WILD_MATE: wild,
        GREW: max(0.0, alive - breakthrough - wild),
    }


def roll_result(odds, rng):
    """Pick one result with one draw (rule 10)."""
    draw = rng.random()
    for result in ROLL_ORDER:
        draw -= odds[result]
        if draw < 0:
            return result
    return GREW


def checkpoint_damage(blob, checkpoint, config, rng):
    """The health a blob loses at a checkpoint. Two draws (rules 6 and 7).

    The less ready the blob, the more damage. At a checkpoint that tests
    Evasion, a blob with Evasion may avoid it all.
    """
    group = settings(config)["damage"]
    dodge_draw, spread_draw = rng.random(), rng.random()
    recommended = checkpoint["recommended"].get("evasion")
    evasion = blob["stats_now"].get("evasion")
    if recommended and evasion:
        dodge = clamp(evaluate(group["evasion_curve"], evasion / recommended))
        if dodge_draw < dodge:
            return 0.0
    ready = _ready_after_rank(blob, checkpoint, config) * (1 - tiredness(blob, config))
    spread = group["spread"] * (2 * spread_draw - 1)
    damage = checkpoint["damage"] * evaluate(group["curve"], ready) * (1 + spread)
    return max(0.0, damage)


def face_checkpoint(blob, checkpoint, room, config, rng):
    """What happens when a blob arrives: the result and the damage. Three draws.

    A blob the roll kills loses all its health. A blob the roll spares still
    dies if the damage takes the last of its health (rule 7).
    """
    result = roll_result(checkpoint_odds(blob, checkpoint, room, config), rng)
    damage = checkpoint_damage(blob, checkpoint, config, rng)
    if result == DIED:
        return {"result": DIED, "damage": blob["health_now"]}
    if damage >= blob["health_now"]:
        return {"result": DIED, "damage": blob["health_now"]}
    return {"result": result, "damage": damage}


def stretch_fatigue(biome, number, config):
    """The fatigue the stretch to checkpoint `number` adds (rule 5)."""
    checkpoint = checkpoint_at(biome, number, config)
    return checkpoint["fatigue"] * settings(config)["biomes"][biome]["fatigue_rate"]


def travel_seconds(blob, checkpoint, config, rng, known=False):
    """How long the stretch to a checkpoint takes. Faster with Speed. One draw.

    A stretch the blob already knows takes `known_path_factor` of the time.
    """
    group = settings(config)["travel"]
    spread = group["spread"] * (2 * rng.random() - 1)
    factor = evaluate(group["speed_curve"], blob["stats_now"]["speed"])
    if known:
        factor *= group["known_path_factor"]
    return max(0.0, checkpoint["travel_seconds"] * factor * (1 + spread))


def home_seconds(blob, biome, checkpoint, config, rng):
    """How long the way home from checkpoint `checkpoint` takes. One draw a stretch.

    As long as the stretches back to the Meadow, at the pace of a known path.
    """
    return sum(
        travel_seconds(blob, checkpoint_at(biome, number, config), config, rng, True)
        for number in range(checkpoint, 0, -1)
    )


def arrival_fatigue(blob, biome, number, config):
    """The fatigue a blob will have when it reaches checkpoint `number` (rule 5).

    Nothing is recovered while travelling. A blob pushed past its limit
    stays at its limit: its Stamina.
    """
    after = blob["fatigue"] + stretch_fatigue(biome, number, config)
    return min(after, blob["stats_now"]["stamina"])


def roll_on_departure(blob, biome, number, config, rng):
    """The roll for checkpoint `number`, made as the blob sets off. Two draws.

    Rolled with the fatigue the blob will have when it arrives. Returns the
    result and, for a blob the roll dooms, how far along the stretch it dies
    (from 0 up to 1). The second draw is made whatever the result.
    """
    arriving = {**blob, "fatigue": arrival_fatigue(blob, biome, number, config)}
    checkpoint = checkpoint_at(biome, number, config)
    result = roll_result(checkpoint_odds(arriving, checkpoint, 0, config), rng)
    share = rng.random()
    return {"result": result, "doom_share": share if result == DIED else None}


def land(blob, checkpoint, rolled, config, rng):
    """What happens when a blob reaches a checkpoint: the result and the damage.

    `rolled` is the result rolled as it set off. Two draws. A blob the roll
    spares still dies if the damage takes the last of its health (rule 7).
    """
    damage = checkpoint_damage(blob, checkpoint, config, rng)
    if rolled == DIED or damage >= blob["health_now"]:
        return {"result": DIED, "damage": blob["health_now"]}
    return {"result": rolled, "damage": damage}


def heal(blob, seconds, config):
    """The blob's health after healing for `seconds`. Faster with Regen (rule 7).

    Every blob heals, at home and away. Never above its Health.
    """
    group = settings(config)["healing"]
    most = blob["stats_now"]["health"]
    regen = blob["stats_now"].get("regen", 0)
    rate = group["per_second"] * (1 + group["regen_bonus"] * regen)
    return min(most, blob["health_now"] + seconds * rate * most)


def recover(blob, seconds, config):
    """The blob's fatigue after recovering for `seconds` (rule 5, sections 5 and 6).

    Quickly at home, slowly while waiting at a checkpoint, not at all while
    travelling. Never below 0. Reads `location`, so the wiring sets it (for
    example to `home` on arrival) before calling this.
    """
    group = settings(config)["fatigue"]
    rates = {
        "home": group["home_recovery_per_second"],
        "resting": group["rest_recovery_per_second"],
    }
    rate = rates.get(blob["location"], 0.0)
    return max(0.0, blob["fatigue"] - seconds * rate * blob["stats_now"]["stamina"])


def is_tired(blob, config):
    """Whether a blob's fatigue has passed the share where it starts to hurt."""
    stamina = blob["stats_now"]["stamina"]
    share = blob["fatigue"] / stamina if stamina > 0 else 1.0
    return share > settings(config)["fatigue"]["tired_share"]


def is_exhausted(blob):
    """Whether a blob's fatigue is at its limit, its Stamina (rule 5)."""
    return blob["fatigue"] >= blob["stats_now"]["stamina"]


def can_keep_going(expedition, config):
    """Whether there is a checkpoint beyond the one the blob waits at.

    Any blob may be sent on, however tired: the player decides (spec section
    12). After the last checkpoint the only choice is to come home.
    """
    biome = settings(config)["biomes"][expedition["biome"]]
    return expedition["checkpoint"] < len(biome["checkpoints"])
