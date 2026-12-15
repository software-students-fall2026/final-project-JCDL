"""Expeditions: the map, the stats check before a blob sets off, and the two requests.

The player sends a blob to a checkpoint, and chooses for a blob that waits at one
(game spec, section 12). Both are actions for the engine, which is the only judge
of the rules. This module only reads: where each blob that is away is, what the
next checkpoint recommends next to the blob's own stats, and about how long a
stretch takes.

The times are estimates. The engine moves each one up or down by chance
(`travel.spread`), so the page always says "about".

Never sent to a browser: an expedition's `doomed_at` and `rolled` (data contract,
section 5). Only the fields named in TRIP_FIELDS are read at all.
"""

import math
from datetime import timezone

from bson import ObjectId
from flask import Blueprint, abort, g, jsonify, request

from app.auth import login_required
from app.db import active_world, get_db, now, request_action
from app.deity import pay_for

bp = Blueprint("expedition", __name__)

# Every biome, in the order they open (data contract, Biome).
BIOMES = {
    "whispering_woods": "Whispering Woods",
    "sunscorch_desert": "Sunscorch Desert",
}
CHOICES = ("keep_going", "come_home")
CHECKPOINTS = 3

# Used when the engine's config does not name them. Same as its defaults.
DEFAULT_LOW_AT = 0.75
DEFAULT_TIRED_SHARE = 0.4
DEFAULT_KNOWN_FACTOR = 0.5
DEFAULT_SPEED = 1
# A blob below this share of its Health is hurt, and the stats check says so.
# Not in the config yet.
DEFAULT_HURT_AT = 0.6

# All the page may know of a trip. Never `doomed_at` or `rolled`.
TRIP_FIELDS = {
    "blob_id": 1,
    "biome": 1,
    "checkpoint": 1,
    "target": 1,
    "heading": 1,
    "stretch_started_at": 1,
    "next_change_at": 1,
    "log": 1,
}
PLAN_FIELDS = {
    "name": 1,
    "stats_now": 1,
    "health_now": 1,
    "fatigue": 1,
    "location": 1,
    "expedition_id": 1,
    "checkpoint_visits": 1,
}


def curve_value(curve, x):
    """The value of a config curve at x (data contract, "Curves").

    The web app cannot call the engine, so it reads the three shapes itself.
    An unknown shape counts as 1, which leaves a travel time as the config
    gives it.
    """
    shape = curve.get("shape")
    if shape == "linear":
        x0, x1 = curve["x0"], curve["x1"]
        if x <= x0:
            return curve["y0"]
        if x >= x1:
            return curve["y1"]
        return curve["y0"] + (x - x0) / (x1 - x0) * (curve["y1"] - curve["y0"])
    if shape == "logistic":
        exponent = -curve["steepness"] * (x - curve["midpoint"])
        exponent = max(-700.0, min(700.0, exponent))
        return curve["y0"] + (curve["y1"] - curve["y0"]) / (1 + math.exp(exponent))
    if shape == "exponential":
        exponent = max(-700.0, min(700.0, -curve["rate"] * max(x, 0)))
        return curve["y1"] + (curve["y0"] - curve["y1"]) * math.exp(exponent)
    return 1


def game_config(world=None):
    """The config groups this module reads, each one a dictionary.

    Given a world, `time.speed` is that world's own speed when it has one, so
    travel times read at the pace the player picked (data contract,
    `worlds.speed`).
    """
    config = (
        get_db().config.find_one({"_id": "config"}, {"expeditions": 1, "time": 1}) or {}
    )
    time = dict(config.get("time") or {})
    if world is not None and world.get("speed") is not None:
        time["speed"] = world["speed"]
    return config.get("expeditions") or {}, time


def checkpoints_of(settings, biome):
    """A biome's checkpoints from the config, the first entry for checkpoint 1."""
    return ((settings.get("biomes") or {}).get(biome) or {}).get("checkpoints") or []


def visits_of(blob, biome):
    """How many times the blob has reached each checkpoint of a biome."""
    counts = list((blob.get("checkpoint_visits") or {}).get(biome) or [])
    return (counts + [0] * CHECKPOINTS)[:CHECKPOINTS]


