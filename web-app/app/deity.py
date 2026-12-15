"""Deity points: what the player has, what they can buy, and how they earn more.

The game spec (section 11) has five purchases. The page offers each one where it
is used: the Desert on the map, a bigger love pool in "Your love", more room in
"Your blobs", Beloved on a blob's card and Matchmake from its own button. Each
one is a real action for the
engine (data contract, `actions`). The web app only checks that a request is well
formed and about the player's own world and blobs; the engine judges the rest,
deity points included, and marks the action done or rejected. The page follows
the action through GET /actions/<id>, as giving love does.

Prices and payouts come from the engine's `config.deity`. The values below are
used only until the engine has stored its config, and match its defaults.
"""

from bson import ObjectId
from flask import Blueprint, abort, g, jsonify, request

from app.auth import login_required
from app.db import active_world, get_db, request_action

bp = Blueprint("deity", __name__)

DEFAULT_COSTS = {
    "open_biome": 6,
    "matchmake": 2,
    "make_beloved": 5,
    "raise_love_cap": {"first": 2, "step": 1},
    "expand_meadow": {"first": 2, "step": 2},
}
DEFAULT_CAP_RAISE = 5
DEFAULT_FIRST_ROOM = 2
DEFAULT_ROOM_STEP = 1

# Every biome, in the order they open (data contract, Biome).
BIOMES = {
    "whispering_woods": "Whispering Woods",
    "sunscorch_desert": "Sunscorch Desert",
}

# The ranks above Rookie, lowest first (data contract, Rank).
RANKS = (
    "experienced",
    "professional",
    "hardened",
    "veteran",
    "master",
    "grandmaster",
)
# How many evolved stats there are (data contract, section 3).
EVOLVED_STATS = 5
CHECKPOINTS = 3
# Achievements earned once per world, in the game spec's order, with the words
# the player reads. `first_wild_mate` is left out: wild blobs are not in the
# class version.
FIRSTS = (
    ("first_beloved", "First Beloved"),
    ("first_big_mutation", "First big mutation"),
    ("first_old_age_death", "First death of old age"),
    ("all_evolved_stats", "Every evolved stat on one blob"),
    ("meadow_full", "The Meadow is full"),
)
# Generations are shown five at a time, as every fifth pays more.
GENERATION_ROW = 5
DEFAULT_MAX_TIMES_BRED = 3

PURCHASES = (
    "open_biome",
    "expand_meadow",
    "raise_love_cap",
    "matchmake",
    "make_beloved",
)


def deity_config():
    """The engine's `deity`, `meadow` and `love` config groups, or empty ones."""
    config = (
        get_db().config.find_one(
            {"_id": "config"}, {"deity": 1, "meadow": 1, "love": 1}
        )
        or {}
    )
    return (
        config.get("deity") or {},
        config.get("meadow") or {},
        config.get("love") or {},
    )


def price(cost, times_bought):
    """What a purchase costs now. A cost with a step rises by it each time."""
    if isinstance(cost, dict):
        return (cost.get("first") or 0) + (cost.get("step") or 0) * times_bought
    return cost or 0


def next_biome(world):
    """The first biome the world has not opened yet, or None when all are."""
    opened = world.get("open_biomes") or ["whispering_woods"]
    return next((key for key in BIOMES if key not in opened), None)


