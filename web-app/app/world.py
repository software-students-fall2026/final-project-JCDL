"""The player's own world. The web app reads game state and only ever asks for changes."""

import math

from bson import ObjectId
from flask import (
    Blueprint,
    abort,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from app.auth import login_required
from app.db import (
    active_world,
    get_db,
    now,
    pending_create_world,
    pending_restart,
    request_action,
    request_love,
    request_world,
)
from app.deity import shop
from app.expedition import trips_by_blob
from app.news import new_count
from app.speed import speed_menu, world_speed

bp = Blueprint("world", __name__)

# Only what the page needs. Hidden stats, seed and step never leave the server.
BLOB_FIELDS = {
    "name": 1,
    "named_by_player": 1,
    "genes": 1,
    "life_stage": 1,
    "stats_now": 1,
    "location": 1,
    "rank": 1,
    "generation": 1,
    "parents": 1,
    "origin": 1,
    "health_now": 1,
    "fatigue": 1,
    "love": 1,
    "love_level": 1,
    "mutations": 1,
    "friends": 1,
    "checkpoint_visits": 1,
}

# Love one tap gives. 1, so a blob cannot be filled in a few taps: the
# engine's love numbers (config.love) are tuned for it. Not in the spec or
# config yet.
LOVE_PER_TAP = 1
# Used when the engine has not stored its config yet. Same as its defaults.
DEFAULT_MOST_LOVE = 50
DEFAULT_REFILL_PER_HOUR = 1.25
DEFAULT_LEVEL_STARTS = {"liked": 4, "cared_for": 20, "loved": 40}
# The longest name a player can give, as the engine checks it (engine/naming.py).
LONGEST_NAME = 14
HIDDEN_STATS = {"luck", "talent", "fertility"}
FRIEND_TIERS = (
    "strangers",
    "acquaintances",
    "friends",
    "close_friends",
    "best_friends",
)


@bp.route("/")
@login_required
def home():
    """Show the player's active world, or where its creation is up to."""
    user_id = g.user["_id"]
    restarting = pending_restart(user_id) is not None
    world = None if restarting else active_world(user_id)
    if world is None:
        waiting = restarting or pending_create_world(user_id) is not None
        return render_template("home.html", world=None, waiting=waiting)

    db = get_db()
    db.users.update_one({"_id": user_id}, {"$set": {"last_seen_at": now()}})
    blobs = list(
        db.blobs.find({"world_id": world["_id"], "alive": True}, BLOB_FIELDS).sort(
            "born_at", 1
        )
    )
    return render_template(
        "home.html",
        world=meadow_hud(world, blobs),
        blobs=blobs,
        stage_blobs=stage_blobs(blobs),
        cards=blob_cards(blobs, most_love(), trips_by_blob(world["_id"]), loved_at()),
        refill=love_refill(world),
        speed=speed_menu(world),
        shop=shop(world),
        love_levels=love_levels(),
        love_per_tap=LOVE_PER_TAP,
        news_new=new_count(g.user, world),
        waiting=False,
    )


def spendable(pool):
    """The love the player can really spend, as a whole number.

    Rounded down, never to the nearest: the engine refuses a tap when the pool
    holds less than a tap's love, so 4.6 must show as 4, not 5.
    """
    return math.floor(pool or 0)


def meadow_hud(world, blobs):
    """The numbers the Meadow's corners show, and nothing else from the world.

    Never the seed or the step (data contract section 5). Room counts every living
    blob, because blobs away on expeditions keep their place at home.
    """
    pool = world.get("love_pool") or 0
    cap = world.get("love_cap") or 0
    return {
        "love_pool": spendable(pool),
        "love_cap": round(cap),
        "love_share": min(100, max(0, round(100 * pool / cap))) if cap else 0,
        "deity_points": world.get("deity_points") or 0,
        "living": len(blobs),
        "capacity": world.get("capacity") or 0,
    }


def stage_blobs(blobs):
    """What blob.js needs to draw the blobs at home on the stage, and nothing more."""
    return [
        {
            "id": str(blob["_id"]),
            "name": blob.get("name"),
            "genes": blob.get("genes") or {},
            "life_stage": blob.get("life_stage"),
        }
        for blob in blobs
        if blob.get("location") == "home"
    ]


@bp.route("/meadow/state")
@login_required
def meadow_state():
    """The Meadow's numbers as they are now, for the page to ask every few seconds.

    The engine keeps refilling the love pool and changing the blobs while the page is
    open, so the page polls this instead of showing what it had when it loaded. Only
    what the page already shows: the corner numbers and each living blob's card.
    """
    world = own_world_or_404()
    blobs = list(
        get_db()
        .blobs.find({"world_id": world["_id"], "alive": True}, BLOB_FIELDS)
        .sort("born_at", 1)
    )
    return jsonify(
        {
            "world": meadow_hud(world, blobs),
            "cards": blob_cards(
                blobs, most_love(), trips_by_blob(world["_id"]), loved_at()
            ),
            "home": [blob["id"] for blob in stage_blobs(blobs)],
            "refill": love_refill(world),
            "shop": shop(world),
            "news_new": new_count(g.user, world),
        }
    )


@bp.route("/world/new", methods=("POST",))
@login_required
def new_world():
    """Ask the engine for a world, if the player has none and has not asked yet."""
    request_world(g.user["_id"])
    return redirect(url_for("world.home"))


@bp.route("/world/restart", methods=("POST",))
@login_required
def restart_world():
    """Ask the engine to start the player over with the numbers in the code.

    For demos and for a local database made with older numbers. The page
    waits for the new world the way it waits for a first one.
    """
    user_id = g.user["_id"]
    if pending_restart(user_id) is None:
        request_action(user_id, None, "restart_world", {})
    return redirect(url_for("world.home"))


def love_levels():
    """The love at which each level a blob can earn starts, lowest first.

    From the engine's `love.level_starts`. Beloved is not in it: love alone
    never reaches it (game spec, section 8).
    """
    config = get_db().config.find_one({"_id": "config"}, {"love": 1}) or {}
    starts = {
        **DEFAULT_LEVEL_STARTS,
        **((config.get("love") or {}).get("level_starts") or {}),
    }
    return [
        {"level": level, "starts": starts[level]}
        for level in ("liked", "cared_for", "loved")
    ]


def most_love():
    """The most love one blob can hold, from the engine's config."""
    config = get_db().config.find_one({"_id": "config"}, {"love": 1}) or {}
    return (config.get("love") or {}).get("most_per_blob") or DEFAULT_MOST_LOVE


def loved_at():
    """The love at which a blob is Loved, where its love bar is full."""
    return love_levels()[-1]["starts"]


def blob_cards(blobs, love_max, trips=None, love_full=None):
    """What each blob's stats card shows, keyed by the blob's id.

    `love_full` is the love that fills a card's love bar: where Loved starts,
    so the bar is full exactly when the blob can be made Beloved. A blob can
    hold more, up to `love_max`, which keeps it Loved while love fades.

    Only fields the player may see: never `hidden`, and hidden stat keys are
    taken out of `mutations` (data contract section 5). `trips` is each away
    blob's running trip, as `expedition.trips_by_blob` makes them; a blob at
    home has none.
    """
    trips = trips or {}
    names = {blob["_id"]: blob.get("name") for blob in blobs}
    parent_ids = {pid for blob in blobs for pid in blob.get("parents") or []}
    missing = list(parent_ids - names.keys())
    if missing:
        for parent in get_db().blobs.find({"_id": {"$in": missing}}, {"name": 1}):
            names[parent["_id"]] = parent.get("name")
    return {
        str(blob["_id"]): {
            "name": blob.get("name"),
            "named": bool(blob.get("named_by_player")),
            "genes": blob.get("genes") or {},
            "life_stage": blob.get("life_stage"),
            "rank": blob.get("rank"),
            "generation": blob.get("generation"),
            "parents": [names.get(pid, "Unknown") for pid in blob.get("parents") or []],
            "stats": blob.get("stats_now") or {},
            "health_now": blob.get("health_now"),
            "fatigue": blob.get("fatigue"),
            "love": blob.get("love") or 0,
            "love_max": love_max,
            "love_full": love_full or love_max,
            "love_level": blob.get("love_level") or "stranger",
            "location": blob.get("location"),
            "trip": trips.get(str(blob["_id"])),
            "visits": blob.get("checkpoint_visits") or {},
            "friends": friend_tiers(blob),
            "mutations": [
                key for key in blob.get("mutations") or [] if key not in HIDDEN_STATS
            ],
        }
        for blob in blobs
    }


def own_world_or_404():
    """The signed-in player's active world. Anything else is not found."""
    world = active_world(g.user["_id"])
    if world is None:
        abort(404)
    return world


def object_id_or_404(text):
    """An id from the URL, or not found."""
    if not ObjectId.is_valid(text):
        abort(404)
    return ObjectId(text)


@bp.route("/blobs/<blob_id>/love", methods=("POST",))
@login_required
def give_love(blob_id):
    """Ask the engine to give love to one of the player's own blobs at home.

    The page checks nothing the engine does not check again: the engine has the
    final say on the pool and on where the blob is.
    """
    world = own_world_or_404()
    blob = get_db().blobs.find_one(
        {"_id": object_id_or_404(blob_id), "world_id": world["_id"], "alive": True},
        {"location": 1},
    )
    if blob is None:
        abort(404)
    action_id = request_love(g.user["_id"], world["_id"], blob["_id"], LOVE_PER_TAP)
    return jsonify({"action_id": str(action_id)}), 202


@bp.route("/blobs/<blob_id>/name", methods=("POST",))
@login_required
def name_blob(blob_id):
    """Ask the engine to name one of the player's own living blobs.

    Only the form is checked here: some text, not too long. The engine decides
    whether the blob may be named, which is only while it is a child.
    """
    world = own_world_or_404()
    blob = get_db().blobs.find_one(
        {"_id": object_id_or_404(blob_id), "world_id": world["_id"], "alive": True},
        {"_id": 1},
    )
    if blob is None:
        abort(404)
    body = request.get_json(silent=True)
    name = body.get("name") if isinstance(body, dict) else None
    name = " ".join(name.split()) if isinstance(name, str) else ""
    if not name or len(name) > LONGEST_NAME:
        abort(400)
    action_id = request_action(
        g.user["_id"], world["_id"], "name_blob", {"blob_id": blob["_id"], "name": name}
    )
    return jsonify({"action_id": str(action_id)}), 202


@bp.route("/actions/<action_id>")
@login_required
def action_status(action_id):
    """Where one of the player's own actions is up to, for the page to poll."""
    action = get_db().actions.find_one(
        {"_id": object_id_or_404(action_id), "user_id": g.user["_id"]},
        {"status": 1, "reason": 1, "world_id": 1, "payload": 1},
    )
    if action is None:
        abort(404)
    answer = {"status": action["status"], "reason": action.get("reason")}
    if action["status"] == "done" and action.get("world_id"):
        world = get_db().worlds.find_one(
            {"_id": action["world_id"]}, {"love_pool": 1, "love_cap": 1}
        )
        blob = get_db().blobs.find_one(
            {"_id": (action.get("payload") or {}).get("blob_id")},
            {"love": 1, "love_level": 1},
        )
        if world:
            answer["love_pool"] = spendable(world.get("love_pool"))
            answer["love_cap"] = round(world.get("love_cap") or 0)
        if blob:
            answer["love"] = blob.get("love") or 0
            answer["love_level"] = blob.get("love_level")
    return jsonify(answer)


def friend_tiers(blob):
    """Each friend's id and the pair's friendship tier, without the strength.

    The engine stores each entry as `blob_id`, `strength` and `tier` (data
    contract, `blobs.friends`). Only the tier reaches the browser. A pair with
    no entry is Strangers, and an entry that is not in that shape is skipped.
    """
    tiers = {}
    for entry in blob.get("friends") or []:
        if not isinstance(entry, dict):
            continue
        friend_id = entry.get("blob_id")
        if friend_id is not None and entry.get("tier") in FRIEND_TIERS:
            tiers[str(friend_id)] = entry["tier"]
    return tiers


def love_refill(world):
    """How fast the love pool fills in real time, and how long until it is full.

    The engine adds `love.refill_per_hour` each game hour, up to the cap, and
    the world's speed says how many game seconds pass in each real second (data
    contract, `worlds.speed` and config).
    """
    config = get_db().config.find_one({"_id": "config"}, {"love": 1, "time": 1}) or {}
    per_game_hour = (config.get("love") or {}).get("refill_per_hour")
    per_game_hour = DEFAULT_REFILL_PER_HOUR if per_game_hour is None else per_game_hour
    speed = world_speed(world, config.get("time") or {})
    per_second = max(0.0, per_game_hour * speed / 3600)
    missing = max(0.0, (world.get("love_cap") or 0) - (world.get("love_pool") or 0))
    if missing == 0:
        seconds_to_full = 0
    elif per_second == 0:
        seconds_to_full = None  # never fills on its own
    else:
        seconds_to_full = round(missing / per_second)
    # Four places, so a slow pace such as 1.25 an hour (0.0208 a minute) is
    # not cut short enough to throw off the page's countdown.
    return {"per_minute": round(per_second * 60, 4), "seconds_to_full": seconds_to_full}