def stretch_seconds(blob, stretch, known, config):
    """About how many real seconds one stretch takes this blob.

    As the engine works it out (game spec, section 12): the stretch's time,
    shorter for a faster blob and for a path the blob knows, at the world's
    speed. Without the chance the engine adds. None while the clock is stopped.
    """
    settings, time = config
    travel = settings.get("travel") or {}
    speed = time.get("speed", DEFAULT_SPEED)
    if not speed or speed <= 0:
        return None
    seconds = stretch.get("travel_seconds") or 0
    if travel.get("speed_curve"):
        own = (blob.get("stats_now") or {}).get("speed") or 0
        seconds *= curve_value(travel["speed_curve"], own)
    if known:
        seconds *= travel.get("known_path_factor", DEFAULT_KNOWN_FACTOR)
    return max(0.0, seconds) / speed


def about_seconds(blob, biome, numbers, config, known=None):
    """About how long the stretches to the checkpoints in `numbers` take.

    `known` forces every stretch to count as known or not. Left out, each
    stretch is known when the blob has reached its checkpoint before. The way
    home is the same stretches, always known.
    """
    stretches = checkpoints_of(config[0], biome)
    visits = visits_of(blob, biome)
    total = 0.0
    for number in numbers:
        if number > len(stretches):
            return None
        is_known = visits[number - 1] > 0 if known is None else known
        seconds = stretch_seconds(blob, stretches[number - 1], is_known, config)
        if seconds is None:
            return None
        total += seconds
    return round(total)


def colour(has, recommended, low_at):
    """How one stat compares with the recommended level: green, gold or red.

    Green at or above the level, gold from `low_at` of it, red below (data
    contract, `readiness.low_at`). An evolved stat the blob lacks is red.
    """
    if has is None:
        return "red"
    if has >= recommended:
        return "green"
    return "gold" if has >= low_at * recommended else "red"


def stats_check(blob, stretch, low_at):
    """One row per stat a checkpoint tests: the level it recommends and the blob's own."""
    stats = blob.get("stats_now") or {}
    return [
        {
            "key": key,
            "recommended": level,
            "has": stats.get(key),
            "colour": colour(stats.get(key), level, low_at),
        }
        for key, level in (stretch.get("recommended") or {}).items()
    ]


def warnings(blob, settings):
    """Whether the blob is tired or hurt, for the warning before it sets off."""
    stats = blob.get("stats_now") or {}
    stamina = stats.get("stamina") or 0
    health = stats.get("health") or 0
    fatigue = settings.get("fatigue") or {}
    readiness = settings.get("readiness") or {}
    tired_share = fatigue.get("tired_share", DEFAULT_TIRED_SHARE)
    hurt_at = readiness.get("hurt_at", DEFAULT_HURT_AT)
    return {
        "tired": stamina > 0 and (blob.get("fatigue") or 0) / stamina > tired_share,
        "hurt": health > 0 and (blob.get("health_now") or 0) / health < hurt_at,
    }


def as_utc(moment):
    """A stored time as an aware UTC time. MongoDB hands times back without a zone."""
    if moment.tzinfo is None:
        return moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def trip_gains(log, waiting):
    """What the trip has added so far, as the blob's card shows it.

    While the blob waits, only the checkpoint it is at. Once it is sent on, or
    walks home, the whole trip (game spec, "Seeing the gains").
    """
    entries = [entry for entry in log or [] if isinstance(entry, dict)]
    if waiting:
        entries = entries[-1:]
    gains = {}
    for entry in entries:
        for key, amount in (entry.get("gains") or {}).items():
            gains[key] = round(gains.get(key, 0) + amount, 2)
    new_rank = any(entry.get("result") == "breakthrough" for entry in entries)
    return gains, new_rank


