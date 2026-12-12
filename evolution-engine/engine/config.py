"""The game's tuning numbers (data contract, `config`).

DEFAULT_CONFIG holds every number the engine needs. The engine stores it once,
the first time it finds no config document, and never changes the stored
document after that (the contract lets it insert `config`, never update it).

Every read goes through load_config, which lays the stored document over
these defaults. So a later pull request can add a new key here and it works
in a database whose config was stored before the key existed. Only adding
works that way: a stored value always wins, so changing a default, renaming a
key or changing a value's type has no effect on a database that already
stored the old one. Such a change needs a person to replace the stored
document (for example by deleting it so the engine stores the new defaults).
The loaded config is shared by every handler in a tick: read it, never
change it.

Conventions:
- A duration is in game seconds and its key ends in `_seconds`. The world
  clock turns real time into game time with time.speed.
- A chance is a number from 0 to 1.
- The values are starting points to tune in the sandbox (#70), not final
  balance. The ones in ai/decisions.md ("Starting values for the world's
  pace") were agreed with Julian. The rest were picked when #36 was built and
  are listed in its pull request.
"""

import copy

from pymongo.errors import DuplicateKeyError

CONFIG_ID = "config"

HOUR = 60 * 60
DAY = 24 * HOUR

DEFAULT_CONFIG = {
    "time": {
        # 1 is real time. A demo config uses about 300.
        "speed": 1,
        # Real seconds a player can be away before their world pauses.
        "away_cap_seconds": 2 * DAY,
        # A world counts as paused only when the player came back more than
        # this many real seconds after its clock stopped.
        "resume_slack_seconds": 60,
        # The most game time one step may cover. A longer gap is split.
        "max_step_seconds": HOUR,
        # The most steps one world takes in one wake-up. The rest waits.
        "max_steps_per_tick": 50,
    },
    "blobs": {
        "founders": 4,
        # Founders' base stats: each one is picked between these.
        "founder_base_ranges": {
            "strength": [8, 12],
            "speed": [8, 12],
            "health": [8, 12],
            "stamina": [8, 12],
        },
        # Look genes that are numbers. Leo's ranges (ai/decisions.md).
        "gene_ranges": {
            "hue": [0, 359],
            "pattern": [0, 10],
            "eyes": [1, 5],
            "sheen": [0, 10],
            "spikes": [0, 12],
            "legs": [0, 8],
        },
        "hidden_ranges": {
            "talent": [0, 10],
            "luck": [0, 10],
            "fertility": [0, 10],
        },
        # Stats as a share of the full-grown value: at birth (rising through
        # childhood) and at the end of life (falling through the elder stage).
        "age_curve": {"at_birth": 0.3, "at_death": 0.6},
    },
    "life": {
        "child_seconds": 1 * DAY,
        "adult_seconds": 5 * DAY,
        "elder_seconds": 1 * DAY,
    },
    "love": {
        "start_cap": 100,
        "start_pool": 100,
        "cap_raise": 50,
        "refill_per_hour": 10,
        "most_per_blob": 100,
        "fade_per_hour": 2,
        # Where each level starts, in a blob's love.
        "level_starts": {"liked": 20, "cared_for": 50, "loved": 80},
        # How much each level helps: extra life (a share of the lifespan),
        # extra pairing chance (a multiplier) and extra luck.
        "level_effects": {
            "stranger": {"life": 0.0, "pairing": 1.0, "luck": 0},
            "liked": {"life": 0.02, "pairing": 1.1, "luck": 0.25},
            "cared_for": {"life": 0.05, "pairing": 1.25, "luck": 0.5},
            "loved": {"life": 0.1, "pairing": 1.5, "luck": 1},
            "beloved": {"life": 0.1, "pairing": 1.5, "luck": 1.5},
        },
    },
    "friends": {
        "befriend_chance_per_hour": 0.05,
        # How much likelier two friends are to pair.
        "pairing_bonus": 2.0,
    },
    "breeding": {
        # Agreed starting values (ai/decisions.md).
        "max_times_bred": 3,
        "rest_seconds": 12 * HOUR,
        "max_children": 3,
        "child_chance": 0.5,
        # The rest are as Leo's tests use them.
        "pair_chance_per_hour": 0.1,
        "fertility_bonus": 0.01,
        "odds": {"blend": 90, "throwback": 8, "mutation": 2},
        "grandparent_chance": 0.25,
        "blend_spread": 0.05,
        "mutation_jump": 0.5,
        "luck_spread": 0.2,
        "evolved_pass_chance": 0.5,
        "talent_rank_bonus": 0.5,
        "evolved_mutation_value": 5,
    },
    "meadow": {
        "start_capacity": 8,
        # The first expansion adds first_room, each one after adds
        # room_step more than the last.
        "first_room": 2,
        "room_step": 1,
    },
    "deity": {
        "start_points": 0,
        "achievements": {
            "new_generation": 1,
            # Paid instead for every fifth generation.
            "new_generation_fifth": 5,
            "checkpoint_cleared": 1,
            "biome_cleared": 3,
            "evolved_stat": 2,
            "rank_reached": 2,
            "first_wild_mate": 3,
            "first_beloved": 2,
            "first_big_mutation": 2,
            "first_old_age_death": 1,
            "all_evolved_stats": 5,
            "meadow_full": 1,
        },
        # A cost with a step rises by that step each time it is bought.
        "costs": {
            "open_biome": 5,
            "matchmake": 2,
            "make_beloved": 3,
            "raise_love_cap": {"first": 2, "step": 1},
            "expand_meadow": {"first": 3, "step": 2},
        },
    },
    # Provisional in the contract. Filled in by the expedition issues
    # (#54 to #56).
    "expeditions": {},
}


def merge(defaults, stored):
    """Lay `stored` over `defaults`, key by key, without changing either."""
    merged = copy.deepcopy(defaults)
    for key, value in stored.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def ensure_config(db, defaults=None):
    """Store the default config if there is none. Never changes a stored one.

    Returns True when it stored the defaults.
    """
    if db.config.find_one({"_id": CONFIG_ID}, {"_id": 1}) is not None:
        return False
    document = copy.deepcopy(DEFAULT_CONFIG if defaults is None else defaults)
    document["_id"] = CONFIG_ID
    try:
        db.config.insert_one(document)
    except DuplicateKeyError:
        return False
    return True


def load_config(db, defaults=None):
    """The config to play by: the stored document laid over the defaults."""
    ensure_config(db, defaults)
    stored = db.config.find_one({"_id": CONFIG_ID}, {"_id": 0}) or {}
    return merge(DEFAULT_CONFIG if defaults is None else defaults, stored)
