"""Tests for the love pool, fading love, love levels and giving love."""

import copy
import random
from datetime import datetime, timedelta

import pytest
from bson import ObjectId
from test_ageing import _events

from engine import loop, love
from engine.actions import NO_BLOB_FOUND, ActionContext, Rejected, handle_action
from engine.clock import StepContext, advance_world
from engine.config import DEFAULT_CONFIG
from engine.create_world import create_world
from engine.features import FEATURES, load_features
from engine.registry import REGISTRY, Registry

NOW = datetime(2026, 12, 12, 12, 0, 0)
HOUR = 3600
WORLD = "world-1"
PLAYER = "player-1"


def _config(speed=1):
    """The default config with easy love numbers.

    The pool gains 10 and a blob loses 2 each game hour. A blob holds at most
    100. Liked starts at 20, Cared for at 50 and Loved at 80.
    """
    config = copy.deepcopy(DEFAULT_CONFIG)
    config["time"]["speed"] = speed
    config["love"].update(
        {
            "refill_per_hour": 10,
            "fade_per_hour": 2,
            "most_per_blob": 100,
            "level_starts": {"liked": 20, "cared_for": 50, "loved": 80},
        }
    )
    return config


def _add_world(db, world_id=WORLD, pool=50, cap=100, user_id=PLAYER):
    """Store an active world with a love pool and return its id."""
    world = {
        "_id": world_id,
        "user_id": user_id,
        "status": "active",
        "love_pool": pool,
        "love_cap": cap,
    }
    return db.worlds.insert_one(world).inserted_id


def _add_blob(db, stored_love=0, level="stranger", **changes):
    """Store a living blob at home with this love and return its id."""
    blob = {
        "world_id": WORLD,
        "love": stored_love,
        "love_level": level,
        "location": "home",
        "alive": True,
    }
    blob.update(changes)
    return db.blobs.insert_one(blob).inserted_id


def _pool(db, world_id=WORLD):
    """The love a world's pool holds."""
    return db.worlds.find_one({"_id": world_id})["love_pool"]


def _love(db, blob_id):
    """A blob's stored love and love level."""
    blob = db.blobs.find_one({"_id": blob_id})
    return blob["love"], blob["love_level"]


def _tend(db, game_seconds=HOUR, world_id=WORLD):
    """Run the love step once for one world."""
    world = db.worlds.find_one({"_id": world_id})
    step = StepContext(db, world, NOW, _config(), 1, game_seconds, random.Random(1))
    love.tend_love(step)


def _action(db, blob_id, amount, world_id=WORLD, user_id=PLAYER):
    """Store a pending give_love action, as the web app would, and return it."""
    action = {
        "user_id": user_id,
        "world_id": world_id,
        "type": "give_love",
        "payload": {"blob_id": blob_id, "amount": amount},
        "created_at": NOW - timedelta(minutes=1),
        "status": "pending",
        "reason": None,
        "handled_at": None,
    }
    action["_id"] = db.actions.insert_one(action).inserted_id
    return action


def _give(db, blob_id, amount, **fields):
    """Send a give_love action through the queue. Returns (status, reason)."""
    registry = Registry()
    registry.action_handler("give_love")(love.give_love)
    action = _action(db, blob_id, amount, **fields)
    handle_action(db, action, NOW, _config(), registry)
    stored = db.actions.find_one({"_id": action["_id"]})
    return stored["status"], stored["reason"]


def _give_directly(db, blob_id, amount, world_id=WORLD):
    """Call the handler itself, past the checks the queue makes first."""
    action = _action(db, blob_id, amount, world_id=world_id)
    world = db.worlds.find_one({"_id": world_id})
    love.give_love(ActionContext(db, action, world, NOW, _config()))


def _crash(*_args):
    """Stand in for a write at the moment the engine stops."""
    raise RuntimeError("the engine stopped")


# The pure rules.


