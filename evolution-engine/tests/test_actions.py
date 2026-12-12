"""Tests for the action queue: order, the common rejections and the results."""

from datetime import datetime, timedelta

import pytest
from bson import ObjectId
from pymongo.errors import AutoReconnect, OperationFailure

from engine import actions
from engine.actions import handle_pending
from engine.registry import Registry

# The same time as the fixtures in conftest.py use.
NOW = datetime(2026, 12, 12, 12, 0, 0)


def test_actions_are_handled_oldest_first(db, world, registry, add_action):
    """Actions are handled oldest first."""
    late = add_action(world_id=world["_id"], created_at=NOW - timedelta(minutes=1))
    early = add_action(world_id=world["_id"], created_at=NOW - timedelta(minutes=5))
    middle = add_action(world_id=world["_id"], created_at=NOW - timedelta(minutes=3))
    assert handle_pending(db, NOW, {}, registry) == 3
    assert registry.seen == [early, middle, late]


def test_an_accepted_action_is_done_with_the_time(db, world, registry, add_action):
    """An accepted action is done with the time."""
    action_id = add_action(world_id=world["_id"])
    handle_pending(db, NOW, {}, registry)
    action = db.actions.find_one({"_id": action_id})
    assert (action["status"], action["reason"], action["handled_at"]) == (
        "done",
        None,
        NOW,
    )


def test_a_rejected_action_keeps_the_handlers_reason(db, world, registry, add_action):
    """A rejected action keeps the handlers reason."""
    action_id = add_action("give_love", world_id=world["_id"])
    handle_pending(db, NOW, {}, registry)
    action = db.actions.find_one({"_id": action_id})
    assert action["status"] == "rejected"
    assert action["reason"] == "The pool is empty."
    assert action["handled_at"] == NOW


def test_an_action_is_handled_only_once(db, world, registry, add_action):
    """An action is handled only once."""
    add_action(world_id=world["_id"])
    handle_pending(db, NOW, {}, registry)
    assert handle_pending(db, NOW, {}, registry) == 0
    assert len(registry.seen) == 1


def test_an_unknown_action_type_is_rejected_not_crashed_on(
    db, world, registry, add_action
):
    """An unknown action type is rejected not crashed on."""
    action_id = add_action("make_beloved", world_id=world["_id"])
    handle_pending(db, NOW, {}, registry)
    action = db.actions.find_one({"_id": action_id})
    assert (action["status"], action["reason"]) == ("rejected", actions.NOT_AVAILABLE)


def test_a_handler_that_crashes_is_rejected_and_the_queue_goes_on(
    db, world, registry, add_action
):
    """A handler that crashes is rejected and the queue goes on."""

    @registry.action_handler("matchmake")
    def broken(_ctx):
        raise KeyError("bug")

    broken_id = add_action("matchmake", world_id=world["_id"])
    after = add_action(world_id=world["_id"])
    handle_pending(db, NOW, {}, registry)
    assert db.actions.find_one({"_id": broken_id})["reason"] == actions.SOMETHING_WRONG
    assert registry.seen == [after]


def test_a_world_that_does_not_exist_is_rejected(db, registry, add_action):
    """A world that does not exist is rejected."""
    action_id = add_action(world_id=ObjectId())
    handle_pending(db, NOW, {}, registry)
    assert db.actions.find_one({"_id": action_id})["reason"] == actions.NO_WORLD_FOUND
    assert not registry.seen


def test_another_users_world_is_rejected(db, world, registry, add_action):
    """Another users world is rejected."""
    action_id = add_action(world_id=world["_id"], user_id=ObjectId())
    handle_pending(db, NOW, {}, registry)
    assert db.actions.find_one({"_id": action_id})["reason"] == actions.NO_WORLD_FOUND
    assert not registry.seen


def test_an_ended_world_is_rejected(db, world, registry, add_action):
    """An ended world is rejected."""
    db.worlds.update_one({"_id": world["_id"]}, {"$set": {"status": "ended"}})
    action_id = add_action(world_id=world["_id"])
    handle_pending(db, NOW, {}, registry)
    assert db.actions.find_one({"_id": action_id})["reason"] == actions.WORLD_ENDED


