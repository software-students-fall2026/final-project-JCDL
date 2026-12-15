"""Tests for deleting an account."""

from datetime import datetime

from bson import ObjectId

from engine import account
from engine.actions import ActionContext
from engine.config import load_config

NOW = datetime(2026, 12, 15, 2, 0, 0)


def _seed_user(db, user_id):
    """One world of the user's with a blob, an expedition, an event and an action."""
    world_id = ObjectId()
    db.worlds.insert_one({"_id": world_id, "user_id": user_id, "status": "active"})
    db.blobs.insert_one({"world_id": world_id})
    db.expeditions.insert_one({"world_id": world_id})
    db.events.insert_one({"world_id": world_id})
    db.actions.insert_one({"user_id": user_id, "type": "give_love"})
    return world_id


def _context(db, user_id, kind):
    action = {"_id": ObjectId(), "user_id": user_id, "type": kind}
    db.actions.insert_one(action)
    return ActionContext(db, action, None, NOW, load_config(db))


def test_delete_account_removes_everything_of_the_user(db):
    """Every world, blob, expedition, event and action of the user goes."""
    user = ObjectId()
    _seed_user(db, user)
    _seed_user(db, user)
    account.delete_account(_context(db, user, "delete_account"))
    for name in ("worlds", "blobs", "expeditions", "events", "actions"):
        assert db[name].count_documents({}) == 0, name


def test_delete_account_leaves_other_players_alone(db):
    """Another player's world and its contents stay."""
    user, other = ObjectId(), ObjectId()
    _seed_user(db, user)
    kept = _seed_user(db, other)
    account.delete_account(_context(db, user, "delete_account"))
    assert db.worlds.find_one({"_id": kept})
    assert db.blobs.count_documents({"world_id": kept}) == 1
    assert db.actions.count_documents({"user_id": other}) == 1
