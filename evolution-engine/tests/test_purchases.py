"""Tests for spending deity points on the love pool, the Meadow and a Beloved blob."""

import copy
from datetime import datetime

import pytest
from bson import ObjectId

from engine import purchases
from engine.achievements import TOO_FEW_POINTS
from engine.actions import NO_BLOB_FOUND, ActionContext, Rejected
from engine.config import DEFAULT_CONFIG
from engine.features import FEATURES
from engine.registry import REGISTRY

NOW = datetime(2026, 12, 14, 12, 0, 0)
COSTS = DEFAULT_CONFIG["deity"]["costs"]
LOVE = DEFAULT_CONFIG["love"]
MEADOW = DEFAULT_CONFIG["meadow"]


def _world(db, **fields):
    """A stored active world, as a new one starts."""
    world = {
        "_id": ObjectId(),
        "status": "active",
        "deity_points": 0,
        "love_pool": 1,
        "love_cap": LOVE["start_cap"],
        "love_cap_raises": 0,
        "capacity": MEADOW["start_capacity"],
        "meadow_expansions": 0,
        "achievements": [],
        **fields,
    }
    db.worlds.insert_one(world)
    return world


def _blob(db, world, **fields):
    """A stored living blob of the world, Loved and at home."""
    blob = {
        "world_id": world["_id"],
        "alive": True,
        "love": 45,
        "love_level": "loved",
        "location": "home",
        **fields,
    }
    blob["_id"] = db.blobs.insert_one(blob).inserted_id
    return blob


def _ctx(db, world, action_type, **payload):
    """A handler's context for one action of the world."""
    action = {"_id": ObjectId(), "type": action_type, "payload": payload}
    return ActionContext(db, action, world, NOW, copy.deepcopy(DEFAULT_CONFIG))


def _stored(db, world):
    return db.worlds.find_one({"_id": world["_id"]})


def _again(db, world):
    """The world as the queue reads it for the next action."""
    return _stored(db, world)


# Prices


def test_a_flat_cost_is_the_same_every_time():
    """Making a blob Beloved costs the same however many were made."""
    assert purchases.cost_of(DEFAULT_CONFIG, "make_beloved") == COSTS["make_beloved"]
    assert purchases.cost_of(DEFAULT_CONFIG, "make_beloved", 4) == COSTS["make_beloved"]


def test_a_rising_cost_adds_its_step_each_time():
    """The second love pool raise costs one step more than the first."""
    cost = COSTS["raise_love_cap"]
    assert purchases.cost_of(DEFAULT_CONFIG, "raise_love_cap") == cost["first"]
    assert (
        purchases.cost_of(DEFAULT_CONFIG, "raise_love_cap", 2)
        == cost["first"] + 2 * cost["step"]
    )


def test_each_expansion_adds_more_room_than_the_last():
    """Room grows by room_step from one expansion to the next."""
    first = purchases.room_added(DEFAULT_CONFIG, 0)
    assert first == MEADOW["first_room"]
    assert purchases.room_added(DEFAULT_CONFIG, 1) == first + MEADOW["room_step"]
    assert purchases.room_added(DEFAULT_CONFIG, 3) == first + 3 * MEADOW["room_step"]


# A bigger love pool


def test_raising_the_love_cap_spends_points_and_leaves_the_pool(db):
    """The cap rises by cap_raise, the count goes up, and no love is added."""
    world = _world(db, deity_points=10)
    purchases.raise_love_cap(_ctx(db, world, "raise_love_cap"))
    stored = _stored(db, world)
    assert stored["love_cap"] == LOVE["start_cap"] + LOVE["cap_raise"]
    assert stored["love_cap_raises"] == 1
    assert stored["deity_points"] == 10 - COSTS["raise_love_cap"]["first"]
    assert stored["love_pool"] == 1


def test_the_second_raise_costs_more(db):
    """Two raises cost the first price and then one step more."""
    world = _world(db, deity_points=10)
    purchases.raise_love_cap(_ctx(db, world, "raise_love_cap"))
    purchases.raise_love_cap(_ctx(db, _again(db, world), "raise_love_cap"))
    stored = _stored(db, world)
    cost = COSTS["raise_love_cap"]
    assert stored["deity_points"] == 10 - cost["first"] - (cost["first"] + cost["step"])
    assert stored["love_cap"] == LOVE["start_cap"] + 2 * LOVE["cap_raise"]
    assert stored["love_cap_raises"] == 2


