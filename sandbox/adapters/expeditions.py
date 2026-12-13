"""Run the engine's real expedition rules: one checkpoint, or whole trips.

The rules themselves are `expeditions.rules` and `expeditions.rewards` in
evolution-engine. This file only strings them together the way the decision
entry "The simple expedition model" in ai/decisions.md says the engine will,
so the sandbox can show what they do before the engine wiring exists.

Simplifications, because the sandbox has no world clock:
- A stretch's fatigue is added in one go on arrival, not bit by bit. The
  total is the same, and `carry_on` only looks at it after a rest.
- Gains go straight onto `stats_now`, as if the blob were a full-grown adult.
  For a child the engine adds them to `base` and scales by age, so a child's
  later checkpoints here are only approximate.

Each checkpoint of each trip gets its own random generator, seeded from the
seed, the trip number and the checkpoint. So a config change that adds a
draw at one checkpoint never shifts the rolls at the others.
"""

import copy
import math
import random
from collections import Counter

# Importing this module runs adapters/__init__.py first, which puts the
# engine on the import path.
from engine.config import DEFAULT_CONFIG
from expeditions import rewards, rules
from expeditions.curves import SHAPES, evaluate
from genes.table import BASE_STATS, EVOLVED_STATS, RANKS
from lab.recorder import RecordingRandom

__all__ = ["DEFAULT_CONFIG", "EVOLVED_STATS", "RANKS", "SHAPES", "evaluate"]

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
    "Weak child (approximate)": {
        "strength": 6,
        "speed": 6,
        "stamina": 7,
        "life_stage": "child",
    },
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
        **_measures(blob, checkpoint, config),
        "odds": rules.checkpoint_odds(blob, checkpoint, MEADOW_ROOM, config),
        "result": outcome["result"],
        "damage": outcome["damage"],
        "gains": gains["gains"],
        "rank": gains["rank"],
        "rolls": list(rng.rolls),
    }


def growth_draws(checkpoint):
    """The stats a checkpoint's growth rolls are for, in the order they are made."""
    return [s for s in BASE_STATS + EVOLVED_STATS if s in checkpoint["recommended"]]


