"""The player's own world. The web app reads game state and only ever asks for changes."""

from flask import Blueprint, g, redirect, render_template, url_for

from app.auth import login_required
from app.db import active_world, get_db, now, pending_create_world, request_world

bp = Blueprint("world", __name__)

# Only what the page needs. Hidden stats, seed and step never leave the server.
BLOB_FIELDS = {"name": 1, "genes": 1, "life_stage": 1, "stats_now": 1, "location": 1}


@bp.route("/")
@login_required
def home():
    """Show the player's active world, or where its creation is up to."""
    user_id = g.user["_id"]
    world = active_world(user_id)
    if world is None:
        waiting = pending_create_world(user_id) is not None
        return render_template("home.html", world=None, waiting=waiting)

    db = get_db()
    db.users.update_one({"_id": user_id}, {"$set": {"last_seen_at": now()}})
    blobs = list(
        db.blobs.find({"world_id": world["_id"], "alive": True}, BLOB_FIELDS).sort(
            "born_at", 1
        )
    )
    shown = {"created_at": world.get("created_at")}
    return render_template(
        "home.html",
        world=shown,
        blobs=blobs,
        stage_blobs=stage_blobs(blobs),
        waiting=False,
    )


def stage_blobs(blobs):
    """What blob.js needs to draw the blobs at home on the stage, and nothing more."""
    return [
        {
            "name": blob.get("name"),
            "genes": blob.get("genes") or {},
            "life_stage": blob.get("life_stage"),
        }
        for blob in blobs
        if blob.get("location") == "home"
    ]


@bp.route("/world/new", methods=("POST",))
@login_required
def new_world():
    """Ask the engine for a world, if the player has none and has not asked yet."""
    request_world(g.user["_id"])
    return redirect(url_for("world.home"))
