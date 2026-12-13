"""Founders sent on first trips, run with the engine's own expedition rules.

The team chose the full version of expeditions: after each checkpoint the
player picks keep going or come home. Every founder here is run as far as it
can go, and the three choices are read off that one run: a player who comes
home after checkpoint 2 gets exactly what happened at the first two. So the
three choices are compared on the same founders and the same luck.
"""

import functools
import json
import random

from adapters import expeditions as engine
from walk import founders
from walk.decisions import build

TRIPS = 1500
CHECKPOINTS = engine.CHECKPOINTS


@functools.lru_cache(maxsize=64)
def _run(key, biome, times):
    decisions = json.loads(key)
    config = build(decisions)
    rng = random.Random("founders")
    blobs = [founders.roll(decisions, rng) for _ in range(times)]
    return tuple(
        engine.run_trip(blob, biome, config, f"walk:{number}")
        for number, blob in enumerate(blobs)
    )


def founder_trips(decisions, biome, times=TRIPS):
    """`times` founders each sent as far as they can go. The same every call."""
    return _run(json.dumps(decisions, sort_keys=True), biome, times)


def outcomes(trips, stop):
    """What happens when the player brings the blob home after `stop` checkpoints.

    Counts per checkpoint: how many reached it, got past, died at the roll,
    died from damage, or turned back tired before it. Then the share that
    come home alive and the average Strength gained per founder sent.
    """
    zeros = [0] * CHECKPOINTS
    found = {
        "sent": len(trips),
        "reach": list(zeros),
        "past": list(zeros),
        "roll": list(zeros),
        "damage": list(zeros),
        "turned": list(zeros),
    }
    home, strength = 0, 0.0
    for trip in trips:
        lines = trip["checkpoints"][:stop]
        alive = True
        for index, line in enumerate(lines):
            found["reach"][index] += 1
            if line["result"] == engine.DIED:
                found[line["cause"]][index] += 1
                alive = False
            else:
                found["past"][index] += 1
                strength += line["gains"].get("strength", 0)
        tired = trip["outcome"] == engine.TURNED_BACK
        if alive and tired and len(lines) < stop:
            found["turned"][len(lines)] += 1
        home += alive
    found["home"] = home / len(trips)
    found["strength"] = strength / len(trips)
    return found


def choices(decisions, biome, times=TRIPS):
    """The outcomes of coming home after checkpoint 1, 2, and never."""
    trips = founder_trips(decisions, biome, times)
    return [outcomes(trips, stop) for stop in range(1, CHECKPOINTS + 1)]
