"""Run the engine's real expedition rules: one checkpoint, or whole trips.

The rules themselves are `expeditions.rules` and `expeditions.rewards` in
evolution-engine. This file only strings them together the way the decision
entry "The simple expedition model" in ai/decisions.md says the engine will,
so the sandbox can show what they do before the engine wiring exists.

Simplifications, because the sandbox has no world clock:
- A stretch's fatigue is added in one go on arrival, not bit by bit. The
  total is the same, and `carry_on` only looks at it after a rest.
- Gains go straight onto `stats_now`, as if the blob were a full-grown adult.
"""

import copy
import random
from collections import Counter

# Importing this module runs adapters/__init__.py first, which puts the
# engine on the import path.
from engine.config import DEFAULT_CONFIG
from expeditions import rewards, rules
from expeditions.curves import SHAPES, evaluate
from genes.table import RANKS
from lab.recorder import RecordingRandom

__all__ = ["DEFAULT_CONFIG", "RANKS", "SHAPES", "evaluate"]

DIED, WILD_MATE = rules.DIED, rules.WILD_MATE
CAME_HOME, TURNED_BACK = "came_home", rewards.TURNED_BACK
TRIP_OUTCOMES = (DIED, TURNED_BACK, CAME_HOME, WILD_MATE)
CHECKPOINTS = 3
# Room left in the Meadow. Any number above 0 lets a wild mate happen.
MEADOW_ROOM = 4

# Ready-made blobs. The numbers follow the engine's tests: about 10 in each
# base stat for a founder, hidden stats from 0 to 10.
PRESETS = {
    "Fresh founder": {},
    "Strong adult": {"strength": 16, "speed": 16, "stamina": 14},
    "Rank 3 veteran with resistances": {
        "strength": 18,
        "speed": 18,
        "stamina": 16,
        "rank": "hardened",
        "evolved": {"physical_resistance": 7, "evasion": 5},
    },
    "Weak child": {"strength": 6, "speed": 6, "stamina": 7, "life_stage": "child"},
}


def default_config():
    """A copy of the engine's own default config."""
    return copy.deepcopy(DEFAULT_CONFIG)


def biomes(config):
    """The biome keys in the config."""
    return list(config["expeditions"]["biomes"])


def love_levels(config):
    """The love levels in the config, lowest first."""
    return list(config["love"]["level_effects"])


def make_blob(**settings):
    """A blob at home, shaped the way the rules read it.

    Takes strength, speed, health, stamina, rank, luck, talent, love_level,
    life_stage and evolved (a dict of evolved stat to value).
    """
    stats = {
        "strength": settings.get("strength", 10),
        "speed": settings.get("speed", 10),
        "health": settings.get("health", 10),
        "stamina": settings.get("stamina", 10),
    }
    stats.update(settings.get("evolved", {}))
    return {
        "stats_now": stats,
        "health_now": stats["health"],
        "fatigue": 0.0,
        "rank": settings.get("rank", "rookie"),
        "hidden": {
            "luck": settings.get("luck", 0),
            "talent": settings.get("talent", 0),
            "fertility": 5,
        },
        "love_level": settings.get("love_level", "stranger"),
        "life_stage": settings.get("life_stage", "adult"),
        "location": "home",
    }


def explain_checkpoint(blob, biome, number, config, seed):
    """One checkpoint, with every number the rules work out and every roll.

    Returns the readiness, tiredness, luck push, the four odds, the result,
    the damage, the gains and the rolls in the order they were made.
    """
    checkpoint = rules.checkpoint_at(biome, number, config)
    rng = RecordingRandom(seed)
    outcome = rules.face_checkpoint(blob, checkpoint, MEADOW_ROOM, config, rng)
    gains = rewards.checkpoint_gains(blob, checkpoint, outcome, config, rng)
    return {
        "checkpoint": checkpoint,
        "readiness": rules.readiness(blob, checkpoint, config),
        "tiredness": rules.tiredness(blob, config),
        "luck_push": rules.luck_push(blob, config),
        "odds": rules.checkpoint_odds(blob, checkpoint, MEADOW_ROOM, config),
        "result": outcome["result"],
        "damage": outcome["damage"],
        "gains": gains["gains"],
        "rank": gains["rank"],
        "rolls": list(rng.rolls),
    }


def _apply_gains(blob, gains):
    """Add a checkpoint's gains and rank to the blob."""
    for stat, amount in gains["gains"].items():
        blob["stats_now"][stat] = blob["stats_now"].get(stat, 0) + amount
    blob["rank"] = gains["rank"]


def _travel(blob, biome, number, config, rng):
    """The stretch to checkpoint `number`: its time, fatigue and healing."""
    checkpoint = rules.checkpoint_at(biome, number, config)
    seconds = rules.travel_seconds(blob, checkpoint, config, rng)
    blob["location"] = "travelling"
    blob["health_now"] = rules.heal(blob, seconds, config)
    blob["fatigue"] = min(
        blob["stats_now"]["stamina"],
        blob["fatigue"] + rules.stretch_fatigue(biome, number, config),
    )
    return checkpoint, seconds


def _rest(blob, config):
    """A rest at a checkpoint: fatigue recovers slowly and health heals."""
    seconds = config["expeditions"]["rest_seconds"]
    blob["location"] = "resting"
    blob["fatigue"] = rules.recover(blob, seconds, config)
    blob["health_now"] = rules.heal(blob, seconds, config)
    return seconds