@pytest.mark.parametrize(
    "pool, game_seconds, after",
    [
        (50, HOUR, 60),
        (50, HOUR / 2, 55),
        (50, 0, 50),
        (50, -HOUR, 50),
        (95, HOUR, 100),
        (100, HOUR, 100),
    ],
)
def test_the_pool_refills_at_the_hourly_rate_up_to_the_cap(pool, game_seconds, after):
    """Ten an hour, a share of it for a shorter step, and never past the cap."""
    assert love.refilled(pool, 100, game_seconds, _config()) == pytest.approx(after)


def test_a_pool_above_its_cap_is_left_as_it_is():
    """Refilling never takes love away."""
    assert love.refilled(120, 100, HOUR, _config()) == 120


def test_a_refill_rate_below_zero_refills_nothing():
    """A bad rate in the config cannot drain the pool."""
    config = _config()
    config["love"]["refill_per_hour"] = -10
    assert love.refilled(50, 100, HOUR, config) == 50


@pytest.mark.parametrize(
    "before, game_seconds, after",
    [(50, HOUR, 48), (50, HOUR / 2, 49), (50, 0, 50), (1, HOUR, 0), (0, HOUR, 0)],
)
def test_love_fades_at_the_hourly_rate_down_to_zero(before, game_seconds, after):
    """Two an hour, a share of it for a shorter step, and never below zero."""
    assert love.faded(before, game_seconds, _config()) == pytest.approx(after)


def test_a_fade_rate_below_zero_fades_nothing():
    """A bad rate in the config cannot add love."""
    config = _config()
    config["love"]["fade_per_hour"] = -2
    assert love.faded(50, HOUR, config) == 50


@pytest.mark.parametrize(
    "stored_love, level",
    [
        (0, "stranger"),
        (19.99, "stranger"),
        (20, "liked"),
        (49.99, "liked"),
        (50, "cared_for"),
        (79.99, "cared_for"),
        (80, "loved"),
        (100, "loved"),
    ],
)
def test_each_level_starts_exactly_at_its_threshold(stored_love, level):
    """A blob has a level from its threshold on, and the one below just under it."""
    assert love.level_for(stored_love, "stranger", _config()) == level


@pytest.mark.parametrize("current", ["stranger", "liked", "cared_for", "loved"])
def test_love_alone_never_makes_a_blob_beloved(current):
    """However much love a blob holds, Loved is as high as love takes it."""
    assert love.level_for(1000, current, _config()) == "loved"


@pytest.mark.parametrize("stored_love", [0, 50, 100])
def test_a_beloved_blob_stays_beloved(stored_love):
    """Beloved is for life, whatever the blob's love is."""
    assert love.level_for(stored_love, "beloved", _config()) == "beloved"


@pytest.mark.parametrize(
    "stored_love, amount, fits",
    [(0, 30, 30), (90, 30, 10), (100, 30, 0), (99.5, 1, 0.5), (120, 30, 0)],
)
def test_a_gift_is_cut_to_what_the_blob_can_still_hold(stored_love, amount, fits):
    """All of it, the part that fits, or nothing for a blob that is full."""
    assert love.gift_that_fits(stored_love, amount, _config()) == pytest.approx(fits)


# The tick step.


def test_a_step_refills_the_pool(db):
    """One game hour adds ten to the pool."""
    _add_world(db, pool=50)
    _tend(db)
    assert _pool(db) == pytest.approx(60)


def test_a_step_stops_the_pool_at_its_cap(db):
    """A nearly full pool is filled and no more."""
    _add_world(db, pool=95)
    _tend(db)
    assert _pool(db) == 100


def test_a_full_pool_is_not_written_again(db, monkeypatch):
    """Nothing changed, so nothing is written."""
    _add_world(db, pool=100)
    monkeypatch.setattr(db.worlds, "update_one", _crash)
    _tend(db)
    assert _pool(db) == 100


def test_a_step_fades_every_living_blob_at_home_or_away(db):
    """Love fades wherever the blob is: the spec names no exception."""
    _add_world(db)
    at_home = _add_blob(db, 60, "cared_for")
    away = _add_blob(db, 60, "cared_for", location="travelling")
    resting = _add_blob(db, 60, "cared_for", location="resting")
    _tend(db)
    for blob_id in (at_home, away, resting):
        assert _love(db, blob_id) == (pytest.approx(58), "cared_for")
    assert _events(db) == []


