"""Pairing: blobs at home pair up and have children (spec section 9).

On every step each pair of blobs that are able to breed gets one roll to
pair, set by `config.breeding.pair_chance_per_hour`. A closer friendship
(`config.friends.tier_pairing`) and a higher love level
(`config.love.level_effects`) make the pair likelier. A pair that wins its
roll has the children `count_children` gives it, each one made by `inherit`.

A pairing that gives no children changes nothing: the two blobs have not
bred, so they need no rest and can pair again. A blob has children at most
once in a step. No child is born past the Meadow's capacity, which counts
every living blob, at home or away.

The limits and the inheritance are the rules of engine/breeding.py and
genes/inheritance.py. This module only decides who pairs and stores the
result. The rule functions at the top are pure. Only the tick step and the
function that stores a litter touch MongoDB.

A Matchmake (spec section 11) is the same breeding, asked for by the player
and paid for with deity points. The rest between breedings does not apply,
and it always gives at least one child.

Crash safety, the rule engine/clock.py states: the parents are written
first, then the children, then the world, and the news and the
achievements last. So a crash can
lose a litter or an event, but never gives a pair children twice. A crash
after the children are stored and before the world is written leaves
`worlds.generation` one litter behind, until the next child of that
generation or a higher one is born.
"""

import itertools

from engine.achievements import award_for_births
from engine.actions import NO_BLOB_FOUND, NOT_UNDERSTOOD, Rejected
from engine.ageing import age_factor, draw_life, life_stage, stage_lengths, stats_at
from engine.breeding import can_breed, count_children, pair_can_breed
from engine.events import add_event
from engine.friends import ACQUAINTANCES, STRANGERS
from engine.names import auto_name
from engine.purchases import cost_of, spend
from engine.registry import action_handler, tick_step
from engine.rng import rng_for
from genes import table
from genes.inheritance import inherit

HOUR = 60 * 60
HOME = "home"
# How many decimals a stored number keeps, like a founder's.
DECIMALS = 2

MEADOW_FULL = "The Meadow is full. Expand it before a Matchmake."
NOT_ABLE = "Both blobs must be living adults at home with breedings left."


def friendship_tier(blob, other_id):
    """The tier of a blob's friendship with another, from its `friends`.

    A pair with no entry is Strangers. Before tiers an entry was a bare id,
    which counts as Acquaintances, as engine/friends.py reads it.
    """
    for entry in blob["friends"]:
        if isinstance(entry, dict):
            if entry["blob_id"] == other_id:
                return entry["tier"]
        elif entry == other_id:
            return ACQUAINTANCES
    return STRANGERS


def pair_chance(first, second, game_seconds, config):
    """The chance that two blobs pair in a step of this length.

    The config gives the chance for one game hour, and a step gets its share
    of it, as a meeting does in engine/friends.py. That is multiplied by the
    pair's friendship tier and by the average of what the two love levels
    give. The result is held between 0 and 1.
    """
    per_hour = min(1.0, max(0.0, config["breeding"]["pair_chance_per_hour"]))
    chance = per_hour * max(0.0, game_seconds) / HOUR
    tier = friendship_tier(first, second["_id"])
    chance *= config["friends"]["tier_pairing"][tier]
    effects = config["love"]["level_effects"]
    loves = [effects[blob["love_level"]]["pairing"] for blob in (first, second)]
    chance *= sum(loves) / len(loves)
    return min(1.0, max(0.0, chance))


def _rounded(values):
    """A group of stats with every number kept to two decimals."""
    return {key: round(value, DECIMALS) for key, value in values.items()}


def _rounded_genes(genes):
    """Look genes with every number kept to two decimals.

    A word is left as it is. An angle that rounds up to the full wheel goes
    back to 0, so it stays on the wheel.
    """
    rounded = {}
    for key, value in genes.items():
        kind = table.GENES[key].kind
        if kind != table.WORD:
            value = round(value, DECIMALS)
        if kind == table.WHEEL:
            value %= table.WHEEL_SIZE
        rounded[key] = value
    return rounded


def make_child(inherited, world_id, now, config, rng):
    """One newborn blob, as `blobs` stores it, from what `inherit` returned.

    A child is born at home at age 0, at full health for its age and with
    no fatigue, no love and no friends. Its full-grown stats are kept to two
    decimals, like a founder's, and `stats_now` is what they are at birth.
    Its `life` is `inherited["life"]` when the caller drew one (see
    `_have_children`), and the usual one in the config otherwise.
    """
    life = inherited.get("life") or stage_lengths(None, config)
    grown = {
        "base": _rounded(inherited["base"]),
        "evolved": _rounded(inherited["evolved"]),
        "life": life,
    }
    stats = stats_at(grown, age_factor(0, grown, config))
    # Every field of the contract is written out here, as it is for a founder
    # in engine/create_world.py, so the two lists look alike.
    # pylint: disable=duplicate-code
    return {
        "world_id": world_id,
        "name": auto_name(rng),
        "named_by_player": False,
        "origin": "born",
        "parents": list(inherited["parents"]),
        "found_by": None,
        "generation": inherited["generation"],
        "born_at": now,
        "genes": _rounded_genes(inherited["genes"]),
        "mutations": list(inherited["mutations"]),
        "life": life,
        "base": grown["base"],
        "evolved": grown["evolved"],
        "stats_now": stats,
        "hidden": _rounded(inherited["hidden"]),
        "age": 0,
        "life_stage": life_stage(0, config, grown),
        "health_now": stats["health"],
        "fatigue": 0,
        "love": 0,
        "love_level": "stranger",
        "rank": inherited["rank"],
        "location": HOME,
        "expedition_id": None,
        "checkpoint_visits": {},
        "stats_history": [],
        "friends": [],
        "times_bred": 0,
        "last_bred_at": None,
        "alive": True,
        "died_at": None,
        "death_cause": None,
    }