def test_a_raise_is_refused_one_point_short(db):
    """With one point too few nothing changes."""
    world = _world(db, deity_points=COSTS["raise_love_cap"]["first"] - 1)
    with pytest.raises(Rejected) as refused:
        purchases.raise_love_cap(_ctx(db, world, "raise_love_cap"))
    assert refused.value.reason == TOO_FEW_POINTS
    stored = _stored(db, world)
    assert stored["love_cap"] == LOVE["start_cap"]
    assert stored["love_cap_raises"] == 0
    assert stored["deity_points"] == COSTS["raise_love_cap"]["first"] - 1


def test_a_raise_with_exactly_enough_points_leaves_none(db):
    """The price is the least a world needs."""
    world = _world(db, deity_points=COSTS["raise_love_cap"]["first"])
    purchases.raise_love_cap(_ctx(db, world, "raise_love_cap"))
    assert _stored(db, world)["deity_points"] == 0


def test_points_spent_since_the_action_was_read_are_not_spent_twice(db):
    """The stored points decide, not the copy the handler was given."""
    world = _world(db, deity_points=10)
    db.worlds.update_one({"_id": world["_id"]}, {"$set": {"deity_points": 0}})
    with pytest.raises(Rejected) as refused:
        purchases.expand_meadow(_ctx(db, world, "expand_meadow"))
    assert refused.value.reason == TOO_FEW_POINTS
    stored = _stored(db, world)
    assert (stored["deity_points"], stored["capacity"]) == (
        0,
        MEADOW["start_capacity"],
    )


# Expanding the Meadow


def test_expanding_the_meadow_adds_room_and_costs_more_each_time(db):
    """Two expansions: more room the second time, and a higher price."""
    world = _world(db, deity_points=20)
    purchases.expand_meadow(_ctx(db, world, "expand_meadow"))
    once = _stored(db, world)
    assert once["capacity"] == MEADOW["start_capacity"] + MEADOW["first_room"]
    assert once["meadow_expansions"] == 1
    assert once["deity_points"] == 20 - COSTS["expand_meadow"]["first"]
    purchases.expand_meadow(_ctx(db, _again(db, world), "expand_meadow"))
    twice = _stored(db, world)
    second_room = MEADOW["first_room"] + MEADOW["room_step"]
    second_cost = COSTS["expand_meadow"]["first"] + COSTS["expand_meadow"]["step"]
    assert twice["capacity"] == once["capacity"] + second_room
    assert twice["meadow_expansions"] == 2
    assert twice["deity_points"] == once["deity_points"] - second_cost


def test_an_expansion_is_refused_without_points(db):
    """A world with no points keeps its Meadow as it is."""
    world = _world(db)
    with pytest.raises(Rejected) as refused:
        purchases.expand_meadow(_ctx(db, world, "expand_meadow"))
    assert refused.value.reason == TOO_FEW_POINTS
    stored = _stored(db, world)
    assert (stored["capacity"], stored["meadow_expansions"]) == (
        MEADOW["start_capacity"],
        0,
    )


# Making a blob Beloved


def test_a_loved_blob_at_home_is_made_beloved(db):
    """The points are spent, the blob is Beloved, and the world is told."""
    world = _world(db, deity_points=COSTS["make_beloved"] + 1)
    blob = _blob(db, world)
    purchases.make_beloved(_ctx(db, world, "make_beloved", blob_id=blob["_id"]))
    after = db.blobs.find_one({"_id": blob["_id"]})
    assert after["love_level"] == "beloved"
    assert after["love"] == 45
    news = [(e["type"], e["blob_ids"], e["detail"]) for e in db.events.find()]
    assert news == [
        ("love_level_changed", [blob["_id"]], "beloved"),
        ("achievement", [], "first_beloved"),
    ]
    stored = _stored(db, world)
    pay = DEFAULT_CONFIG["deity"]["achievements"]["first_beloved"]
    assert stored["deity_points"] == 1 + pay
    assert [entry["key"] for entry in stored["achievements"]] == ["first_beloved"]