def test_a_dead_blob_is_left_alone(db):
    """Only the living are loved."""
    _add_world(db)
    dead = _add_blob(db, 60, "cared_for", alive=False, location=None)
    _tend(db)
    assert _love(db, dead) == (60, "cared_for")


def test_a_blob_of_another_world_is_left_alone(db):
    """A step only touches its own world's blobs."""
    _add_world(db)
    other = _add_blob(db, 60, "cared_for", world_id="world-2")
    _tend(db)
    assert _love(db, other) == (60, "cared_for")


def test_a_blob_with_no_love_is_not_written_again(db, monkeypatch):
    """A Stranger with no love has nothing to fade."""
    _add_world(db, pool=100)
    blob_id = _add_blob(db, 0)
    monkeypatch.setattr(db.blobs, "update_one", _crash)
    _tend(db)
    assert _love(db, blob_id) == (0, "stranger")


def test_fading_below_a_threshold_drops_the_level_and_tells_the_player(db):
    """One event, about the blob, with its new level."""
    _add_world(db)
    blob_id = _add_blob(db, 51, "cared_for")
    _tend(db)
    assert _love(db, blob_id) == (pytest.approx(49), "liked")
    assert _events(db) == [("love_level_changed", [blob_id], "liked")]


def test_a_drop_across_two_levels_in_one_step_is_one_event(db):
    """A long step that takes a blob from Cared for to Stranger says so once."""
    _add_world(db)
    blob_id = _add_blob(db, 51, "cared_for")
    _tend(db, game_seconds=20 * HOUR)
    assert _love(db, blob_id) == (pytest.approx(11), "stranger")
    assert _events(db) == [("love_level_changed", [blob_id], "stranger")]


def test_a_beloved_blob_fades_but_stays_beloved(db):
    """Only the level is for life. The number fades like any other."""
    _add_world(db)
    blob_id = _add_blob(db, 21, "beloved")
    _tend(db)
    assert _love(db, blob_id) == (pytest.approx(19), "beloved")
    assert _events(db) == []


def test_a_stored_level_that_does_not_match_the_love_is_put_right(db):
    """The level always follows the love, and the change is news."""
    _add_world(db)
    blob_id = _add_blob(db, 0, "liked")
    _tend(db)
    assert _love(db, blob_id) == (0, "stranger")
    assert _events(db) == [("love_level_changed", [blob_id], "stranger")]


def test_blobs_are_handled_in_the_order_of_their_ids(db):
    """The same world always tells its news in the same order."""
    _add_world(db)
    _add_blob(db, 51, "cared_for", _id="b")
    _add_blob(db, 21, "liked", _id="a")
    _tend(db)
    assert _events(db) == [
        ("love_level_changed", ["a"], "stranger"),
        ("love_level_changed", ["b"], "liked"),
    ]


def test_a_crash_before_the_event_loses_it_and_never_adds_it_twice(db, monkeypatch):
    """The state is written first, so the next step finds nothing left to tell."""
    _add_world(db)
    blob_id = _add_blob(db, 51, "cared_for")
    with monkeypatch.context() as patch:
        patch.setattr(love, "add_event", _crash)
        with pytest.raises(RuntimeError):
            _tend(db)
    assert _love(db, blob_id) == (pytest.approx(49), "liked")
    assert _pool(db) == pytest.approx(60)
    _tend(db)
    assert _love(db, blob_id) == (pytest.approx(47), "liked")
    assert _events(db) == []


def test_run_by_the_clock_the_rates_count_game_hours(db, add_world):
    """Two real seconds at 3600 times speed are two game hours."""
    world = add_world(love_pool=0, love_cap=100)
    blob_id = _add_blob(db, 50, "cared_for", world_id=world["_id"])
    registry = Registry()
    registry.tick_step(order=20)(love.tend_love)
    advance_world(db, world, NOW, _config(speed=HOUR), registry)
    assert _pool(db, world["_id"]) == pytest.approx(20)
    assert _love(db, blob_id) == (pytest.approx(46), "liked")
    assert _events(db, world["_id"]) == [("love_level_changed", [blob_id], "liked")]


# The give_love handler.


