"""Deity points: what the player has, what they can buy, and how they earn more.

The game spec (section 11) has five purchases. Each one is a real action for the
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

# The achievements the game spec lists, in its order, with words for the player.
# `first_wild_mate` is left out: wild blobs are not in the class version.
ACHIEVEMENTS = (
    ("new_generation", "A new generation", "Each time a new generation is born"),
    ("checkpoint_cleared", "A checkpoint cleared", "Once for each checkpoint"),
    ("biome_cleared", "A biome cleared", "All three of its checkpoints"),
    ("evolved_stat", "A new evolved stat", "Once for each evolved stat"),
    ("rank_reached", "A new rank", "Once for each rank"),
    ("first_beloved", "The first Beloved blob", "Once"),
    ("first_big_mutation", "The first big mutation", "Once"),
    ("first_old_age_death", "The first death of old age", "Once"),
    ("all_evolved_stats", "Every evolved stat on one blob", "Once"),
    ("meadow_full", "The Meadow full", "Once"),
)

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
    """The five purchases as the pop-up lists them, with today's prices.

    `state` is `buy` for one the pop-up sends, `owned` when there is nothing
    left to buy, and `on_blob` for one the player starts from a blob's card.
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
        },
        {
            "key": "raise_love_cap",
            "title": "Bigger love pool",
            "blurb": f"Holds {round(world.get('love_cap') or 0)} love now, "
            f"{love.get('cap_raise', DEFAULT_CAP_RAISE)} more after this.",
            "price": price(costs["raise_love_cap"], raises),
            "state": "buy",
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


def pays_text(pays):
    """What an achievement pays, as the pop-up shows it after a plus sign.

    The engine's payment is a number, a list by checkpoint, or a mapping by
    rank. A list or mapping shows as its range, such as `1–3`. None when the
    config names no payment.
    """
    if isinstance(pays, dict):
        pays = list(pays.values())
    if not isinstance(pays, list):
        return pays
    if not pays:
        return None
    low, high = min(pays), max(pays)
    return low if low == high else f"{low}–{high}"


def achievements(world, deity):
    """Every achievement, what it pays and how many times the world has earned it."""
    pays = deity.get("achievements") or {}
    earned = {}
    for entry in world.get("achievements") or []:
        if isinstance(entry, dict) and entry.get("key"):
            earned[entry["key"]] = earned.get(entry["key"], 0) + 1
    rows = []
    for key, title, how in ACHIEVEMENTS:
        row = {
            "key": key,
            "title": title,
            "how": how,
            "points": pays_text(pays.get(key)),
            "earned": earned.get(key, 0),
        }
        if isinstance(pays.get(key), list):
            row["how"] += ", more for each checkpoint further in"
        if isinstance(pays.get(key), dict):
            row["how"] += ", more for each higher rank"
        if key == "new_generation" and "new_generation_fifth" in pays:
            row["how"] += f", {pays['new_generation_fifth']} for every fifth"
        rows.append(row)
    return rows


def matchmaking_adults(world):
    """The adults at home, oldest first: the blobs Matchmake can pick from."""
    blobs = (
        get_db()
        .blobs.find(
            {
                "world_id": world["_id"],
                "alive": True,
                "life_stage": "adult",
                "location": "home",
            },
            {"name": 1, "genes": 1},
        )
        .sort("born_at", 1)
    )
    return [
        {
            "id": str(blob["_id"]),
            "name": blob.get("name"),
            "genes": blob.get("genes") or {},
        }
        for blob in blobs
    ]


def own_world_or_404():
    """The signed-in player's active world. Anything else is not found."""
    world = active_world(g.user["_id"])
    if world is None:
        abort(404)
    return world


@bp.route("/deity")
@login_required
def deity_powers():
    """The deity points pop-up's contents, as JSON."""
    world = own_world_or_404()
    config = deity_config()
    return jsonify(
        {
            "points": world.get("deity_points") or 0,
            "purchases": purchases(world, config),
            "achievements": achievements(world, config[0]),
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