def test_the_second_beloved_blob_earns_no_achievement(db):
    """The first Beloved blob is an achievement once per world."""
    world = _world(db, deity_points=2 * COSTS["make_beloved"])
    first, second = _blob(db, world), _blob(db, world)
    purchases.make_beloved(_ctx(db, world, "make_beloved", blob_id=first["_id"]))
    middle = _stored(db, world)["deity_points"]
    again = _ctx(db, _again(db, world), "make_beloved", blob_id=second["_id"])
    purchases.make_beloved(again)
    stored = _stored(db, world)
    assert len(stored["achievements"]) == 1
    assert stored["deity_points"] == middle - COSTS["make_beloved"]
    assert db.blobs.count_documents({"love_level": "beloved"}) == 2


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"love_level": "cared_for"}, purchases.NOT_LOVED),
        ({"love_level": "stranger"}, purchases.NOT_LOVED),
        ({"love_level": "beloved"}, purchases.ALREADY_BELOVED),
        ({"location": "travelling"}, purchases.NOT_AT_HOME),
        ({"location": "checkpoint"}, purchases.NOT_AT_HOME),
        ({"alive": False}, purchases.BLOB_DEAD),
    ],
)
def test_make_beloved_is_refused_without_changing_anything(db, changes, reason):
    """Not Loved, already Beloved, away or dead: no points go and no news comes."""
    world = _world(db, deity_points=20)
    blob = _blob(db, world, **changes)
    with pytest.raises(Rejected) as refused:
        purchases.make_beloved(_ctx(db, world, "make_beloved", blob_id=blob["_id"]))
    assert refused.value.reason == reason
    assert _stored(db, world)["deity_points"] == 20
    assert db.blobs.find_one({"_id": blob["_id"]})["love_level"] == blob["love_level"]
    assert db.events.count_documents({}) == 0


def test_make_beloved_without_enough_points_leaves_the_blob_loved(db):
    """One point short: the blob stays Loved and nothing is earned."""
    world = _world(db, deity_points=COSTS["make_beloved"] - 1)
    blob = _blob(db, world)
    with pytest.raises(Rejected) as refused:
        purchases.make_beloved(_ctx(db, world, "make_beloved", blob_id=blob["_id"]))
    assert refused.value.reason == TOO_FEW_POINTS
    assert db.blobs.find_one({"_id": blob["_id"]})["love_level"] == "loved"
    assert _stored(db, world)["achievements"] == []
    assert db.events.count_documents({}) == 0


def test_a_purchase_tuned_to_cost_nothing_still_goes_through(db):
    """A free Make Beloved in a world with no points is not refused."""
    world = _world(db)
    blob = _blob(db, world)
    ctx = _ctx(db, world, "make_beloved", blob_id=blob["_id"])
    ctx.config["deity"]["costs"]["make_beloved"] = 0
    ctx.config["deity"]["achievements"]["first_beloved"] = 0
    purchases.make_beloved(ctx)
    assert db.blobs.find_one({"_id": blob["_id"]})["love_level"] == "beloved"
    assert _stored(db, world)["deity_points"] == 0


def test_make_beloved_never_finds_a_blob_of_another_world(db):
    """A missing blob id, or a blob of another world, is not found."""
    world, other = _world(db, deity_points=20), _world(db)
    stranger = _blob(db, other)
    for payload in ({}, {"blob_id": stranger["_id"]}, {"blob_id": ObjectId()}):
        with pytest.raises(Rejected) as refused:
            purchases.make_beloved(_ctx(db, world, "make_beloved", **payload))
        assert refused.value.reason == NO_BLOB_FOUND
    assert db.blobs.find_one({"_id": stranger["_id"]})["love_level"] == "loved"
    assert _stored(db, world)["deity_points"] == 20


# Registering


def test_the_purchases_are_registered():
    """The loop finds each handler by its action type."""
    assert "engine.purchases" in FEATURES
    assert REGISTRY.handlers["raise_love_cap"] is purchases.raise_love_cap
    assert REGISTRY.handlers["expand_meadow"] is purchases.expand_meadow
    assert REGISTRY.handlers["make_beloved"] is purchases.make_beloved
