"""What happens at and between checkpoints (docs/game-spec.md, section 12).

The checkpoint roll, damage, health, fatigue, travel time and whether a blob
carries on. Each function says which of the spec's ten rules it carries out.

Every function is pure. A function that takes `rng` makes the same number of
draws whatever the blob, so the next draw from the same seed never depends on
what happened before. Times are game seconds.
"""

from expeditions.curves import evaluate
from expeditions.rewards import breakthrough_chance
from genes import table

DIED = "died"
GREW = "grew"
BREAKTHROUGH = "breakthrough"
WILD_MATE = "wild_mate"
# The order the roll checks the results in. Fixed, so a seed repeats.
RESULTS = (DIED, BREAKTHROUGH, WILD_MATE, GREW)


def _clamp(value, low=0.0, high=1.0):
    """Keep a number between two bounds."""
    return max(low, min(high, value))


def _settings(config):
    """The expeditions group of the config."""
    return config["expeditions"]


def _rank_position(blob):
    """The blob's rank as a number: 0 for a Rookie up to 6 for a Grandmaster."""
    return table.RANKS.index(blob["rank"])


def checkpoint_at(biome, number, config):
    """The definition of checkpoint `number` (1 to 3) of a biome."""
    checkpoints = _settings(config)["biomes"][biome]["checkpoints"]
    if not 1 <= number <= len(checkpoints):
        raise ValueError(f"{biome} has no checkpoint {number}")
    return checkpoints[number - 1]


def readiness(blob, checkpoint, config):
    """How ready a blob is for a checkpoint. 1.0 is exactly the recommended stats.

    The weighted average of each tested stat over its recommended level, each
    capped. A hazard the blob lacks counts as 0. Uses stats_now, so age is
    counted in (rules 1, 2, 6 and 8).
    """
    settings = _settings(config)["readiness"]
    total = weights = 0.0
    for key, level in checkpoint["recommended"].items():
        weight = settings["hazard_weight"] if key in table.EVOLVED_STATS else 1.0
        ratio = blob["stats_now"].get(key, 0) / level if level > 0 else 1.0
        total += weight * min(ratio, settings["ratio_cap"])
        weights += weight
    return total / weights if weights else 1.0


def tiredness(blob, config):
    """How much fatigue hurts: 0 until it passes a share of the limit, up to 1 (rule 5).

    A blob with no Stamina counts as at its limit.
    """
    stamina = blob["stats_now"]["stamina"]
    share = blob["fatigue"] / stamina if stamina > 0 else 1.0
    return _clamp(evaluate(_settings(config)["fatigue"]["hurt_curve"], share))


def luck_push(blob, config):
    """The push luck and love give toward good outcomes (rule 4)."""
    effects = config["love"]["level_effects"][blob["love_level"]]
    luck = blob["hidden"]["luck"] + effects["luck"]
    return _settings(config)["odds"]["luck_weight"] * luck


def _ready_after_rank(blob, checkpoint, config):
    """Readiness, with rank making up part of any shortfall (rule 3)."""
    ready = readiness(blob, checkpoint, config)
    if ready < 1:
        curve = _settings(config)["odds"]["rank_relief_curve"]
        relief = _clamp(evaluate(curve, _rank_position(blob)))
        ready += relief * (1 - ready)
    return ready


def checkpoint_odds(blob, checkpoint, room, config):
    """The chance of each result at a checkpoint. They add up to 1 (rules 1 to 6).

    `room` is how many more blobs the Meadow can hold. With no room there is
    no wild mate. Dying uses readiness lowered by fatigue, so a tired blob
    dies more easily. Breakthrough and wild mate use readiness before
    fatigue, which only scales them down.
    """
    odds = _settings(config)["odds"]
    ready = _ready_after_rank(blob, checkpoint, config)
    tired = tiredness(blob, config)
    luck = luck_push(blob, config)
    rank_death = evaluate(odds["rank_death_curve"], _rank_position(blob))
    died = _clamp(
        evaluate(odds["death_curve"], ready * (1 - tired)) * rank_death * (1 - luck)
    )
    alive = 1 - died
    boost = (1 - tired) * (1 + luck)
    breakthrough = alive * breakthrough_chance(blob, ready, config) * boost
    wild = 0.0
    if room > 0:
        wild = alive * _clamp(evaluate(odds["wild_mate_curve"], ready)) * boost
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
    for result in RESULTS:
        draw -= odds[result]
        if draw < 0:
            return result
    return GREW


def checkpoint_damage(blob, checkpoint, config, rng):
    """The health a blob loses at a checkpoint. Two draws (rules 6 and 7).

    The less ready the blob, the more damage. At a checkpoint that tests
    Evasion, a blob with Evasion may avoid it all.
    """
    settings = _settings(config)["damage"]
    dodge_draw, spread_draw = rng.random(), rng.random()
    recommended = checkpoint["recommended"].get("evasion")
    evasion = blob["stats_now"].get("evasion")
    if recommended and evasion:
        dodge = _clamp(evaluate(settings["evasion_curve"], evasion / recommended))
        if dodge_draw < dodge:
            return 0.0
    ready = _ready_after_rank(blob, checkpoint, config) * (1 - tiredness(blob, config))
    spread = settings["spread"] * (2 * spread_draw - 1)
    damage = checkpoint["damage"] * evaluate(settings["curve"], ready) * (1 + spread)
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
    return checkpoint["fatigue"] * _settings(config)["biomes"][biome]["fatigue_rate"]


def travel_seconds(blob, checkpoint, config, rng):
    """How long the stretch to a checkpoint takes. Faster with Speed. One draw."""
    settings = _settings(config)["travel"]
    spread = settings["spread"] * (2 * rng.random() - 1)
    factor = evaluate(settings["speed_curve"], blob["stats_now"]["speed"])
    return max(0.0, checkpoint["travel_seconds"] * factor * (1 + spread))


def heal(blob, seconds, config):
    """The blob's health after healing for `seconds`. Faster with Regen (rule 7).

    Every blob heals, at home and away. Never above its Health.
    """
    settings = _settings(config)["healing"]
    most = blob["stats_now"]["health"]
    regen = blob["stats_now"].get("regen", 0)
    rate = settings["per_second"] * (1 + settings["regen_bonus"] * regen)
    return min(most, blob["health_now"] + seconds * rate * most)


def recover(blob, seconds, config):
    """The blob's fatigue after recovering for `seconds` (rule 5, sections 5 and 6).

    Quickly at home, slowly while resting at a checkpoint, not at all while
    travelling. Never below 0. Reads `location`, so the wiring sets it (for
    example to `home` on arrival) before calling this.
    """
    settings = _settings(config)["fatigue"]
    rates = {
        "home": settings["home_recovery_per_second"],
        "resting": settings["rest_recovery_per_second"],
    }
    rate = rates.get(blob["location"], 0.0)
    return max(0.0, blob["fatigue"] - seconds * rate * blob["stats_now"]["stamina"])


def carry_on(blob, expedition, config):
    """Whether a blob sets off for the next checkpoint when its rest is over.

    It turns back if the next stretch would bring its fatigue to its Stamina
    limit (rule 5). This is the one place that decides whether a blob goes
    on: the full version of expeditions replaces this call with the player's
    choice and changes nothing else in the trip.
    """
    number = expedition["checkpoint"] + 1
    if number > len(_settings(config)["biomes"][expedition["biome"]]["checkpoints"]):
        return False
    fatigue_after = blob["fatigue"] + stretch_fatigue(
        expedition["biome"], number, config
    )
    return fatigue_after < blob["stats_now"]["stamina"]