def test_a_gift_moves_love_from_the_pool_to_the_blob(db):
    """The pool pays, the blob gains, and the new level is news."""
    _add_world(db, pool=50)
    blob_id = _add_blob(db, 5)
    assert _give(db, blob_id, 20) == ("done", None)
    assert _pool(db) == 30
    assert _love(db, blob_id) == (25, "liked")
    assert _events(db) == [("love_level_changed", [blob_id], "liked")]


def test_a_gift_that_changes_no_level_adds_no_news(db):
    """Love within one level is given quietly."""
    _add_world(db, pool=50)
    blob_id = _add_blob(db, 25, "liked")
    assert _give(db, blob_id, 10) == ("done", None)
    assert _love(db, blob_id) == (35, "liked")
    assert _events(db) == []


def test_a_gift_across_two_levels_is_one_event_with_the_final_level(db):
    """Sixty to a Stranger makes it Cared for, and says so once."""
    _add_world(db, pool=100)
    blob_id = _add_blob(db, 0)
    assert _give(db, blob_id, 60) == ("done", None)
    assert _love(db, blob_id) == (60, "cared_for")
    assert _events(db) == [("love_level_changed", [blob_id], "cared_for")]


def test_a_gift_past_the_most_a_blob_holds_takes_only_what_fits(db):
    """The blob is filled to 100 and the pool pays only for that."""
    _add_world(db, pool=50)
    blob_id = _add_blob(db, 90, "loved")
    assert _give(db, blob_id, 30) == ("done", None)
    assert _pool(db) == 40
    assert _love(db, blob_id) == (100, "loved")


def test_a_gift_to_a_full_blob_is_done_and_changes_nothing(db, monkeypatch):
    """Nothing fits, so nothing is spent and nothing is written."""
    _add_world(db, pool=50)
    blob_id = _add_blob(db, 100, "loved")
    monkeypatch.setattr(db.worlds, "update_one", _crash)
    monkeypatch.setattr(db.blobs, "update_one", _crash)
    assert _give(db, blob_id, 30) == ("done", None)
    assert _pool(db) == 50
    assert _love(db, blob_id) == (100, "loved")
    assert _events(db) == []


def test_a_gift_of_the_whole_pool_is_allowed(db):
    """The pool must hold the amount, and holding exactly that is enough."""
    _add_world(db, pool=20)
    blob_id = _add_blob(db, 0)
    assert _give(db, blob_id, 20) == ("done", None)
    assert _pool(db) == 0


def test_a_gift_to_a_beloved_blob_leaves_it_beloved(db):
    """The love rises, and the level is still the god's choice."""
    _add_world(db, pool=50)
    blob_id = _add_blob(db, 10, "beloved")
    assert _give(db, blob_id, 20) == ("done", None)
    assert _love(db, blob_id) == (30, "beloved")
    assert _events(db) == []


def test_a_gift_larger_than_the_pool_is_rejected(db):
    """The whole amount must be in the pool, even if only part would fit."""
    _add_world(db, pool=20)
    blob_id = _add_blob(db, 95, "loved")
    assert _give(db, blob_id, 30) == ("rejected", love.POOL_SHORT)
    assert _pool(db) == 20
    assert _love(db, blob_id) == (95, "loved")
    assert _events(db) == []


@pytest.mark.parametrize("location", ["travelling", "resting"])
def test_a_gift_to_a_blob_that_is_away_is_rejected(db, location):
    """Love can only be given at home."""
    _add_world(db, pool=50)
    blob_id = _add_blob(db, 5, location=location)
    assert _give(db, blob_id, 20) == ("rejected", love.NOT_AT_HOME)
    assert _pool(db) == 50
    assert _love(db, blob_id) == (5, "stranger")
    assert _events(db) == []


def test_a_gift_to_a_dead_blob_is_rejected(db):
    """A dead blob has no location, and is told apart from one that is away."""
    _add_world(db, pool=50)
    blob_id = _add_blob(db, 5, alive=False, location=None)
    assert _give(db, blob_id, 20) == ("rejected", love.BLOB_DEAD)
    assert _pool(db) == 50
    assert _love(db, blob_id) == (5, "stranger")
    assert _events(db) == []


