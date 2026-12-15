"""Tests for deleting an account and restarting a world."""

from datetime import datetime

from bson import ObjectId

from engine import account
from engine.actions import ActionContext
from engine.config import CONFIG_ID, DEFAULT_CONFIG, load_config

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


def test_restart_makes_a_fresh_world_with_founders(db):
    """The old world goes and a new one with four founders takes its place."""
    user = ObjectId()
    old = _seed_user(db, user)
    ctx = _context(db, user, "restart_world")
    new = account.restart_world(ctx)
    assert new == ctx.action["_id"]
    assert db.worlds.find_one({"_id": old}) is None
    assert [w["_id"] for w in db.worlds.find({"user_id": user})] == [new]
    assert (
        db.blobs.count_documents({"world_id": new})
        == DEFAULT_CONFIG["blobs"]["founders"]
    )
    assert db.blobs.count_documents({"world_id": old}) == 0
    # The restart action itself stays, so it can be marked done.
    assert list(db.actions.find({"user_id": user}, {"_id": 1})) == [{"_id": new}]


def test_restart_puts_back_the_config_in_the_code(db):
    """A config stored with old numbers is replaced, and the new world uses the new ones."""
    stale = {"_id": CONFIG_ID, "love": {"start_cap": 100, "start_pool": 100}}
    db.config.insert_one(stale)
    user = ObjectId()
    ctx = _context(db, user, "restart_world")
    assert ctx.config["love"]["start_cap"] == 100
    new = account.restart_world(ctx)
    stored = db.config.find_one({"_id": CONFIG_ID})
    assert stored["love"]["start_cap"] == DEFAULT_CONFIG["love"]["start_cap"]
    world = db.worlds.find_one({"_id": new})
    assert world["love_cap"] == DEFAULT_CONFIG["love"]["start_cap"]
    assert world["love_pool"] == DEFAULT_CONFIG["love"]["start_pool"]


def test_restart_tried_again_keeps_its_world(db):
    """A retry after a lost connection keeps the world it made, not a second one."""
    user = ObjectId()
    ctx = _context(db, user, "restart_world")
    first = account.restart_world(ctx)
    again = account.restart_world(ctx)
    assert first == again
    assert db.worlds.count_documents({"user_id": user}) == 1
    assert (
        db.blobs.count_documents({"world_id": first})
        == DEFAULT_CONFIG["blobs"]["founders"]
    )


def test_restart_works_after_the_world_has_ended(db):
    """A player whose world ended can restart too."""
    user = ObjectId()
    db.worlds.insert_one({"_id": ObjectId(), "user_id": user, "status": "ended"})
    new = account.restart_world(_context(db, user, "restart_world"))
    assert db.worlds.find_one({"_id": new})["status"] == "active"
    assert db.worlds.count_documents({"user_id": user}) == 1
