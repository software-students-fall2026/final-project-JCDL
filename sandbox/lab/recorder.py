"""A random generator that writes down every roll.

The engine's functions take the random generator as an argument. Passing a
RecordingRandom instead of random.Random lets the sandbox show each roll a
function made, in order, without changing the function. It gives exactly the
same numbers as random.Random with the same seed.
"""

import random
from typing import Any, NamedTuple

# The methods the engine uses. Each one is logged once, even when it calls
# another of them inside (choices() calls random(), for example).
RECORDED = ("random", "uniform", "gauss", "choice", "choices", "randint", "sample")


class Roll(NamedTuple):
    """One recorded roll: which method, what it was given and what it gave."""

    method: str
    args: tuple
    result: Any


class RecordingRandom(random.Random):
    """random.Random that keeps a list of every roll in self.rolls."""

    def __init__(self, seed=None):
        self.rolls = []
        self._depth = 0
        super().__init__(seed)

    def clear(self):
        """Forget the rolls so far, keeping the generator's position."""
        self.rolls = []


def _recorded(name):
    """Wrap one random.Random method so the outermost call is logged."""
    original = getattr(random.Random, name)

    # pylint: disable=protected-access
    def method(self, *args, **kwargs):
        self._depth += 1
        try:
            result = original(self, *args, **kwargs)
        finally:
            self._depth -= 1
        if self._depth == 0:
            shown = args + tuple(f"{key}={value}" for key, value in kwargs.items())
            self.rolls.append(Roll(name, shown, result))
        return result

    method.__name__ = name
    method.__doc__ = original.__doc__
    return method


for _name in RECORDED:
    setattr(RecordingRandom, _name, _recorded(_name))
