"""The look genes and stats of a blob, and how each look gene is inherited.

GENES is the one list of look genes. To add or remove a gene, change one row
of it. No other code names a look gene.

The keys and the word values are the ones in docs/data-contract.md.
"""

from typing import NamedTuple

# The kinds of look gene. Each kind is inherited by one function in
# genes/inheritance.py.
NUMBER = "number"  # a plain number
WHOLE = "whole"  # a whole number, such as a count of legs
WHEEL = "wheel"  # an angle that wraps round, such as a hue in degrees
WORD = "word"  # one of a fixed set of words

# How many degrees there are on the colour wheel.
WHEEL_SIZE = 360

SHAPES = ("mound", "dome")
ELEMENTS = (
    "classic",
    "blossom",
    "moon",
    "forest",
    "frost",
    "light",
    "galaxy",
    "shadow",
    "drippy",
    "storm",
    "cake",
    "bubble",
    "chick",
    "frog",
    "pumpkin",
    "lemon",
    "ember",
    "toadstool",
    "watermelon",
    "axolotl",
    "teacup",
    "sushi",
    "owl",
    "crystal",
    "ghost",
    "firefly",
    "dragon",
    "pirate",
    "robot",
    "witch",
    "butterfly",
    "rainbow",
    "unicorn",
    "royal",
    "astronaut",
)


class Gene(NamedTuple):
    """One look gene: its kind, and the words it can be if it is a word."""

    kind: str
    choices: tuple = ()


GENES = {
    "hue": Gene(WHEEL),
    "eyes": Gene(WHOLE),
    "legs": Gene(WHOLE),
    "spikes": Gene(WHOLE),
    "shape": Gene(WORD, SHAPES),
    "element": Gene(WORD, ELEMENTS),
    "pattern": Gene(NUMBER),
    "sheen": Gene(NUMBER),
}

BASE_STATS = ("strength", "speed", "health", "stamina")
EVOLVED_STATS = (
    "evasion",
    "heat_resistance",
    "poison_resistance",
    "physical_resistance",
    "regen",
)
HIDDEN_STATS = ("luck", "talent", "fertility")

# Lowest first.
RANKS = (
    "rookie",
    "experienced",
    "professional",
    "hardened",
    "veteran",
    "master",
    "grandmaster",
)