def purchases(world, config):
    """The five purchases with today's prices, for the page to offer in place.

    `state` is `buy` for one the page sends as it is, `owned` when there is
    nothing left to buy, and `on_blob` for one the player starts from a blob's
    card. `adds` is how much a bigger love pool or a bigger Meadow adds.
    """
    deity, meadow, love = config
    costs = {**DEFAULT_COSTS, **(deity.get("costs") or {})}
    expansions = world.get("meadow_expansions") or 0
    raises = world.get("love_cap_raises") or 0
    room = meadow.get("first_room", DEFAULT_FIRST_ROOM) + expansions * meadow.get(
        "room_step", DEFAULT_ROOM_STEP
    )
    biome = next_biome(world)
    return [
        {
            "key": "open_biome",
            "title": f"Open the {BIOMES[biome]}" if biome else "Every biome is open",
            "blurb": (
                "A second, harsher biome on the map."
                if biome
                else "The Sunscorch Desert is already open."
            ),
            "price": price(costs["open_biome"], 0),
            "state": "buy" if biome else "owned",
            "biome": biome,
        },
        {
            "key": "expand_meadow",
            "title": "Expand the Meadow",
            "blurb": f"Room for {world.get('capacity') or 0} blobs now, "
            f"and {room} more after this.",
            "price": price(costs["expand_meadow"], expansions),
            "state": "buy",
            "adds": room,
        },
        {
            "key": "raise_love_cap",
            "title": "Bigger love pool",
            "blurb": f"Holds {round(world.get('love_cap') or 0)} love now, "
            f"{love.get('cap_raise', DEFAULT_CAP_RAISE)} more after this.",
            "price": price(costs["raise_love_cap"], raises),
            "state": "buy",
            "adds": love.get("cap_raise", DEFAULT_CAP_RAISE),
        },
        {
            "key": "matchmake",
            "title": "Matchmake",
            "blurb": "Pick two adults at home to have children.",
            "price": price(costs["matchmake"], 0),
            "state": "buy",
        },
        {
            "key": "make_beloved",
            "title": "Make a blob Beloved",
            "blurb": "Do this from the card of a blob that is already Loved.",
            "price": price(costs["make_beloved"], 0),
            "state": "on_blob",
        },
    ]


def pay_for(pays, number=None, item=None):
    """What one achievement pays, as the engine reads its config.

    A number pays the same every time. A list pays by `number`, counted from
    1, and its last entry pays for any number past its end. A mapping pays by
    `item`. None when the config names no payment.
    """
    if isinstance(pays, dict):
        return pays.get(item)
    if isinstance(pays, list):
        if not pays:
            return None
        return pays[min(number or 1, len(pays)) - 1]
    return pays


def title_of(value):
    """An enum value as a name: `whispering_woods` is "Whispering woods"."""
    text = str(value or "").replace("_", " ")
    return text[:1].upper() + text[1:]


def earned_items(world):
    """Each achievement key the world has earned, with the items it was earned for."""
    earned = {}
    for entry in world.get("achievements") or []:
        if isinstance(entry, dict) and entry.get("key"):
            earned.setdefault(entry["key"], []).append(entry.get("item"))
    return earned


def generation_pay(pays, number):
    """What generation `number` pays, as the engine reads its config.

    A list pays by the generation's place in its five. A number pays that
    every time, with `new_generation_fifth` for every fifth when it is set.
    """
    each = pays.get("new_generation")
    if isinstance(each, list):
        return each[(number - 1) % len(each)] if each else None
    if number % GENERATION_ROW == 0:
        return pays.get("new_generation_fifth", each)
    return each


