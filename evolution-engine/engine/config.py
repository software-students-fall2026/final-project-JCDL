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
  clock turns real time into game time with time.speed. The `time` group is
  the exception: its durations are real seconds, because they set how the
  clock itself runs.
- A chance is a number from 0 to 1.
- The values are starting points to tune in the sandbox (#70), not final
  balance. The ones in ai/decisions.md ("Starting values for the world's
  pace") were agreed with Julian. Love, deity points and expedition travel
  times were set for the first version from whole-world simulations
  (ai/decisions.md, "First-version config"). The rest were picked when #36
  was built and are listed in its pull request.
"""

import copy

from pymongo.errors import DuplicateKeyError

CONFIG_ID = "config"

MINUTE = 60
HOUR = 60 * MINUTE
DAY = 24 * HOUR

DEFAULT_CONFIG = {
    "time": {
        # 1 is real time. The speed of a world whose player never chose one.
        "speed": 1,
        # The speeds a player can pick for their world with the speed button.
        # 300 runs a week-long life in about 35 minutes, for a demo.
        "speed_choices": [1, 4, 60, 300],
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
        # The usual length of each stage. Each blob draws its own lengths
        # once, when it joins the world, and keeps them (`blobs.life`).
        "child_seconds": 1 * DAY,
        "adult_seconds": 5 * DAY,
        "elder_seconds": 1 * DAY,
        # One normal roll z, held inside z_range, stretches each stage by
        # exp(spread * z). Childhood varies least and the elder stage most:
        # a life is about 6.4 days at z = -1, 7 at 0, 8 at +1, 9.5 at +2 and
        # 11.9 at +3 (ai/decisions.md, 2026-12-14).
        "spread": {"child": 0.02, "adult": 0.04, "elder": 0.55},
        "z_range": [-2.5, 3.5],
    },
    "love": {
        # A small pool that refills from empty in 4 game hours, so a blob
        # grows from Stranger to Loved over days of visits, not in one: about
        # 2.5 days at 4 visits a day, 4.5 at 2 and 10 at 1. One tap gives 1
        # love (the web app's tap size). Raising the cap is the way to love
        # faster later on.
        "start_cap": 5,
        "start_pool": 5,
        "cap_raise": 5,
        "refill_per_hour": 1.25,
        "most_per_blob": 50,
        "fade_per_hour": 0.05,
        # Where each level starts, in a blob's love.
        # Liked sits just under the starting pool, so a new player who gives
        # one founder the whole pool sees it become Liked and stay Liked.
        "level_starts": {"liked": 4, "cared_for": 20, "loved": 40},
        # How much each level helps: extra pairing chance (a multiplier) and
        # extra luck. Love lengthens a life through `ageing` below instead.
        "level_effects": {
            "stranger": {"pairing": 1.0, "luck": 0},
            "liked": {"pairing": 1.1, "luck": 0.25},
            "cared_for": {"pairing": 1.25, "luck": 0.5},
            "loved": {"pairing": 1.5, "luck": 1},
            "beloved": {"pairing": 1.5, "luck": 1.5},
        },
        # How love slows the ageing of adults and elders. A blob's shield is
        # min(1, love / stop_at) ** power, and it ages at 1 - shield of the
        # usual pace: 100% at 0 love, 56% at 30, 21% at 40, 0% from stop_at.
        # The same shield lowers the chance of a mishap.
        "ageing": {"stop_at": 45, "power": 2},
    },
    "mishaps": {
        # The chance of a mishap in one game day, by life stage. A blob that
        # never gets love has about a 4% chance (3.8%) of one in its whole life.
        "chance_per_day": {"child": 0.008, "adult": 0.002, "elder": 0.018},
        # The share of that chance left while the blob is away from home.
        "away_share": 0.1,
    },
    "friends": {
        # The chance that one pair of blobs at home spends time together in
        # a game hour, and the strength their friendship gains when it does.
        "meet_chance_per_hour": 0.25,
        "strength_per_meeting": 1,
        # Strength lost in each game hour the two are apart.
        "fade_per_hour": 0.05,
        # Where each tier starts, in a pair's strength. Below the first a
        # pair is Strangers. At 6 meetings a game day these are reached
        # after about 0.5, 1.5, 2.7 and 4 days together.
        "tier_starts": {
            "acquaintances": 3,
            "friends": 9,
            "close_friends": 16,
            "best_friends": 24,
        },
        # How much likelier a pair of each tier is to pair (a multiplier).
        "tier_pairing": {
            "strangers": 1.0,
            "acquaintances": 1.25,
            "friends": 1.5,
            "close_friends": 2.0,
            "best_friends": 2.5,
        },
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
        # Enough for nothing yet, so the first purchase is earned.
        "start_points": 1,
        # What each achievement pays, by how hard it is. A list pays by a
        # number, and a mapping by the rank (achievements.payment).
        "achievements": {
            # By a generation's place in its five: the fifth, the tenth and
            # so on pay the last entry.
            "new_generation": [1, 1, 2, 2, 3],
            # The last checkpoint pays the most, and with it the whole biome:
            # clearing all three pays nothing on top.
            # By biome and checkpoint, so a harder biome can pay more.
            "checkpoint_cleared": {
                "whispering_woods:1": 1,
                "whispering_woods:2": 1,
                "whispering_woods:3": 3,
                "sunscorch_desert:1": 2,
                "sunscorch_desert:2": 2,
                "sunscorch_desert:3": 4,
            },
            "biome_cleared": 0,
            # By how many evolved stats the world has found: the first, the
            # second and so on.
            "evolved_stat": [1, 1, 2, 2, 3],
            "rank_reached": {
                "experienced": 1,
                "professional": 2,
                "hardened": 3,
                "veteran": 4,
                "master": 5,
                "grandmaster": 6,
            },
            "first_wild_mate": 1,
            "first_beloved": 1,
            "first_big_mutation": 1,
            "first_old_age_death": 1,
            "all_evolved_stats": 3,
            "meadow_full": 1,
        },
        # A cost with a step rises by that step each time it is bought.
        "costs": {
            # Clearing the Woods pays 8 before ranks and evolved stats, so
            # an engaged player opens the Desert on day 2 or 3.
            "open_biome": 6,
            "matchmake": 2,
            "make_beloved": 5,
            "raise_love_cap": {"first": 2, "step": 1},
            "expand_meadow": {"first": 2, "step": 2},
        },
    },
    # The simple expedition model (ai/decisions.md). Starting points to tune
    # in the sandbox; Leo has not agreed them. The desert is a placeholder.
    # Travel times are short so a first trip is quick, like a tutorial: the
    # Woods take 1, 5 and 10 game minutes to reach each checkpoint, the
    # Desert 20, 45 and 60. Healing between trips sets the real pace.
    "expeditions": {
        "biomes": {
            "whispering_woods": {
                "fatigue_rate": 1.0,
                "checkpoints": [
                    {
                        "recommended": {"strength": 12, "speed": 12},
                        "damage": 3,
                        "travel_seconds": 1 * MINUTE,
                        "fatigue": 3,
                    },
                    {
                        "recommended": {
                            "strength": 13,
                            "speed": 13,
                            "physical_resistance": 5,
                        },
                        "damage": 4,
                        "travel_seconds": 5 * MINUTE,
                        "fatigue": 4,
                    },
                    {
                        "recommended": {
                            "strength": 18,
                            "speed": 18,
                            "physical_resistance": 9,
                            "evasion": 6,
                        },
                        "damage": 5,
                        "travel_seconds": 10 * MINUTE,
                        "fatigue": 6,
                    },
                ],
            },
            "sunscorch_desert": {
                "fatigue_rate": 1.5,
                "checkpoints": [
                    {
                        "recommended": {"strength": 18},
                        "damage": 5,
                        "travel_seconds": 20 * MINUTE,
                        "fatigue": 3,
                    },
                    {
                        "recommended": {"strength": 24, "heat_resistance": 8},
                        "damage": 7,
                        "travel_seconds": 45 * MINUTE,
                        "fatigue": 4,
                    },
                    {
                        "recommended": {
                            "strength": 32,
                            "heat_resistance": 14,
                            "poison_resistance": 10,
                        },
                        "damage": 9,
                        "travel_seconds": 1 * HOUR,
                        "fatigue": 6,
                    },
                ],
            },
        },
        # low_at is for the web app's pop-up before sending: a stat at this
        # share of the recommended level or more shows gold, below it red.
        # hurt_at is for the same pop-up: a blob whose health is below this
        # share of its Health is shown as hurt.
        "readiness": {
            "ratio_cap": 2.0,
            "hazard_weight": 0.5,
            "low_at": 0.75,
            "hurt_at": 0.6,
        },
        "odds": {
            # Tuned so an average founder sent straight on is alive after
            # checkpoints 1, 2 and 3 about 81%, 62% and 47% of the time
            # (targets 80, 65 and 45 in ai/decisions.md). The risk falls
            # fast once a blob is above the recommended stats (about 13% at
            # the level, 3% at 30% above it), so repeat trips to checkpoint 1
            # are the safe way to grow. Nothing is ever certain.
            "death_curve": {
                "shape": "logistic",
                "y0": 0.3,
                "y1": 0.01,
                "midpoint": 0.95,
                "steepness": 7,
            },
            "rank_death_curve": {
                "shape": "linear",
                "x0": 0,
                "y0": 1.0,
                "x1": 6,
                "y1": 0.4,
            },
            "rank_relief_curve": {
                "shape": "linear",
                "x0": 0,
                "y0": 0.0,
                "x1": 6,
                "y1": 0.5,
            },
            # No wild mates until wild blobs are specified (ai/decisions.md).
            "wild_mate_curve": {
                "shape": "linear",
                "x0": 0,
                "y0": 0.0,
                "x1": 1,
                "y1": 0.0,
            },
            "luck_weight": 0.02,
        },
        "fatigue": {
            # A blob is tired past this share of its Stamina, and the hurt
            # curve leaves 0 there (data contract).
            "tired_share": 0.4,
            "hurt_curve": {
                "shape": "linear",
                "x0": 0.4,
                "y0": 0.0,
                "x1": 1.0,
                "y1": 0.4,
            },
            "rest_recovery_per_second": 0.000014,
            "home_recovery_per_second": 0.00005,
        },
        "damage": {
            "curve": {
                "shape": "logistic",
                "y0": 0.6,
                "y1": 0.2,
                "midpoint": 1.0,
                "steepness": 5,
            },
            "spread": 0.25,
            "evasion_curve": {
                "shape": "linear",
                "x0": 0.0,
                "y0": 0.0,
                "x1": 2.0,
                "y1": 0.6,
            },
        },
        "healing": {"per_second": 0.0000023, "regen_bonus": 0.1},
        "travel": {
            "speed_curve": {"shape": "exponential", "y0": 1.3, "y1": 0.5, "rate": 0.05},
            "spread": 0.15,
            "known_path_factor": 0.5,
        },
        "growth": {
            "curve": {
                "shape": "logistic",
                "y0": 0.08,
                "y1": 0.005,
                "midpoint": 1.0,
                "steepness": 6,
            },
            "spread": 0.3,
            "child_factor": 1.5,
        },
        "breakthrough": {
            "curve": {
                "shape": "logistic",
                "y0": 0.12,
                "y1": 0.01,
                "midpoint": 1.3,
                "steepness": 8,
            },
            "rank_curve": {"shape": "exponential", "y0": 1.0, "y1": 0.1, "rate": 0.5},
            "talent_weight": 0.1,
            "jump_factor": 4,
        },
        "evolved": {
            "gain_chance": 0.5,
            "start_value": 3,
            "regen_health_share": 0.3,
            "regen_gain_chance": 1.0,
        },
        "stamina": {"per_checkpoint": 0.4, "exhausted_factor": 0.25},
    },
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
