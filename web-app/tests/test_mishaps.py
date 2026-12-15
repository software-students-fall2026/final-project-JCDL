"""The reasons the news gives for a death in a mishap."""

from datetime import datetime, timezone

from bson import ObjectId

from app.mishaps import REASONS, reason_for

LEOS_TEN = (
    "forgot how to breathe and died", "tried to hug a cactus and lost",
    "challenged a thundercloud to a staring contest", "sneezed so hard it popped",
    "tried to swallow the moon's reflection in a puddle",
    "rolled down a hill and never stopped",
    "was mistaken for a pudding by a passing bear",
    "argued with a bee about who was rounder", "fell asleep inside a teapot",
    "tried to fly by flapping its eyelids",
)  # fmt: skip


def test_there_are_about_a_hundred_different_reasons():
    """About 100, each one different, so a player rarely sees one twice."""
    assert 95 <= len(REASONS) <= 110
    assert len(set(REASONS)) == len(REASONS)


def test_each_reason_finishes_a_sentence_about_a_blob():
    """Lower case, no full stop, no spaces at the ends, so "Pip <reason>." reads well."""
    for reason in REASONS:
        assert reason and reason == reason.strip()
        assert reason[0].islower()
        assert not reason.endswith((".", "!", "?"))


def test_leos_ten_are_in_the_list():
    """The ten reasons Leo picked are kept."""
    assert set(LEOS_TEN) <= set(REASONS)


def test_the_same_event_always_gives_the_same_reason():
    """The pick depends only on the event's id."""
    event_id = ObjectId()
    first = reason_for({"_id": event_id})
    assert first in REASONS
    assert all(reason_for({"_id": event_id}) == first for _ in range(5))
    assert reason_for({"_id": ObjectId(str(event_id))}) == first


def test_a_known_id_gives_a_fixed_reason():
    """The pick never changes between runs or restarts, as Python's own `hash` would.

    These are pinned values: CRC-32 of the id, modulo the length of the list. If
    the list is reordered or grows, they change, and old deaths read differently.
    """
    assert reason_for({"_id": ObjectId("0" * 24)}) == (
        "dared a frog to a jumping contest and jumped off a cliff"
    )
    assert (
        reason_for({"_id": ObjectId("f" * 24)}) == "laughed so hard it forgot to stop"
    )
    assert reason_for({"_id": ObjectId("64b7f0c2a1b2c3d4e5f60718")}) == (
        "wondered what was inside a volcano and went to look"
    )


def test_no_reason_names_a_place():
    """A mishap can happen at home or away, so no reason says where the blob was."""
    for reason in REASONS:
        assert "Meadow" not in reason and "home" not in reason


def test_many_deaths_use_many_reasons():
    """Different deaths spread over the list."""
    picks = {reason_for({"_id": ObjectId()}) for _ in range(300)}
    assert len(picks) > 50


def test_an_event_without_an_id_still_gets_a_steady_reason():
    """Its time and its blobs choose the reason instead."""
    blob = ObjectId()
    event = {"at": datetime(2026, 1, 1, tzinfo=timezone.utc), "blob_ids": [blob]}
    assert reason_for(event) in REASONS
    assert reason_for(dict(event)) == reason_for(event)
