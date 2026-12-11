"""Shared helpers for the breeding and inheritance tests."""

import itertools

import pytest

from genes.inheritance import WAYS


@pytest.fixture
def make_config():
    """Build a config document with example numbers.

    The numbers are made up for the tests. They are not the game's defaults.
    Pass `way` to make every gene and stat use that one way. Any other
    argument replaces a breeding setting.
    """

    def build(way=None, **breeding):
        config = {
            "breeding": {
                "max_times_bred": 3,
                "rest_seconds": 3600,
                "max_children": 3,
                "child_chance": 0.5,
                "fertility_bonus": 0.0,
                "odds": {"blend": 90, "throwback": 8, "mutation": 2},
                "blend_spread": 0.05,
                "luck_spread": 0.2,
                "grandparent_chance": 0.25,
                "mutation_jump": 0.5,
                "evolved_pass_chance": 0.5,
                "evolved_mutation_value": 5,
                "talent_rank_bonus": 0.0,
            },
            "blobs": {
                "gene_ranges": {
                    "hue": [0, 359],
                    "eyes": [1, 5],
                    "legs": [0, 8],
                    "spikes": [0, 12],
                },
                "hidden_ranges": {
                    "luck": [0, 10],
                    "talent": [0, 10],
                    "fertility": [0, 10],
                },
            },
        }
        config["breeding"].update(breeding)
        if way is not None:
            config["breeding"]["odds"] = {name: int(name == way) for name in WAYS}
        return config

    return build


@pytest.fixture
def make_blob():
    """Build an adult blob at home that is able to breed.

    A dictionary argument changes only the keys it names, so
    make_blob(genes={"hue": 10}) keeps the other genes.
    """
    ids = itertools.count(1)

    def build(**changes):
        blob = {
            "_id": next(ids),
            "generation": 0,
            "genes": {
                "hue": 120,
                "eyes": 2,
                "legs": 4,
                "spikes": 6,
                "shape": "mound",
                "element": "classic",
                "pattern": 10,
                "sheen": 10,
            },
            "base": {"strength": 10, "speed": 10, "health": 10, "stamina": 10},
            "evolved": {},
            "hidden": {"luck": 5, "talent": 5, "fertility": 5},
            "life_stage": "adult",
            "location": "home",
            "rank": "rookie",
            "times_bred": 0,
            "last_bred_at": None,
            "alive": True,
        }
        for key, value in changes.items():
            if isinstance(value, dict):
                blob[key].update(value)
            else:
                blob[key] = value
        return blob

    return build