@pytest.mark.parametrize(
    "amount", [0, -5, True, "20", None, float("inf"), float("nan"), [20]]
)
def test_a_gift_with_a_bad_amount_is_rejected(db, amount):
    """The amount must be a real number above zero."""
    _add_world(db, pool=50)
    blob_id = _add_blob(db, 5)
    assert _give(db, blob_id, amount) == ("rejected", love.BAD_AMOUNT)
    assert _pool(db) == 50
    assert _love(db, blob_id) == (5, "stranger")
    assert _events(db) == []


def test_a_gift_that_names_no_amount_is_rejected(db):
    """A payload without an amount is a bad amount."""
    _add_world(db, pool=50)
    blob_id = _add_blob(db, 5)
    action = _action(db, blob_id, 20)
    action["payload"] = {"blob_id": blob_id}
    registry = Registry()
    registry.action_handler("give_love")(love.give_love)
    assert handle_action(db, action, NOW, _config(), registry) == "rejected"
    assert db.actions.find_one({"_id": action["_id"]})["reason"] == love.BAD_AMOUNT
    assert _pool(db) == 50


def test_a_gift_that_names_no_blob_is_rejected(db):
    """A payload without a blob_id reaches the handler, which turns it down."""
    _add_world(db, pool=50)
    blob_id = _add_blob(db, 5)
    action = _action(db, blob_id, 20)
    action["payload"] = {"amount": 20}
    registry = Registry()
    registry.action_handler("give_love")(love.give_love)
    assert handle_action(db, action, NOW, _config(), registry) == "rejected"
    assert db.actions.find_one({"_id": action["_id"]})["reason"] == NO_BLOB_FOUND
    assert _pool(db) == 50
    assert _love(db, blob_id) == (5, "stranger")
    assert _events(db) == []


def test_a_gift_to_an_unknown_blob_is_rejected(db):
    """No blob has that id, so nothing is spent."""
    _add_world(db, pool=50)
    assert _give(db, "no-such-blob", 20) == ("rejected", NO_BLOB_FOUND)
    assert _pool(db) == 50
    assert _events(db) == []


def test_the_handler_itself_rejects_an_unknown_blob(db):
    """The handler looks the blob up itself and does not lean on the queue."""
    _add_world(db, pool=50)
    with pytest.raises(Rejected) as rejection:
        _give_directly(db, "no-such-blob", 20)
    assert rejection.value.reason == NO_BLOB_FOUND
    assert _pool(db) == 50
    assert _events(db) == []


def test_a_gift_to_a_blob_of_another_world_is_rejected(db):
    """A living blob at home in someone else's world gets nothing."""
    _add_world(db, pool=50)
    _add_world(db, "world-2", pool=70, user_id="player-2")
    theirs = _add_blob(db, 5, world_id="world-2")
    before = db.blobs.find_one({"_id": theirs})
    assert _give(db, theirs, 20) == ("rejected", NO_BLOB_FOUND)
    assert db.blobs.find_one({"_id": theirs}) == before
    assert (_pool(db), _pool(db, "world-2")) == (50, 70)
    assert _events(db) == []
    assert _events(db, "world-2") == []


def test_the_handler_itself_rejects_a_blob_of_another_world(db):
    """The handler looks the blob up by its id and the action's world together."""
    _add_world(db, pool=50)
    _add_world(db, "world-2", pool=70, user_id="player-2")
    theirs = _add_blob(db, 5, world_id="world-2")
    before = db.blobs.find_one({"_id": theirs})
    with pytest.raises(Rejected) as rejection:
        _give_directly(db, theirs, 20)
    assert rejection.value.reason == NO_BLOB_FOUND
    assert db.blobs.find_one({"_id": theirs}) == before
    assert (_pool(db), _pool(db, "world-2")) == (50, 70)
    assert _events(db) == []
    assert _events(db, "world-2") == []


def test_the_pool_is_written_before_the_blob(db, monkeypatch):
    """A crash between the two writes costs love and never gives it for free."""
    _add_world(db, pool=50)
    blob_id = _add_blob(db, 5)
    monkeypatch.setattr(db.blobs, "update_one", _crash)
    with pytest.raises(RuntimeError):
        _give_directly(db, blob_id, 20)
    assert _pool(db) == 30
    assert _love(db, blob_id) == (5, "stranger")