def trip_summary(trip, moment):
    """One running trip as a blob's card and the map show it.

    `state` is `waiting` at a checkpoint, `exploring` towards one or
    `coming_home`. `share` is how much of the stretch is behind the blob, from
    0 to 1, and `seconds_left` how long the rest takes.
    """
    heading = trip.get("heading")
    state = {"onward": "exploring", "home": "coming_home"}.get(heading, "waiting")
    share, seconds_left = 0.0, None
    start, end = trip.get("stretch_started_at"), trip.get("next_change_at")
    if state != "waiting" and start and end:
        whole = (as_utc(end) - as_utc(start)).total_seconds()
        left = (as_utc(end) - moment).total_seconds()
        seconds_left = max(0, round(left))
        share = min(1.0, max(0.0, 1 - left / whole)) if whole > 0 else 1.0
    gains, new_rank = trip_gains(trip.get("log"), state == "waiting")
    biome = trip.get("biome")
    return {
        "biome": biome,
        "biome_name": BIOMES.get(biome, "an expedition"),
        "checkpoint": trip.get("checkpoint") or 0,
        "target": trip.get("target") or 0,
        "state": state,
        "share": round(share, 4),
        "seconds_left": seconds_left,
        "gains": gains,
        "new_rank": new_rank,
    }


def trips_by_blob(world_id):
    """Every running trip of a world, keyed by its blob's id as text."""
    moment = now()
    found = get_db().expeditions.find(
        {"world_id": world_id, "status": "running"}, TRIP_FIELDS
    )
    return {str(trip["blob_id"]): trip_summary(trip, moment) for trip in found}


def own_world_or_404():
    """The signed-in player's active world. Anything else is not found."""
    world = active_world(g.user["_id"])
    if world is None:
        abort(404)
    return world


def own_blob(world, value, status=404):
    """A living blob of this world named by its id, or the given error."""
    if not isinstance(value, str) or not ObjectId.is_valid(value):
        abort(status)
    blob = get_db().blobs.find_one(
        {"_id": ObjectId(value), "world_id": world["_id"], "alive": True}, PLAN_FIELDS
    )
    if blob is None:
        abort(status)
    return blob


def reached(world, biome):
    """For each checkpoint of a biome, whether any blob of the world has cleared it.

    Read from the world's achievements, so it still counts once the blob that
    got there has died.
    """
    cleared = {
        entry.get("item")
        for entry in world.get("achievements") or []
        if isinstance(entry, dict) and entry.get("key") == "checkpoint_cleared"
    }
    return [f"{biome}:{number}" in cleared for number in range(1, CHECKPOINTS + 1)]


def first_clear_pay(world, biome, count):
    """The deity points each checkpoint of a biome still pays, in order.

    A checkpoint pays once, the first time any blob of the world clears it, so
    one already cleared pays 0. The last checkpoint also carries what clearing
    the whole biome pays. Read from `deity.achievements` in the config.
    """
    config = get_db().config.find_one({"_id": "config"}, {"deity": 1}) or {}
    pays = (config.get("deity") or {}).get("achievements") or {}
    been = reached(world, biome)
    answer = [
        (
            0
            if been[number - 1]
            else pay_for(pays.get("checkpoint_cleared"), number, f"{biome}:{number}")
            or 0
        )
        for number in range(1, count + 1)
    ]
    whole = any(
        isinstance(entry, dict)
        and entry.get("key") == "biome_cleared"
        and entry.get("item") == biome
        for entry in world.get("achievements") or []
    )
    if answer and not whole:
        answer[-1] += pay_for(pays.get("biome_cleared")) or 0
    return answer


def biome_list(world, settings):
    """Every biome as the map draws it: open or locked, and its checkpoints."""
    opened = world.get("open_biomes") or ["whispering_woods"]
    answer = []
    for key, name in BIOMES.items():
        been = reached(world, key)
        answer.append(
            {
                "key": key,
                "name": name,
                "open": key in opened,
                "checkpoints": [
                    {"number": number, "reached": been[number - 1]}
                    for number in range(1, len(checkpoints_of(settings, key)) + 1)
                ],
            }
        )
    return answer


