"""The queue of player requests (data contract, `actions`).

Each wake-up the engine takes every pending action, oldest first. It applies
the checks that hold for every action, then passes the action to the handler
registered for its type. The handler either changes the game and returns, or
raises Rejected with a reason the player can read. Either way the action is
marked `done` or `rejected` with `handled_at`.

One engine runs at a time. An action is marked only after its handler has
run, so if the connection to the database is lost in between, the action is
tried again on the next wake-up. Handlers therefore check everything first
and write last. Any other database error rejects only that action, so one
action the database always refuses never holds up the queue.
"""

import logging
from typing import NamedTuple

from pymongo.errors import ConnectionFailure

from engine.clock import world_config

LOG = logging.getLogger(__name__)

# Action types that name no world.
NO_WORLD = ("create_world", "delete_account", "restart_world")

# Payload keys that name a blob in the action's world.
BLOB_KEYS = ("blob_id", "blob_a", "blob_b")

NOT_AVAILABLE = "That can't be done yet."
NO_WORLD_FOUND = "That world could not be found."
WORLD_ENDED = "That world has ended."
NO_BLOB_FOUND = "That blob could not be found."
SOMETHING_WRONG = "Something went wrong. Please try again."
NOT_UNDERSTOOD = "That request was not understood."


class Rejected(Exception):
    """Raised by a handler to turn an action down. Changes nothing."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


class ActionContext(NamedTuple):
    """Everything a handler needs, so no handler reads the clock or config.

    For an action on a world, `config["time"]["speed"]` is that world's speed.
    """

    db: object
    action: dict
    world: dict | None
    now: object
    config: dict

    @property
    def payload(self):
        """The action's payload, always a dictionary."""
        return _payload(self.action)


def _payload(action):
    """An action's payload, or an empty one when it is missing."""
    payload = action.get("payload")
    return {} if payload is None else payload


def common_rejection(db, action):
    """Check the rules that hold for every action.

    Returns the reason to reject the action and its world. The reason is None
    when the action passes.
    """
    payload = _payload(action)
    if not isinstance(payload, dict) or "type" not in action or "user_id" not in action:
        return NOT_UNDERSTOOD, None
    if action["type"] in NO_WORLD:
        return None, None
    world = db.worlds.find_one({"_id": action.get("world_id")})
    if world is None or world.get("user_id") != action["user_id"]:
        return NO_WORLD_FOUND, world
    if world.get("status") != "active":
        return WORLD_ENDED, world
    for key in BLOB_KEYS:
        if key in payload:
            blob = db.blobs.find_one({"_id": payload[key]}, {"world_id": 1})
            if blob is None or blob.get("world_id") != world["_id"]:
                return NO_BLOB_FOUND, world
    return None, world


def _finish(db, action, now, reason):
    """Mark one action done, or rejected with its reason."""
    db.actions.update_one(
        {"_id": action["_id"], "status": "pending"},
        {
            "$set": {
                "status": "done" if reason is None else "rejected",
                "reason": reason,
                "handled_at": now,
            }
        },
    )


def _decide(db, action, now, config, registry):
    """Run the checks and the handler. Returns the reason to reject, or None."""
    reason, world = common_rejection(db, action)
    if reason is not None:
        return reason
    handler = registry.handlers.get(action["type"])
    if handler is None:
        return NOT_AVAILABLE
    if world is not None:
        # A handler that sets a timer must use the world's own speed.
        config = world_config(config, world)
    handler(ActionContext(db, action, world, now, config))
    return None


def handle_action(db, action, now, config, registry):
    """Handle one action and record the result. Returns its new status.

    A lost connection is raised, so the action stays pending and is tried
    again on the next wake-up. Any other error, a database one included,
    rejects only this action, so one broken action never blocks the queue.
    """
    try:
        reason = _decide(db, action, now, config, registry)
    except Rejected as rejection:
        reason = rejection.reason
    except ConnectionFailure:
        raise
    except Exception:  # pylint: disable=broad-exception-caught
        LOG.exception("Action %s failed", action.get("_id"))
        reason = SOMETHING_WRONG
    _finish(db, action, now, reason)
    return "done" if reason is None else "rejected"


def handle_pending(db, now, config, registry):
    """Handle every pending action, oldest first. Returns how many."""
    pending = db.actions.find({"status": "pending"}).sort(
        [("created_at", 1), ("_id", 1)]
    )
    count = 0
    for action in pending:
        handle_action(db, action, now, config, registry)
        count += 1
    return count
