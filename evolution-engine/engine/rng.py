"""Seeded random numbers, so a test can repeat an exact result.

Every roll in a world comes from the world's seed, the step the world is on,
and a label for what the roll is for. The same three always give the same
numbers, and different labels never share a stream.
"""

import random

SEED_LIMIT = 2**31


def rng_for(seed, step, label=""):
    """A random generator for one world, one step and one purpose."""
    return random.Random(f"{seed}:{step}:{label}")


def new_seed():
    """A fresh seed for a new world."""
    return random.SystemRandom().randrange(SEED_LIMIT)
