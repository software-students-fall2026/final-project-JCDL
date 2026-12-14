"""Tests for deity points: earning achievements, and opening a biome with them."""

import copy
from datetime import datetime, timedelta

import pytest
from bson import ObjectId

from engine import achievements
from engine.actions import NOT_UNDERSTOOD, ActionContext, Rejected
from engine.config import DEFAULT_CONFIG
from engine.registry import REGISTRY

NOW = datetime(2026, 12, 14, 12, 0, 0)
WOODS = "whispering_woods"
DESERT = "sunscorch_desert"


def _world(db, **fields):
    """A stored active world with only the Woods open."""
    world = {
        "_id": ObjectId(),
        "status": "active",
        "deity_points": 0,
        "open_biomes": [WOODS],
        "achievements": [],
        **fields,
    }
    db.worlds.insert_one(world)
    return world


def _ctx(db, world, now=NOW, **payload):
    """A handler's context, which award also takes."""
    action = {"_id": ObjectId(), "type": "open_biome", "payload": payload}
    return ActionContext(db, action, world, now, copy.deepcopy(DEFAULT_CONFIG))


def _news(db):
    return [(e["type"], e["detail"]) for e in db.events.find()]


# Earning


def test_an_achievement_pays_its_points_once_per_item(db):
    """The first clear of a checkpoint pays; clearing it again pays nothing."""
    world = _world(db)
    ctx = _ctx(db, world)
    paid = DEFAULT_CONFIG["deity"]["achievements"]["checkpoint_cleared"][0]
    assert achievements.award(ctx, "checkpoint_cleared", f"{WOODS}:1") == paid
    later = _ctx(db, world, NOW + timedelta(hours=1))
    assert achievements.award(later, "checkpoint_cleared", f"{WOODS}:1") == 0
    stored = db.worlds.find_one({"_id": world["_id"]})
    assert stored["deity_points"] == paid
    assert stored["achievements"] == [
        {
            "key": "checkpoint_cleared",
            "item": f"{WOODS}:1",
            "points": paid,
            "earned_at": NOW,
        }
    ]
    assert _news(db) == [("achievement", "checkpoint_cleared")]


def test_a_different_item_is_a_new_achievement(db):
    """Checkpoint 2 pays even after checkpoint 1, and so does a rank."""
    world = _world(db)
    ctx = _ctx(db, world)
    achievements.award(ctx, "checkpoint_cleared", f"{WOODS}:1")
    achievements.award(ctx, "checkpoint_cleared", f"{WOODS}:2")
    achievements.award(ctx, "rank_reached", "experienced")
    stored = db.worlds.find_one({"_id": world["_id"]})
    assert [entry["item"] for entry in stored["achievements"]] == [
        f"{WOODS}:1",
        f"{WOODS}:2",
        "experienced",
    ]
    assert stored["deity_points"] == 1 + 2 + 1


def test_a_list_pays_by_checkpoint_and_a_mapping_by_rank(db):
    """Deeper checkpoints and higher ranks pay more, as the config lists them."""
    world = _world(db)
    ctx = _ctx(db, world)
    assert achievements.award(ctx, "checkpoint_cleared", f"{DESERT}:3") == 3
    assert achievements.award(ctx, "rank_reached", "master") == 3
    assert achievements.award(ctx, "rank_reached", "professional") == 1


def test_payment_reads_numbers_lists_and_mappings():
    """A number pays every item, a list stops at its last entry, a mapping pays 0 if unlisted."""
    config = {
        "deity": {
            "achievements": {
                "flat": 2,
                "by_depth": [1, 4],
                "by_rank": {"veteran": 5},
            }
        }
    }
    assert achievements.payment(config, "flat", "anything") == 2
    assert achievements.payment(config, "by_depth", "woods:1") == 1
    assert achievements.payment(config, "by_depth", "woods:2") == 4
    assert achievements.payment(config, "by_depth", "woods:7") == 4
    assert achievements.payment(config, "by_rank", "veteran") == 5
    assert achievements.payment(config, "by_rank", "rookie") == 0


def test_an_achievement_with_no_item_is_earned_once(db):
    """A once-per-world achievement keeps item null."""
    world = _world(db)
    ctx = _ctx(db, world)
    assert achievements.award(ctx, "first_old_age_death") == 1
    assert achievements.award(ctx, "first_old_age_death") == 0
    stored = db.worlds.find_one({"_id": world["_id"]})
    assert stored["achievements"][0]["item"] is None


def test_points_can_be_overridden_and_are_kept_on_the_entry(db):
    """Every fifth generation pays more; the entry keeps what it paid."""
    world = _world(db)
    achievements.award(_ctx(db, world), "new_generation", 5, points=5)
    stored = db.worlds.find_one({"_id": world["_id"]})
    assert stored["deity_points"] == 5
    assert stored["achievements"][0]["points"] == 5


def test_award_keeps_the_context_world_up_to_date(db):
    """A later step in the same wake-up sees the new points."""
    world = _world(db, deity_points=4)
    achievements.award(_ctx(db, world), "biome_cleared", WOODS)
    assert world["deity_points"] == 6
    assert world["achievements"][0]["key"] == "biome_cleared"


def test_an_achievement_in_another_world_does_not_count(db):
    """Each world earns its own achievements."""
    first, second = _world(db), _world(db)
    achievements.award(_ctx(db, first), "rank_reached", "experienced")
    assert achievements.award(_ctx(db, second), "rank_reached", "experienced") == 1


# Opening a biome


def test_opening_the_desert_spends_points(db):
    """With enough points the Desert opens and its cost is taken."""
    world = _world(db, deity_points=7)
    achievements.open_biome(_ctx(db, world, biome=DESERT))
    stored = db.worlds.find_one({"_id": world["_id"]})
    assert stored["open_biomes"] == [WOODS, DESERT]
    assert stored["deity_points"] == 7 - DEFAULT_CONFIG["deity"]["costs"]["open_biome"]


@pytest.mark.parametrize(
    ("points", "biome", "reason"),
    [
        (4, DESERT, achievements.TOO_FEW_POINTS),
        (10, WOODS, achievements.ALREADY_OPEN),
        (10, "the_moon", NOT_UNDERSTOOD),
        (10, None, NOT_UNDERSTOOD),
    ],
)
def test_opening_a_biome_is_refused_without_changing_anything(
    db, points, biome, reason
):
    """Too few points, already open, or no such biome: nothing changes."""
    world = _world(db, deity_points=points)
    with pytest.raises(Rejected) as refused:
        achievements.open_biome(_ctx(db, world, biome=biome))
    assert refused.value.reason == reason
    stored = db.worlds.find_one({"_id": world["_id"]})
    assert (stored["deity_points"], stored["open_biomes"]) == (points, [WOODS])


def test_open_biome_is_registered():
    """The loop finds the handler by its action type."""
    assert REGISTRY.handlers["open_biome"] is achievements.open_biome