def pairs_that_pair(blobs, game_seconds, config, rng):
    """The pairs of these blobs that win their roll, in the order to take them.

    The pairs are shuffled first, so that when a blob wins with two others
    the one it has children with is not always the oldest. Every pair then
    gets its roll, whatever the others rolled.
    """
    pairs = list(itertools.combinations(blobs, 2))
    rng.shuffle(pairs)
    return [
        pair
        for pair in pairs
        if rng.random() < pair_chance(*pair, game_seconds, config)
    ]


def grandparents_of(ctx, pair):
    """The parents of the two blobs of a pair, living or dead, as far as known."""
    ids = list(dict.fromkeys(parent for blob in pair for parent in blob["parents"]))
    if not ids:
        return []
    found = ctx.db.blobs.find({"_id": {"$in": ids}, "world_id": ctx.world["_id"]})
    known = {blob["_id"]: blob for blob in found}
    return [known[blob_id] for blob_id in ids if blob_id in known]


def _have_children(ctx, pair, count, rng, life_rng):
    """Store the children of one pairing, in the order the module docstring gives.

    `life_rng` draws each child's life, apart from `rng`, so drawing lives
    does not change who is born or what they inherit.
    """
    world_id = ctx.world["_id"]
    grandparents = grandparents_of(ctx, pair)
    children = [
        make_child(
            {
                **inherit(pair, grandparents, ctx.config, rng),
                "life": draw_life(ctx.config, life_rng),
            },
            world_id,
            ctx.now,
            ctx.config,
            rng,
        )
        for _ in range(count)
    ]
    parent_ids = [blob["_id"] for blob in pair]
    ctx.db.blobs.update_many(
        {"_id": {"$in": parent_ids}},
        {"$inc": {"times_bred": 1}, "$set": {"last_bred_at": ctx.now}},
    )
    child_ids = ctx.db.blobs.insert_many(children).inserted_ids
    generation = max(child["generation"] for child in children)
    ctx.db.worlds.update_one({"_id": world_id}, {"$max": {"generation": generation}})
    for child_id in child_ids:
        add_event(ctx, "born", [child_id, *parent_ids])
    award_for_births(ctx, children)


@tick_step(order=40)
def pair_blobs(ctx):
    """Let the blobs of a world pair up and have children.

    This runs after ageing, love, trips and friends, so it sees this step's
    life stages, love levels, homecomings and friendship tiers. Blobs are
    taken in the order of their ids, so the lower id comes first in a
    child's `parents` and in its `born` event.
    """
    found = ctx.db.blobs.find({"world_id": ctx.world["_id"], "alive": True})
    living = list(found.sort("_id", 1))
    room = ctx.world["capacity"] - len(living)
    able = [blob for blob in living if can_breed(blob, ctx.now, ctx.config)]
    bred = set()
    for pair in pairs_that_pair(able, ctx.game_seconds, ctx.config, ctx.rng):
        if bred.intersection(blob["_id"] for blob in pair):
            continue
        if not pair_can_breed(pair, room, ctx.now, ctx.config):
            continue
        count = count_children(pair, room, ctx.config, ctx.rng)
        if count == 0:
            continue
        label = f"pair_blobs:life:{pair[0]['_id']}:{pair[1]['_id']}"
        life_rng = rng_for(ctx.world["seed"], ctx.step, label)
        _have_children(ctx, pair, count, ctx.rng, life_rng)
        room -= count
        bred.update(blob["_id"] for blob in pair)


@action_handler("matchmake")
def matchmake(ctx):
    """Spend deity points to have two blobs of the player's choice breed.

    Both must be living adults at home with breedings left, and the Meadow
    must have room. The rest between breedings does not apply. The children
    are rolled as for a pairing of their own, but a Matchmake always gives
    at least one, so the points are never spent for nothing. The points are
    taken before anything is stored, so no child is ever born for free. The
    rolls come from a generator seeded by the world and the action, so the
    same action gives the same children.
    """
    ids = [ctx.payload.get("blob_a"), ctx.payload.get("blob_b")]
    if None in ids or ids[0] == ids[1]:
        raise Rejected(NOT_UNDERSTOOD)
    world_id = ctx.world["_id"]
    found = ctx.db.blobs.find({"_id": {"$in": ids}, "world_id": world_id})
    known = {blob["_id"]: blob for blob in found}
    if len(known) != len(ids):
        raise Rejected(NO_BLOB_FOUND)
    # The lower id first, as a pairing of their own has it.
    pair = [known[blob_id] for blob_id in sorted(ids)]
    living = ctx.db.blobs.count_documents({"world_id": world_id, "alive": True})
    room = ctx.world["capacity"] - living
    if not all(can_breed(blob, ctx.now, ctx.config, matchmake=True) for blob in pair):
        raise Rejected(NOT_ABLE)
    if room <= 0:
        raise Rejected(MEADOW_FULL)
    rng = rng_for(
        ctx.world["seed"], ctx.world["step"], f"matchmake:{ctx.action['_id']}"
    )
    count = max(1, count_children(pair, room, ctx.config, rng))
    spend(ctx, cost_of(ctx.config, "matchmake"))
    life_rng = rng_for(
        ctx.world["seed"], ctx.world["step"], f"matchmake:{ctx.action['_id']}:life"
    )
    _have_children(ctx, pair, count, rng, life_rng)
