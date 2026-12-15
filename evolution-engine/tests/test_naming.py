"""Tests for naming a blob."""

from datetime import datetime

import pytest
from bson import ObjectId

from engine import naming
from engine.actions import ActionContext, Rejected

NOW = datetime(2026, 12, 15, 3, 0, 0)


def _context(db, name, life_stage="child", alive=True, blob_id=None):
    """A world with one blob, and a name_blob action for it."""
    world = {"_id": ObjectId(), "user_id": ObjectId(), "status": "active"}
    blob = {
        "_id": ObjectId(),
        "world_id": world["_id"],
        "name": "Blobby",
        "named_by_player": False,
        "life_stage": life_stage,
        "alive": alive,
    }
    db.blobs.insert_one(blob)
    payload = {"blob_id": blob_id or blob["_id"], "name": name}
    action = {"_id": ObjectId(), "type": "name_blob", "payload": payload}
    return ActionContext(db, action, world, NOW, {}), blob["_id"]


def test_a_child_takes_the_players_name(db):
    """The name is stored and marked as the player's."""
    ctx, blob_id = _context(db, "Pip")
    naming.name_blob(ctx)
    blob = db.blobs.find_one({"_id": blob_id})
    assert blob["name"] == "Pip"
    assert blob["named_by_player"] is True


def test_a_name_is_tidied_before_it_is_stored(db):
    """Spaces around the name go, and runs of spaces inside it become one."""
    ctx, blob_id = _context(db, "  Sir \n  Pip  ")
    naming.name_blob(ctx)
    assert db.blobs.find_one({"_id": blob_id})["name"] == "Sir Pip"


@pytest.mark.parametrize("life_stage", ["adult", "elder"])
def test_a_grown_blob_keeps_its_name(db, life_stage):
    """Only a child can be named."""
    ctx, blob_id = _context(db, "Pip", life_stage=life_stage)
    with pytest.raises(Rejected) as turned_down:
        naming.name_blob(ctx)
    assert turned_down.value.reason == naming.NOT_A_CHILD
    blob = db.blobs.find_one({"_id": blob_id})
    assert blob["name"] == "Blobby"
    assert blob["named_by_player"] is False


def test_a_dead_child_is_not_named(db):
    """A blob that has died keeps the name it had."""
    ctx, blob_id = _context(db, "Pip", alive=False)
    with pytest.raises(Rejected):
        naming.name_blob(ctx)
    assert db.blobs.find_one({"_id": blob_id})["name"] == "Blobby"


def test_a_blob_from_another_world_is_not_named(db):
    """The blob must be in the action's world."""
    other = ObjectId()
    db.blobs.insert_one(
        {"_id": other, "world_id": ObjectId(), "life_stage": "child", "alive": True}
    )
    ctx, _ = _context(db, "Pip", blob_id=other)
    with pytest.raises(Rejected):
        naming.name_blob(ctx)
    assert "name" not in db.blobs.find_one({"_id": other})


@pytest.mark.parametrize("name", ["", "   ", None, 7])
def test_an_empty_name_is_turned_down(db, name):
    """A name needs something in it, and it must be text."""
    ctx, blob_id = _context(db, name)
    with pytest.raises(Rejected) as turned_down:
        naming.name_blob(ctx)
    assert turned_down.value.reason == naming.NO_NAME
    assert db.blobs.find_one({"_id": blob_id})["name"] == "Blobby"


def test_a_name_has_a_longest_length(db):
    """Fourteen characters fit; fifteen do not."""
    ctx, blob_id = _context(db, "a" * naming.LONGEST_NAME)
    naming.name_blob(ctx)
    assert db.blobs.find_one({"_id": blob_id})["name"] == "a" * 14
    ctx, blob_id = _context(db, "a" * (naming.LONGEST_NAME + 1))
    with pytest.raises(Rejected) as turned_down:
        naming.name_blob(ctx)
    assert turned_down.value.reason == naming.TOO_LONG
    assert db.blobs.find_one({"_id": blob_id})["name"] == "Blobby"