def _arrive(blob, biome, number, config, rng):
    """The stretch to checkpoint `number` and what happens there.

    Changes `blob` (the trip's own copy). Returns the checkpoint's log line
    and the stretch's game seconds.
    """
    checkpoint, seconds = _travel(blob, biome, number, config, rng)
    arrived = {"health": blob["health_now"], "fatigue": blob["fatigue"]}
    faced = rules.face_checkpoint(blob, checkpoint, MEADOW_ROOM, config, rng)
    gains = rewards.checkpoint_gains(blob, checkpoint, faced, config, rng)
    if faced["result"] != DIED:
        blob["health_now"] -= faced["damage"]
        _apply_gains(blob, gains)
    return {"number": number, **faced, **arrived, "gains": gains["gains"]}, seconds


def run_trip(blob, biome, config, rng):
    """One whole trip with the real rules. The blob given is not changed.

    Returns the trip's outcome, how many checkpoints it cleared, a line per
    checkpoint it reached, its total game seconds and its Stamina gain.
    """
    blob = copy.deepcopy(blob)
    seconds, log, outcome, cleared = 0.0, [], CAME_HOME, 0
    for number in range(1, CHECKPOINTS + 1):
        line, travel = _arrive(blob, biome, number, config, rng)
        seconds += travel
        log.append(line)
        if line["result"] == DIED:
            outcome = DIED
            break
        cleared = number
        if line["result"] == WILD_MATE:
            outcome = WILD_MATE
            break
        if number == CHECKPOINTS:
            break
        seconds += _rest(blob, config)
        if not rules.carry_on(blob, {"biome": biome, "checkpoint": number}, config):
            outcome = TURNED_BACK
            break
    stamina = 0.0
    if outcome != DIED:
        stamina = rewards.stamina_growth(blob, cleared, outcome, config)
    return {
        "outcome": outcome,
        "cleared": cleared,
        "checkpoints": log,
        "seconds": seconds,
        "stamina_gain": stamina,
    }


def _missing(defaults, edited, path="expeditions"):
    """The groups and keys of the engine's defaults that `edited` lacks.

    Biomes are left out, since a config may hold other biomes than the
    defaults. A curve's numbers are checked by running it, not here.
    """
    if not isinstance(edited, dict):
        return [path]
    found = []
    for key, value in defaults.items():
        where = f"{path}.{key}"
        if key not in edited:
            found.append(where)
        elif isinstance(value, dict) and key != "biomes" and "shape" not in value:
            found += _missing(value, edited[key], where)
    return found


def check_config(config):
    """Why the rules cannot run with a config, or None if they can.

    Runs one trip for a fresh founder in every biome and reports the first
    error, so a typo in edited JSON is caught before it breaks the page.
    """
    missing = _missing(DEFAULT_CONFIG["expeditions"], config["expeditions"])
    if missing:
        return "missing " + ", ".join(missing)
    if not biomes(config):
        return "no biomes"
    try:
        for biome in biomes(config):
            run_trip(make_blob(), biome, config, random.Random(0))
    except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError) as error:
        return f"{type(error).__name__}: {error}"
    return None


def run_trips(blob, biome, config, seed, times):
    """`times` trips. Trip i always gets the same random numbers for a seed.

    So when two configs are compared, a trip only comes out differently
    because of the change, not because of luck.
    """
    if times < 1:
        raise ValueError("times must be at least 1")
    return [
        run_trip(blob, biome, config, random.Random(f"{seed}:{number}"))
        for number in range(times)
    ]


def _checkpoint_summary(trips, number):
    """The share of trips that reach checkpoint `number`, and what happens there."""
    lines = [
        line
        for trip in trips
        for line in trip["checkpoints"]
        if line["number"] == number
    ]
    count, total = len(lines), len(trips)
    died = sum(line["result"] == DIED for line in lines)

    def average(values):
        return sum(values) / count if count else 0.0

    return {
        "checkpoint": number,
        "reached": count / total,
        "died": died / total,
        "death_rate": average([line["result"] == DIED for line in lines]),
        "health": average([line["health"] for line in lines]),
        "fatigue": average([line["fatigue"] for line in lines]),
        "results": {
            result: average([line["result"] == result for line in lines])
            for result in rules.RESULTS
        },
    }


def summarize(trips):
    """What many trips add up to: outcome shares, the funnel and averages."""
    total = len(trips)
    outcomes = Counter(trip["outcome"] for trip in trips)
    gains = Counter()
    for trip in trips:
        for line in trip["checkpoints"]:
            gains.update(line["gains"])
    return {
        "trips": total,
        "outcomes": {name: outcomes[name] / total for name in TRIP_OUTCOMES},
        "checkpoints": [
            _checkpoint_summary(trips, number) for number in range(1, CHECKPOINTS + 1)
        ],
        "average_hours": sum(trip["seconds"] for trip in trips) / total / 3600,
        "average_stamina_gain": sum(trip["stamina_gain"] for trip in trips) / total,
        "average_gains": {stat: amount / total for stat, amount in gains.items()},
    }


def compare(before, after):
    """How two summaries differ: each outcome's share and each checkpoint's deaths.

    Returns rows of (what, before, after, change), biggest change first.
    """
    rows = [
        (
            f"trips that end {name.replace('_', ' ')}",
            before["outcomes"][name],
            after["outcomes"][name],
        )
        for name in TRIP_OUTCOMES
    ]
    for one, two in zip(before["checkpoints"], after["checkpoints"]):
        number = one["checkpoint"]
        rows.append((f"reach checkpoint {number}", one["reached"], two["reached"]))
        rows.append((f"die at checkpoint {number}", one["died"], two["died"]))
    rows = [(what, old, new, new - old) for what, old, new in rows]
    return sorted(rows, key=lambda row: -abs(row[3]))