def destinations(world, blob, biome, config):
    """Each checkpoint the blob could be sent to, with its time and its stats check.

    A checkpoint is allowed when it is the first, or the blob has reached the
    one before it on an earlier trip. `earns` is the deity points the trip
    would pay if the blob gets there: every checkpoint on the way that no blob
    of the world has cleared yet.
    """
    settings = config[0]
    low_at = (settings.get("readiness") or {}).get("low_at", DEFAULT_LOW_AT)
    visits = visits_of(blob, biome)
    stretches = checkpoints_of(settings, biome)
    pays = first_clear_pay(world, biome, len(stretches))
    answer = []
    for number, stretch in enumerate(stretches, start=1):
        answer.append(
            {
                "checkpoint": number,
                "allowed": number == 1 or visits[number - 2] > 0,
                "about_seconds": about_seconds(
                    blob, biome, range(1, number + 1), config
                ),
                "visits": visits[number - 1],
                "earns": sum(pays[:number]),
                "check": stats_check(blob, stretch, low_at),
            }
        )
    return answer


def onward(world, blob, config):
    """What a waiting blob's two choices mean: the next checkpoint and the way home."""
    trip = get_db().expeditions.find_one(
        {"_id": blob.get("expedition_id"), "status": "running"}, TRIP_FIELDS
    )
    if trip is None:
        return None
    settings = config[0]
    biome, here = trip.get("biome"), trip.get("checkpoint") or 0
    stretches = checkpoints_of(settings, biome)
    low_at = (settings.get("readiness") or {}).get("low_at", DEFAULT_LOW_AT)
    answer = {
        "biome": biome,
        "checkpoint": here,
        "home_seconds": about_seconds(blob, biome, range(1, here + 1), config, True),
        "next": None,
    }
    if here < len(stretches):
        answer["next"] = {
            "checkpoint": here + 1,
            "about_seconds": about_seconds(blob, biome, [here + 1], config),
            "earns": first_clear_pay(world, biome, len(stretches))[here],
            "check": stats_check(blob, stretches[here], low_at),
        }
    return answer


@bp.route("/expeditions/map")
@login_required
def expedition_map():
    """What the map needs beyond the blobs' cards: the biomes and their checkpoints."""
    world = own_world_or_404()
    return jsonify({"biomes": biome_list(world, game_config()[0])})


@bp.route("/expeditions/plan/<blob_id>")
@login_required
def plan(blob_id):
    """The stats check for one blob: before it is sent, or before it keeps going.

    For a blob at home, `destinations` lists the checkpoints of the biome named
    in `?biome=`. For a blob waiting at a checkpoint, `onward` has the next
    checkpoint and the way home. The colours and warnings are advice only.
    """
    world = own_world_or_404()
    blob = own_blob(world, blob_id)
    config = game_config(world)
    answer = {"name": blob.get("name"), **warnings(blob, config[0])}
    if blob.get("location") == "resting":
        answer["onward"] = onward(world, blob, config)
    elif blob.get("location") == "home":
        biome = request.args.get("biome")
        if biome not in BIOMES:
            abort(400)
        answer["destinations"] = destinations(world, blob, biome, config)
    else:
        # A blob on the road can be neither sent nor asked to choose.
        abort(400)
    return jsonify(answer)


@bp.route("/expeditions/send", methods=("POST",))
@login_required
def send():
    """Ask the engine to send a blob to a checkpoint of a biome."""
    world = own_world_or_404()
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        abort(400)
    blob = own_blob(world, body.get("blob_id"), 400)
    checkpoint = body.get("checkpoint")
    if body.get("biome") not in BIOMES:
        abort(400)
    if isinstance(checkpoint, bool) or not isinstance(checkpoint, int):
        abort(400)
    if not 1 <= checkpoint <= CHECKPOINTS:
        abort(400)
    payload = {"blob_id": blob["_id"], "biome": body["biome"], "checkpoint": checkpoint}
    action_id = request_action(g.user["_id"], world["_id"], "send_expedition", payload)
    return jsonify({"action_id": str(action_id)}), 202


@bp.route("/expeditions/choice", methods=("POST",))
@login_required
def choose():
    """Ask the engine to move a waiting blob on, or bring it home."""
    world = own_world_or_404()
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        abort(400)
    blob = own_blob(world, body.get("blob_id"), 400)
    if body.get("choice") not in CHOICES:
        abort(400)
    payload = {"blob_id": blob["_id"], "choice": body["choice"]}
    action_id = request_action(
        g.user["_id"], world["_id"], "expedition_choice", payload
    )
    return jsonify({"action_id": str(action_id)}), 202