def generation_track(pays, earned):
    """Five generations at a time: the row that holds the next one to be born."""
    numbers = [item for item in earned if isinstance(item, int)]
    first = (max(numbers, default=0) // GENERATION_ROW) * GENERATION_ROW + 1
    return [
        {
            "label": f"Generation {number}",
            "pays": generation_pay(pays, number),
            "earned": number in numbers,
        }
        for number in range(first, first + GENERATION_ROW)
    ]


def tree(world, deity):
    """Every achievement as the Achievements pop-up draws it: tracks of nodes.

    Each node has the words the player reads, the deity points it pays and
    whether the world has earned it. Evolved stats are counted, not named:
    the second node is earned once the world has found any two.
    """
    pays = deity.get("achievements") or {}
    earned = earned_items(world)
    found = len(earned.get("evolved_stat", []))
    tracks = [
        {
            "title": "Evolved stats",
            "nodes": [
                {
                    "label": "1 found" if number == 1 else f"{number} found",
                    "pays": pay_for(pays.get("evolved_stat"), number),
                    "earned": found >= number,
                }
                for number in range(1, EVOLVED_STATS + 1)
            ],
        },
        {
            "title": "New generations",
            "nodes": generation_track(pays, earned.get("new_generation", [])),
        },
        {
            "title": "Ranks",
            "nodes": [
                {
                    "label": title_of(rank),
                    "pays": pay_for(pays.get("rank_reached"), item=rank),
                    "earned": rank in earned.get("rank_reached", []),
                }
                for rank in RANKS
            ],
        },
    ]
    for biome, name in BIOMES.items():
        nodes = [
            {
                "label": f"Checkpoint {number}",
                "pays": pay_for(pays.get("checkpoint_cleared"), number),
                "earned": f"{biome}:{number}" in earned.get("checkpoint_cleared", []),
            }
            for number in range(1, CHECKPOINTS + 1)
        ]
        nodes.append(
            {
                "label": "All three",
                "pays": pay_for(pays.get("biome_cleared")),
                "earned": biome in earned.get("biome_cleared", []),
            }
        )
        tracks.append({"title": name, "nodes": nodes})
    tracks.append(
        {
            "title": "Firsts",
            "nodes": [
                {
                    "label": words,
                    "pays": pay_for(pays.get(key)),
                    "earned": key in earned,
                }
                for key, words in FIRSTS
            ],
        }
    )
    return tracks


def most_breedings():
    """How many times a blob can have children in its life, from the config."""
    config = get_db().config.find_one({"_id": "config"}, {"breeding": 1}) or {}
    most = (config.get("breeding") or {}).get("max_times_bred")
    return DEFAULT_MAX_TIMES_BRED if most is None else most


def matchmaking_adults(world):
    """The blobs Matchmake can pick from, oldest first.

    Only adults at home that have breedings left (game spec, section 11). The
    rest between breedings does not apply to a Matchmake, so it is not checked.
    The engine still has the final say.
    """
    blobs = (
        get_db()
        .blobs.find(
            {
                "world_id": world["_id"],
                "alive": True,
                "life_stage": "adult",
                "location": "home",
            },
            {"name": 1, "genes": 1, "times_bred": 1},
        )
        .sort("born_at", 1)
    )
    most = most_breedings()
    return [
        {
            "id": str(blob["_id"]),
            "name": blob.get("name"),
            "genes": blob.get("genes") or {},
            "left": most - (blob.get("times_bred") or 0),
        }
        for blob in blobs
        if (blob.get("times_bred") or 0) < most
    ]


def shop(world):
    """The purchases keyed by their action type, for the Meadow page's own data."""
    return {item["key"]: item for item in purchases(world, deity_config())}


def own_world_or_404():
    """The signed-in player's active world. Anything else is not found."""
    world = active_world(g.user["_id"])
    if world is None:
        abort(404)
    return world


@bp.route("/deity")
@login_required
def deity_powers():
    """The points, prices, achievements and Matchmake's blobs, as JSON."""
    world = own_world_or_404()
    config = deity_config()
    return jsonify(
        {
            "points": world.get("deity_points") or 0,
            "purchases": purchases(world, config),
            "tree": tree(world, config[0]),
            "adults": matchmaking_adults(world),
        }
    )


def own_blob_id(world, value):
    """A living blob of this world named by its id, or a 400."""
    if not isinstance(value, str) or not ObjectId.is_valid(value):
        abort(400)
    blob = get_db().blobs.find_one(
        {"_id": ObjectId(value), "world_id": world["_id"], "alive": True}, {"_id": 1}
    )
    if blob is None:
        abort(400)
    return blob["_id"]


def payload_for(purchase, world, body):
    """The action's payload for one purchase, checked for form only, or a 400."""
    if purchase == "open_biome":
        if body.get("biome") not in BIOMES:
            abort(400)
        return {"biome": body["biome"]}
    if purchase == "matchmake":
        blob_a = own_blob_id(world, body.get("blob_a"))
        blob_b = own_blob_id(world, body.get("blob_b"))
        if blob_a == blob_b:
            abort(400)
        return {"blob_a": blob_a, "blob_b": blob_b}
    if purchase == "make_beloved":
        return {"blob_id": own_blob_id(world, body.get("blob_id"))}
    return {}


@bp.route("/deity/<purchase>", methods=("POST",))
@login_required
def buy(purchase):
    """Ask the engine for one purchase. The page then polls /actions/<id>."""
    if purchase not in PURCHASES:
        abort(404)
    world = own_world_or_404()
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        body = {}
    payload = payload_for(purchase, world, body)
    action_id = request_action(g.user["_id"], world["_id"], purchase, payload)
    return jsonify({"action_id": str(action_id)}), 202
