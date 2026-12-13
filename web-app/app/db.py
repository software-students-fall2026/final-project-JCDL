"""Access to the database and the writes the data contract gives the web app."""

from datetime import datetime, timezone

from flask import current_app


def get_db():
    """The database this app was created with."""
    return current_app.extensions["db"]


def now():
    """The current time in UTC, as the data contract stores times."""
    return datetime.now(timezone.utc)


def pending_create_world(user_id):
    """The user's create_world action that the engine has not handled yet, if any."""
    return get_db().actions.find_one(
        {"user_id": user_id, "type": "create_world", "status": "pending"}
    )


def active_world(user_id):
    """The user's current world, or None. Only ever the user's own."""
    return get_db().worlds.find_one({"user_id": user_id, "status": "active"})


def request_world(user_id):
    """Ask the engine for a new world, unless one exists or is already asked for.

    The web app never writes worlds. It adds a create_world action and the engine
    creates the world on its next wake-up. Returns True if an action was added.
    """
    if active_world(user_id) or pending_create_world(user_id):
        return False
    get_db().actions.insert_one(
        {
            "user_id": user_id,
            "world_id": None,
            "type": "create_world",
            "payload": {},
            "created_at": now(),
            "status": "pending",
            "reason": None,
            "handled_at": None,
        }
    )
    return True


def request_love(user_id, world_id, blob_id, amount):
    """Ask the engine to move `amount` love from the pool to one blob.

    The engine checks the pool and that the blob is at home, then marks the
    action done or rejected. Returns the new action's id.
    """
    return (
        get_db()
        .actions.insert_one(
            {
                "user_id": user_id,
                "world_id": world_id,
                "type": "give_love",
                "payload": {"blob_id": blob_id, "amount": amount},
                "created_at": now(),
                "status": "pending",
                "reason": None,
                "handled_at": None,
            }
        )
        .inserted_id
    )
