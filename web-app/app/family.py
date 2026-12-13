"""The family tree: every blob ever born in or brought into the player's world.

The game spec (section 3) asks for every blob, living or dead, with the dead ones
faded and the founders at the root. The page draws it in static/family-tree.js.
"""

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
