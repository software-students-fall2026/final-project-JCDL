"""Shared test helpers: config and blob builders, and an action queue to test against."""

import itertools
from datetime import datetime, timedelta

import pytest
from bson import ObjectId

from engine.actions import Rejected
from engine.registry import Registry
from genes.inheritance import WAYS

NOW = datetime(2026, 12, 12, 12, 0, 0)
USER = ObjectId()


def _apply(blob, changes):
    """Apply changes to a test blob. A dictionary changes only the keys it names."""
    for key, value in changes.items():
        if isinstance(value, dict):
            blob[key].update(value)
        else:
            blob[key] = value
    return blob


@pytest.fixture
def make_config():
    """Build a config document with example numbers.

    The numbers are made up for the tests. They are not the game's defaults.
    Pass `way` to make every gene and stat use that one way. Any other
    argument replaces a breeding setting.
    """

    def build(way=None, **breeding):
        config = {
            "time": {"speed": 1},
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
        return _apply(blob, changes)

    return build


@pytest.fixture
def world(db):
    """An active world that belongs to USER, with one blob in it."""
    world_id = db.worlds.insert_one({"user_id": USER, "status": "active"}).inserted_id
    db.blobs.insert_one({"_id": "blob-1", "world_id": world_id})
    return db.worlds.find_one({"_id": world_id})


@pytest.fixture
def add_action(db):
    """Add a pending action, as the web app would, and return its id."""
    order = iter(range(1000))

    def add(action_type="name_blob", **fields):
        action = {
            "user_id": USER,
            "world_id": None,
            "type": action_type,
            "payload": {},
            "created_at": NOW - timedelta(minutes=10) + timedelta(seconds=next(order)),
            "status": "pending",
            "reason": None,
            "handled_at": None,
        }
        action.update(fields)
        return db.actions.insert_one(action).inserted_id

    return add


@pytest.fixture
def registry():
    """A registry with a handler that accepts, and one that rejects."""
    recorder = Registry()
    recorder.seen = []

    @recorder.action_handler("name_blob")
    def accept(ctx):
        recorder.seen.append(ctx.action["_id"])

    @recorder.action_handler("give_love")
    def reject(_ctx):
        raise Rejected("The pool is empty.")

    @recorder.action_handler("create_world")
    def create(ctx):
        recorder.seen.append(ctx.action["_id"])

    return recorder


@pytest.fixture
def add_world(db):
    """Add a player who was just here and their active world, and return the world.

    The world's clock last moved at `last_tick_at` (default NOW minus two
    seconds), so a tick at NOW moves it one short step.
    """

    def add(last_seen_at=NOW, last_tick_at=NOW - timedelta(seconds=2), **fields):
        user_id = db.users.insert_one({"last_seen_at": last_seen_at}).inserted_id
        document = {
            "user_id": user_id,
            "status": "active",
            "seed": 11,
            "step": 0,
            "last_tick_at": last_tick_at,
        }
        document.update(fields)
        world_id = db.worlds.insert_one(document).inserted_id
        return db.worlds.find_one({"_id": world_id})

    return add


@pytest.fixture
def make_explorer():
    """Build a blob on an expedition, with stats_now as the rules read it."""

    def build(stats=10, **changes):
        blob = {
            "stats_now": {
                "strength": stats,
                "speed": stats,
                "health": 10,
                "stamina": 10,
            },
            "health_now": 10,
            "fatigue": 0,
            "rank": "rookie",
            "hidden": {"luck": 0, "talent": 0, "fertility": 5},
            "love_level": "stranger",
            "life_stage": "adult",
            "location": "travelling",
        }
        return _apply(blob, changes)

    return build
