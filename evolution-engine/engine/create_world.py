"""Starting a world: the `create_world` action (data contract, `actions`).

The handler makes a `worlds` document with every field the contract lists
and four adult founders in the Meadow. Making the founders is a pure
function, so tests and the sandbox can call it without a database.
"""

import math

from engine.actions import Rejected
from engine.ageing import draw_life, stage_lengths
from engine.names import auto_name
from engine.registry import action_handler
from engine.rng import new_seed, rng_for
from genes import table

HAS_WORLD = "You already have a world."


def pick_number(bounds, rng, whole):
    """Pick a number between two bounds, whole or not.

    The bounds may come in either order. A number that is not whole is kept
    to two decimals, so the player never sees a long tail of digits.
    """
    low, high = sorted(bounds)
    if whole:
        return rng.randint(math.ceil(low), max(math.ceil(low), math.floor(high)))
    return round(rng.uniform(low, high), 2)


def founder_genes(config, rng):
    """Random look genes inside the config's ranges."""
    ranges = config["blobs"]["gene_ranges"]
    genes = {}
    for key, gene in table.GENES.items():
        if gene.kind == table.WORD:
            genes[key] = rng.choice(gene.choices)
        else:
            whole = gene.kind in (table.WHOLE, table.WHEEL)
            genes[key] = pick_number(ranges[key], rng, whole)
    return genes


def founder_age(config, rng, life=None):
    """A founder's age: the end of childhood plus up to a fifth of adulthood.

    The stages are the founder's own `life`, or the usual ones in the config.
    """
    lengths = life or stage_lengths(None, config)
    return lengths["child_seconds"] + rng.random() * lengths["adult_seconds"] / 5


def make_founder(world_id, now, config, rng, life_rng=None):
    """One founder blob: a generation 0 adult at home, as `blobs` stores it.

    Founders arrive early in adulthood, each at its own age within the
    first fifth of it, so they do not all grow old at once. They have no
    evolved stats.

    Its `life` is drawn from `life_rng`, a generator of its own, so the
    founders' other rolls stay what they were before lives were drawn.
    Without one the founder gets the usual stage lengths.
    """
    life = draw_life(config, life_rng) if life_rng else stage_lengths(None, config)
    base_ranges = config["blobs"]["founder_base_ranges"]
    base = {key: pick_number(base_ranges[key], rng, False) for key in table.BASE_STATS}
    hidden_ranges = config["blobs"]["hidden_ranges"]
    hidden = {
        key: pick_number(hidden_ranges[key], rng, False) for key in table.HIDDEN_STATS
    }
    return {
        "world_id": world_id,
        "name": auto_name(rng),
        "named_by_player": False,
        "origin": "founder",
        "parents": [],
        "found_by": None,
        "generation": 0,
        "born_at": now,
        "genes": founder_genes(config, rng),
        "mutations": [],
        "life": life,
        "base": base,
        "evolved": {},
        "stats_now": dict(base),
        "hidden": hidden,
        "age": founder_age(config, rng, life),
        "life_stage": "adult",
        "health_now": base["health"],
        "fatigue": 0,
        "love": 0,
        "love_level": "stranger",
        "rank": table.RANKS[0],
        "location": "home",
        "expedition_id": None,
        "stats_history": [],
        "friends": [],
        "times_bred": 0,
        "last_bred_at": None,
        "alive": True,
        "died_at": None,
        "death_cause": None,
    }


def make_founders(world_id, now, config, rng, life_rng=None):
    """The founders of a new world. `life_rng` draws their lives, as in make_founder."""
    return [
        make_founder(world_id, now, config, rng, life_rng)
        for _ in range(config["blobs"]["founders"])
    ]


def new_world(user_id, now, config, seed):
    """A new `worlds` document, with every field the contract lists."""
    return {
        "user_id": user_id,
        "status": "active",
        "created_at": now,
        "ended_at": None,
        "last_tick_at": now,
        "seed": seed,
        "step": 0,
        "generation": 0,
        "love_pool": config["love"]["start_pool"],
        "love_cap": config["love"]["start_cap"],
        "love_cap_raises": 0,
        "deity_points": config["deity"]["start_points"],
        "open_biomes": ["whispering_woods"],
        "achievements": [],
        "capacity": config["meadow"]["start_capacity"],
        "meadow_expansions": 0,
        # Null runs the world at config time.speed until the player picks one.
        "speed": None,
    }


@action_handler("create_world")
def create_world(ctx, seed=None):
    """Start a world with its founders, unless the player already has one.

    Everything is built before anything is written, so a bad config never
    leaves a world without founders. `seed` is for tests only.

    The world takes the action's `_id` as its own. So if the world was
    written but the action was not marked (the queue then tries it again),
    the retry finds its own world, adds any founders that are missing, and
    the action is marked done instead of rejected.
    """
    user_id = ctx.action["user_id"]
    world_id = ctx.action["_id"]
    world = ctx.db.worlds.find_one({"_id": world_id})
    if world is None:
        if ctx.db.worlds.find_one({"user_id": user_id, "status": "active"}):
            raise Rejected(HAS_WORLD)
        world = new_world(
            user_id, ctx.now, ctx.config, new_seed() if seed is None else seed
        )
        world["_id"] = world_id
        founders = _founders_of(world, ctx.config)
        ctx.db.worlds.insert_one(world)
    elif ctx.db.blobs.find_one({"world_id": world_id}, {"_id": 1}) is None:
        founders = _founders_of(world, ctx.config)
    else:
        return world_id
    try:
        ctx.db.blobs.insert_many(founders)
    except Exception:
        ctx.db.blobs.delete_many({"world_id": world_id})
        ctx.db.worlds.delete_one({"_id": world_id})
        raise
    return world_id


def _founders_of(world, config):
    """The founders of a world, from its seed, so a retry makes the same ones."""
    return make_founders(
        world["_id"],
        world["created_at"],
        config,
        rng_for(world["seed"], 0, "founders"),
        rng_for(world["seed"], 0, "founders:life"),
    )