def test_a_crash_before_the_gift_event_leaves_the_gift_given(db, monkeypatch):
    """The state is written first and the news last."""
    _add_world(db, pool=50)
    blob_id = _add_blob(db, 5)
    monkeypatch.setattr(love, "add_event", _crash)
    with pytest.raises(RuntimeError):
        _give_directly(db, blob_id, 20)
    assert _pool(db) == 30
    assert _love(db, blob_id) == (25, "liked")
    assert _events(db) == []


# End to end.


def _play_a_gift(db, amount):
    """The real loop: a new world, one gift to a founder, and one wake-up.

    At 3600 times real speed one real second is one game hour and one step.
    The engine handles the gift first and then runs the step, so the love
    given has already faded for an hour when the wake-up is over. Returns
    the world's id, the founder's id and the action's id.
    """
    load_features()
    db.config.insert_one({"_id": "config", "time": {"speed": HOUR}})
    user_id = db.users.insert_one({"last_seen_at": NOW}).inserted_id
    action = {"_id": ObjectId(), "user_id": user_id, "type": "create_world"}
    world_id = create_world(ActionContext(db, action, None, NOW, DEFAULT_CONFIG), 5)
    founder = min(blob["_id"] for blob in db.blobs.find({"world_id": world_id}))
    gift = _action(db, founder, amount, world_id=world_id, user_id=user_id)
    loop.run_tick(db, NOW + timedelta(seconds=1))
    return world_id, founder, gift["_id"]


def _love_news(db, world_id):
    """A world's love_level_changed events, in the order they were added."""
    return [
        event for event in _events(db, world_id) if event[0] == "love_level_changed"
    ]


def test_the_whole_first_pool_makes_a_founder_liked_for_good(db):
    """A new player who gives one founder all 5 love sees it stay Liked."""
    world_id, founder, _ = _play_a_gift(db, 5)
    assert _love(db, founder) == (pytest.approx(4.95), "liked")
    assert _love_news(db, world_id) == [("love_level_changed", [founder], "liked")]


def test_a_gift_to_a_founder_in_the_real_loop(db):
    """A world the engine made takes a gift, then refills and fades.

    The pool starts full at 5: the gift takes 3 and the hour gives 1.25
    back. The founder gets 3 and the hour fades 0.05, still short of Liked.
    """
    world_id, founder, gift_id = _play_a_gift(db, 3)
    assert db.actions.find_one({"_id": gift_id})["status"] == "done"
    assert _pool(db, world_id) == pytest.approx(3.25)
    assert _love(db, founder) == (pytest.approx(2.95), "stranger")
    assert not _love_news(db, world_id)
    others = db.blobs.find({"world_id": world_id, "_id": {"$ne": founder}})
    assert [(blob["love"], blob["love_level"]) for blob in others] == [
        (0, "stranger")
    ] * 3


def test_a_gift_that_only_just_reaches_a_level_fades_back_in_the_same_wake_up(db):
    """Fresh love moves a blob up and fading moves it back down, each with news.

    A gift of exactly 4 makes a Stranger Liked. The step that follows in the
    same wake-up fades it under 4, so it is a Stranger again.
    """
    world_id, founder, _ = _play_a_gift(db, 4)
    assert _pool(db, world_id) == pytest.approx(2.25)
    assert _love(db, founder) == (pytest.approx(3.95), "stranger")
    assert _love_news(db, world_id) == [
        ("love_level_changed", [founder], "liked"),
        ("love_level_changed", [founder], "stranger"),
    ]


# Wiring.


def test_the_engine_loads_love_between_ageing_and_friends():
    """The module is a named feature, and its step has the planned order."""
    assert "engine.love" in FEATURES
    load_features()
    orders = {step.name: step.order for step in REGISTRY.steps()}
    assert orders["age_blobs"] == 10
    assert orders["tend_love"] == 20
    assert orders["make_friends"] == 30
    assert REGISTRY.handlers["give_love"] is love.give_love