@pytest.mark.parametrize("key", actions.BLOB_KEYS)
def test_a_blob_that_does_not_exist_is_rejected(db, world, registry, add_action, key):
    """A blob that does not exist is rejected."""
    action_id = add_action(world_id=world["_id"], payload={key: "no-such-blob"})
    handle_pending(db, NOW, {}, registry)
    assert db.actions.find_one({"_id": action_id})["reason"] == actions.NO_BLOB_FOUND


def test_a_blob_from_another_world_is_rejected(db, world, registry, add_action):
    """A blob from another world is rejected."""
    db.blobs.insert_one({"_id": "elsewhere", "world_id": ObjectId()})
    action_id = add_action(world_id=world["_id"], payload={"blob_id": "elsewhere"})
    handle_pending(db, NOW, {}, registry)
    assert db.actions.find_one({"_id": action_id})["reason"] == actions.NO_BLOB_FOUND


def test_a_blob_in_the_world_passes(db, world, registry, add_action):
    """A blob in the world passes."""
    add_action(world_id=world["_id"], payload={"blob_id": "blob-1"})
    handle_pending(db, NOW, {}, registry)
    assert len(registry.seen) == 1


def test_create_world_needs_no_world(db, registry, add_action):
    """Create world needs no world."""
    action_id = add_action("create_world")
    handle_pending(db, NOW, {}, registry)
    assert db.actions.find_one({"_id": action_id})["status"] == "done"


def test_the_handler_gets_the_world_the_time_and_the_config(db, world, add_action):
    """The handler gets the world the time and the config."""
    registry = Registry()
    contexts = []
    registry.action_handler("name_blob")(contexts.append)
    add_action(world_id=world["_id"], payload=None)
    handle_pending(db, NOW, {"time": {}}, registry)
    assert len(contexts) == 1
    ctx = contexts[0]
    assert (ctx.world["_id"], ctx.now, ctx.config, ctx.payload) == (
        world["_id"],
        NOW,
        {"time": {}},
        {},
    )


@pytest.mark.parametrize("payload", ["blob_id", ["blob_id"], 5])
def test_a_payload_that_is_not_a_dictionary_is_rejected(
    db, world, registry, add_action, payload
):
    """A malformed payload is rejected and does not block the queue."""
    bad = add_action(world_id=world["_id"], payload=payload)
    good = add_action(world_id=world["_id"])
    handle_pending(db, NOW, {}, registry)
    assert db.actions.find_one({"_id": bad})["reason"] == actions.NOT_UNDERSTOOD
    assert registry.seen == [good]


def test_an_action_missing_its_type_is_rejected(db, world, registry, add_action):
    """An action without a type is rejected, not crashed on."""
    action_id = add_action(world_id=world["_id"])
    db.actions.update_one({"_id": action_id}, {"$unset": {"type": ""}})
    handle_pending(db, NOW, {}, registry)
    assert db.actions.find_one({"_id": action_id})["reason"] == actions.NOT_UNDERSTOOD


def test_delete_account_skips_the_world_check(db, add_action):
    """delete_account names no world, so it reaches its handler."""
    seen = []
    recorder = Registry()
    recorder.action_handler("delete_account")(seen.append)
    add_action("delete_account", world_id=ObjectId())
    handle_pending(db, NOW, {}, recorder)
    assert len(seen) == 1


def test_a_database_error_leaves_the_action_pending(db, world, add_action):
    """A lost connection is raised, so the action is tried again next tick."""
    recorder = Registry()

    @recorder.action_handler("name_blob")
    def lose_the_database(_ctx):
        raise AutoReconnect("connection lost")

    action_id = add_action(world_id=world["_id"])
    with pytest.raises(AutoReconnect):
        handle_pending(db, NOW, {}, recorder)
    assert db.actions.find_one({"_id": action_id})["status"] == "pending"


def test_a_database_refusal_rejects_only_that_action(db, world, add_action):
    """An error the database will always give rejects the action, not the queue."""
    recorder = Registry()
    seen = []

    @recorder.action_handler("name_blob")
    def refused(_ctx):
        raise OperationFailure("not authorized")

    @recorder.action_handler("give_love")
    def fine(ctx):
        seen.append(ctx.action["_id"])

    refused_id = add_action(world_id=world["_id"])
    later_id = add_action("give_love", world_id=world["_id"])
    handle_pending(db, NOW, {}, recorder)
    refused_action = db.actions.find_one({"_id": refused_id})
    assert (refused_action["status"], refused_action["reason"]) == (
        "rejected",
        actions.SOMETHING_WRONG,
    )
    assert seen == [later_id]
