"""The family tree: every blob ever born in or brought into the player's world.

The game spec (section 3) asks for every blob, living or dead, with the dead ones
faded and the founders at the root. The page draws it in static/family-tree.js.
"""

from bson import ObjectId
from bson.errors import InvalidId
from flask import Blueprint, abort, g, jsonify

from app.auth import login_required
from app.db import active_world, get_db

bp = Blueprint("family", __name__)

# Only what the tree draws. Stats, love, friends and hidden fields stay on the server.
TREE_FIELDS = {
    "name": 1,
    "genes": 1,
    "life_stage": 1,
    "generation": 1,
    "parents": 1,
    "origin": 1,
    "alive": 1,
    "location": 1,
}

# Stats the player never sees. They are kept out of the graphs as well.
HIDDEN_STATS = {"luck", "talent", "fertility"}

# The most trips one graph shows: the newest ones.
HISTORY_SHOWN = 40


@bp.route("/family")
@login_required
def family():
    """Every blob in the player's active world, oldest first, as JSON."""
    world = active_world(g.user["_id"])
    if world is None:
        abort(404)
    blobs = (
        get_db().blobs.find({"world_id": world["_id"]}, TREE_FIELDS).sort("born_at", 1)
    )
    return jsonify({"blobs": [tree_blob(blob) for blob in blobs]})


@bp.route("/blobs/<blob_id>/stats-history")
@login_required
def stats_history(blob_id):
    """A blob's stats each time it came home from a trip, oldest first.

    For the graphs in its bio (game spec, section 3). Only a blob of the
    player's own active world is found.
    """
    world = active_world(g.user["_id"])
    try:
        blob_id = ObjectId(blob_id)
    except (InvalidId, TypeError):
        abort(404)
    blob = world and get_db().blobs.find_one(
        {"_id": blob_id, "world_id": world["_id"]}, {"stats_history": 1}
    )
    if not blob:
        abort(404)
    return jsonify({"history": history_of(blob)})


def history_of(blob):
    """The newest snapshots of a blob's stats, as plain numbers.

    `first` is the number of the first trip shown, counted from the blob's
    first trip home, so a graph of a long life still counts trips rightly.
    Hidden stats and anything that is not a number are left out.
    """
    stored = [
        entry
        for entry in blob.get("stats_history") or []
        if isinstance(entry, dict) and isinstance(entry.get("stats"), dict)
    ]
    shown = stored[-HISTORY_SHOWN:]
    first = len(stored) - len(shown) + 1
    return [
        {
            "trip": first + place,
            "stats": {
                key: value
                for key, value in entry["stats"].items()
                if key not in HIDDEN_STATS
                and isinstance(value, (int, float))
                and not isinstance(value, bool)
            },
        }
        for place, entry in enumerate(shown)
    ]


def tree_blob(blob):
    """One blob as the tree needs it, with ids as strings.

    A missing generation counts as 0, the founders' row, and a missing
    `alive` counts as alive, so a half-written blob still has a place.
    """
    return {
        "id": str(blob["_id"]),
        "name": blob.get("name"),
        "genes": blob.get("genes") or {},
        "life_stage": blob.get("life_stage"),
        "generation": blob.get("generation") or 0,
        "parents": [str(parent) for parent in blob.get("parents") or []],
        "origin": blob.get("origin"),
        "alive": blob.get("alive", True) is not False,
        "location": blob.get("location"),
    }
