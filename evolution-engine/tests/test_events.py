"""Tests for adding to a world's news."""

from datetime import datetime
from types import SimpleNamespace

from engine.events import add_event

NOW = datetime(2026, 12, 12, 12, 0, 0)


def _context(db):
    """The parts of a step's or a handler's context that an event needs."""
    return SimpleNamespace(db=db, world={"_id": "world-1"}, now=NOW)


def test_an_event_has_exactly_the_contract_fields(db):
    """An event stores what the contract lists, with the blobs in the order given."""
    add_event(_context(db), "grew_up", ("blob-2", "blob-1"), "adult")
    event = db.events.find_one()
    del event["_id"]
    assert event == {
        "world_id": "world-1",
        "at": NOW,
        "type": "grew_up",
        "blob_ids": ["blob-2", "blob-1"],
        "detail": "adult",
    }


def test_an_event_about_no_blob_has_an_empty_list_and_no_detail(db):
    """An event such as world_ended names no blob and has a null detail."""
    add_event(_context(db), "world_ended")
    event = db.events.find_one()
    assert (event["blob_ids"], event["detail"]) == ([], None)
