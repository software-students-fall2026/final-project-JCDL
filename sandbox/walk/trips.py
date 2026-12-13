"""Founders sent on first trips, run with the engine's own expedition rules.

The player decides at each checkpoint whether a blob keeps going or comes
home, and no blob turns back by itself. Every founder here is sent straight
on through all three checkpoints, and the three choices are read off that one
run: a player who comes home after checkpoint 2 gets exactly what happened at
the first two. So the three choices are compared on the same founders and the
same luck.

The engine does not wait for the player yet, so the choice is applied here.
A blob that is sent straight on does not wait at a checkpoint to recover.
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
        engine.run_trip(blob, biome, config, f"walk:{number}", pushed_on=True)
        for number, blob in enumerate(blobs)
    )


def founder_trips(decisions, biome, times=TRIPS):
    """`times` founders each sent straight on. The same every call."""
    return _run(json.dumps(decisions, sort_keys=True), biome, times)


def outcomes(trips, stop):
    """What happens when the player brings the blob home after `stop` checkpoints.

    Counts per checkpoint: how many reached it, got past, died at the roll or
    died from damage. Then the share that come home alive and the average
    Strength brought home per founder sent. A founder that dies brings
    nothing home, whatever it gained on the way.
    """
    zeros = [0] * CHECKPOINTS
    found = {
        "sent": len(trips),
        "reach": list(zeros),
        "past": list(zeros),
        "roll": list(zeros),
        "damage": list(zeros),
    }
    home, strength = 0, 0.0
    for trip in trips:
        gained = 0.0
        for index, line in enumerate(trip["checkpoints"][:stop]):
            found["reach"][index] += 1
            if line["result"] == engine.DIED:
                found[line["cause"]][index] += 1
                break
            found["past"][index] += 1
            gained += line["gains"].get("strength", 0)
        else:
            home += 1
            strength += gained
    found["home"] = home / len(trips)
    found["strength"] = strength / len(trips)
    return found


def choices(decisions, biome, times=TRIPS):
    """The outcomes of coming home after checkpoint 1, 2, and never."""
    trips = founder_trips(decisions, biome, times)
    return [outcomes(trips, stop) for stop in range(1, CHECKPOINTS + 1)]