def _measures(blob, checkpoint, config):
    """The steps of checkpoint_odds, worked out the same way, for showing.

    The order is the decision entry's: readiness, rank relief, fatigue, then
    death. A test checks that the death chance matches the engine's.
    """
    odds = config["expeditions"]["odds"]
    position = RANKS.index(blob["rank"])
    ready = rules.readiness(blob, checkpoint, config)
    relief = max(0.0, min(1.0, evaluate(odds["rank_relief_curve"], position)))
    after_rank = ready + relief * (1 - ready) if ready < 1 else ready
    tired = rules.tiredness(blob, config)
    effective = after_rank * (1 - tired)
    return {
        "readiness": ready,
        "rank_position": position,
        "rank_relief": relief if ready < 1 else 0.0,
        "after_rank": after_rank,
        "fatigue_share": (
            blob["fatigue"] / blob["stats_now"]["stamina"]
            if blob["stats_now"]["stamina"] > 0
            else 1.0
        ),
        "tiredness": tired,
        "effective": effective,
        "death_base": evaluate(odds["death_curve"], effective),
        "rank_death": evaluate(odds["rank_death_curve"], position),
        "luck_push": rules.luck_push(blob, config),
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
    # The roll is the first draw face_checkpoint makes. A copy of the generator
    # makes the same draw, so a death can be told apart: the roll or the damage.
    peek = random.Random()
    peek.setstate(rng.getstate())
    odds = rules.checkpoint_odds(blob, checkpoint, MEADOW_ROOM, config)
    rolled = rules.roll_result(odds, peek)
    faced = rules.face_checkpoint(blob, checkpoint, MEADOW_ROOM, config, rng)
    gains = rewards.checkpoint_gains(blob, checkpoint, faced, config, rng)
    new = sorted(set(gains["gains"]) - set(blob["stats_now"]))
    if faced["result"] != DIED:
        blob["health_now"] -= faced["damage"]
        _apply_gains(blob, gains)
    line = {"number": number, **faced, **arrived, "gains": gains["gains"]}
    if faced["result"] == DIED:
        line["cause"] = "roll" if rolled == DIED else "damage"
    return {**line, "new_stats": new}, seconds


def run_trip(blob, biome, config, seed, pushed_on=False):
    """One whole trip with the real rules. The blob given is not changed.

    Checkpoint n's stretch and arrival use `random.Random(f"{seed}:{n}")`.

    With `pushed_on`, the blob is sent straight on at every checkpoint, the
    way a player who always picks keep going would send it: it does not stop
    to rest and never turns back by itself, however tired.

    Returns the trip's outcome, how many checkpoints it cleared, a line per
    checkpoint it reached, its total game seconds and its Stamina gain.
    """
    blob = copy.deepcopy(blob)
    seconds, log, outcome, cleared = 0.0, [], CAME_HOME, 0
    for number in range(1, CHECKPOINTS + 1):
        rng = random.Random(f"{seed}:{number}")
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
        if number == CHECKPOINTS or pushed_on:
            continue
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


def _curves(group, path="expeditions"):
    """Every curve in a config group, as (where, curve)."""
    if isinstance(group, dict):
        if "shape" in group:
            return [(path, group)]
        return [
            found
            for key, value in group.items()
            for found in _curves(value, f"{path}.{key}")
        ]
    if isinstance(group, list):
        return [
            found
            for index, value in enumerate(group)
            for found in _curves(value, f"{path}.{index}")
        ]
    return []


def check_config(config):
    """Why the rules cannot run with a config, or None if they can.

    Checks the groups are all there, evaluates every curve, then runs a few
    trips for every ready-made blob in every biome. A dev tool, so any error
    counts: a typo in edited JSON is caught before it breaks the page.
    """
    missing = _missing(DEFAULT_CONFIG["expeditions"], config["expeditions"])
    if missing:
        return "missing " + ", ".join(missing)
    if not biomes(config):
        return "no biomes"
    try:
        for where, curve in _curves(config["expeditions"]):
            for x in (0.0, 0.5, 1.0, 2.0):
                value = evaluate(curve, x)
                if math.isnan(value):
                    return f"{where} gives NaN"
        for biome in biomes(config):
            for settings in PRESETS.values():
                for seed in range(3):
                    run_trip(make_blob(**settings), biome, config, seed)
    except Exception as error:  # pylint: disable=broad-exception-caught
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
        run_trip(blob, biome, config, f"{seed}:{number}") for number in range(times)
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
        "next": _what_next(trips, number),
    }


def _what_next(trips, number):
    """What the trips that reach checkpoint `number` do next, as shares of all
    trips: die there, turn back, come home with a wild mate, finish, or go on.
    """
    counts = Counter()
    for trip in trips:
        if len(trip["checkpoints"]) < number:
            continue
        if len(trip["checkpoints"]) > number:
            counts["went_on"] += 1
        else:
            counts[trip["outcome"]] += 1
    names = (DIED, TURNED_BACK, WILD_MATE, CAME_HOME, "went_on")
    return {name: counts[name] / len(trips) for name in names}


def summarize(trips):
    """What many trips add up to: outcome shares, the funnel and averages."""
    total = len(trips)
    outcomes = Counter(trip["outcome"] for trip in trips)
    gains, new_stats = Counter(), Counter()
    for trip in trips:
        for line in trip["checkpoints"]:
            if line["result"] == DIED:
                continue
            new_stats.update(line["new_stats"])
            gains.update(
                {k: v for k, v in line["gains"].items() if k not in line["new_stats"]}
            )
    return {
        "trips": total,
        "outcomes": {name: outcomes[name] / total for name in TRIP_OUTCOMES},
        "checkpoints": [
            _checkpoint_summary(trips, number) for number in range(1, CHECKPOINTS + 1)
        ],
        "average_hours": sum(trip["seconds"] for trip in trips) / total / 3600,
        "average_stamina_gain": sum(trip["stamina_gain"] for trip in trips) / total,
        "average_gains": {stat: amount / total for stat, amount in gains.items()},
        "new_stat_share": {stat: count / total for stat, count in new_stats.items()},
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
