"""Tests for blobs making friends at home, and friendships ending on a death."""

import random
from datetime import datetime, timedelta

import pytest
from bson import ObjectId
from test_ageing import _add, _events
from test_ageing import _config as _short_life

from engine import ageing, friends, loop
from engine.actions import ActionContext
from engine.clock import StepContext, advance_world
from engine.config import DEFAULT_CONFIG
from engine.create_world import create_world
from engine.features import FEATURES, load_features
from engine.registry import REGISTRY, Registry

NOW = datetime(2026, 12, 12, 12, 0, 0)
HOUR = 3600


def _config(chance=1.0, speed=1):
    """The short life tests/test_ageing.py uses, with the given befriending rate."""
    config = _short_life(speed)
    config["friends"]["befriend_chance_per_hour"] = chance
    return config


def _befriend(db, first, second):
    """Store a friendship on both blobs, as the engine leaves it."""
    db.blobs.update_one({"_id": first}, {"$push": {"friends": second}})
    db.blobs.update_one({"_id": second}, {"$push": {"friends": first}})


def _friends(db, blob_id):
    """The friends a blob has stored."""
    return db.blobs.find_one({"_id": blob_id})["friends"]


def _step(db, world_id="world-1", game_seconds=HOUR, config=None, seed=1):
    """What a tick step gets for one step of a world."""
    world = db.worlds.find_one({"_id": world_id}) or {"_id": world_id}
    return StepContext(
        db, world, NOW, config or _config(), 1, game_seconds, random.Random(seed)
    )


def _crash(*_args):
    """Stand in for a write at the moment the engine stops."""
    raise RuntimeError("the engine stopped")


# The pure rules.


@pytest.mark.parametrize(
    "game_seconds, chance",
    [
        (HOUR, 0.05),
        (HOUR / 2, 1 - 0.95**0.5),
        (2 * HOUR, 1 - 0.95**2),
        (0, 0.0),
    ],
)
def test_the_chance_for_a_step_keeps_the_hourly_rate(game_seconds, chance):
    """One game hour gives the config rate, and other lengths compound it."""
    config = _config(chance=0.05)
    assert friends.befriend_chance(game_seconds, config) == pytest.approx(chance)


def test_two_half_hour_steps_are_one_hour_step():
    """Missing in both halves is as likely as missing in the whole hour."""
    config = _config(chance=0.05)
    half = friends.befriend_chance(HOUR / 2, config)
    assert 1 - (1 - half) ** 2 == pytest.approx(0.05)


@pytest.mark.parametrize(
    "rate, chance", [(0, 0.0), (1, 1.0), (-0.5, 0.0), (1.5, 1.0), (0.3, 0.3)]
)
def test_a_rate_outside_zero_to_one_is_held_inside_it(rate, chance):
    """A chance is a number from 0 to 1, whatever the config holds."""
    config = _config(chance=rate)
    assert friends.befriend_chance(HOUR, config) == pytest.approx(chance)


def test_every_pair_of_strangers_befriends_at_a_chance_of_one():
    """Three blobs make three pairs, each listed once with the lower id first."""
    blobs = [{"_id": number, "friends": []} for number in (1, 2, 3)]
    pairs = friends.new_friendships(blobs, 1.0, random.Random(1))
    assert pairs == [(1, 2), (1, 3), (2, 3)]


def test_no_pair_befriends_at_a_chance_of_zero():
    """A chance of 0 never makes a friendship."""
    blobs = [{"_id": number, "friends": []} for number in (1, 2, 3)]
    assert not friends.new_friendships(blobs, 0.0, random.Random(1))


def test_blobs_that_are_friends_already_are_skipped():
    """A pair that is friends is not rolled for again."""
    blobs = [
        {"_id": 1, "friends": [2]},
        {"_id": 2, "friends": [1]},
        {"_id": 3, "friends": []},
    ]
    pairs = friends.new_friendships(blobs, 1.0, random.Random(1))
    assert pairs == [(1, 3), (2, 3)]


@pytest.mark.parametrize("first, second", [([2], []), ([], [1])])
def test_a_pair_that_only_one_blob_lists_is_not_rolled_for(first, second):
    """A friendship either blob lists counts, whichever of the two it is."""
    blobs = [{"_id": 1, "friends": first}, {"_id": 2, "friends": second}]
    assert not friends.new_friendships(blobs, 1.0, random.Random(1))


def test_the_same_seed_gives_the_same_friendships():
    """The rolls come only from the generator passed in, in a fixed order."""
    blobs = [{"_id": number, "friends": []} for number in range(8)]
    first = friends.new_friendships(blobs, 0.5, random.Random(7))
    second = friends.new_friendships(blobs, 0.5, random.Random(7))
    other = friends.new_friendships(blobs, 0.5, random.Random(8))
    assert first == second
    assert 0 < len(first) < 28
    assert first != other


def test_pairs_befriend_at_about_the_default_rate():
    """Over many seeded game hours at a rate of 0.05, about 5 in 100 pairs befriend."""
    blobs = [{"_id": number, "friends": []} for number in range(8)]
    chance = friends.befriend_chance(HOUR, _config(chance=0.05))
    made = sum(
        len(friends.new_friendships(blobs, chance, random.Random(seed)))
        for seed in range(500)
    )
    assert made / (500 * 28) == pytest.approx(0.05, abs=0.01)


# The tick step, against the database.


def test_two_blobs_at_home_become_friends(db):
    """Each lists the other, and one befriended event names both, lower id first."""
    first = _add(db)
    second = _add(db)
    friends.make_friends(_step(db))
    assert _friends(db, first) == [second]
    assert _friends(db, second) == [first]
    assert _events(db) == [("befriended", [first, second], None)]


def test_only_the_friends_list_of_a_blob_changes(db):
    """Befriending writes nothing but `friends`."""
    first = _add(db)
    _add(db)
    before = db.blobs.find_one({"_id": first})
    friends.make_friends(_step(db))
    after = db.blobs.find_one({"_id": first})
    del before["friends"], after["friends"]
    assert after == before


@pytest.mark.parametrize(
    "changes",
    [
        {"location": "travelling"},
        {"location": "resting"},
        {"alive": False, "location": None},
        {"world_id": "world-2"},
    ],
)
def test_a_blob_that_is_not_at_home_in_this_world_makes_no_friends(db, changes):
    """A blob away, dead or in another world is left exactly as it was."""
    at_home = _add(db)
    outsider = _add(db, **changes)
    before = db.blobs.find_one({"_id": outsider})
    friends.make_friends(_step(db))
    assert db.blobs.find_one({"_id": outsider}) == before
    assert _friends(db, at_home) == []
    assert _events(db) == []


def test_a_child_and_an_elder_at_home_can_befriend(db):
    """Every life stage makes friends."""
    child = _add(db, age=10, life_stage="child")
    elder = _add(db, age=450, life_stage="elder")
    friends.make_friends(_step(db))
    assert _friends(db, child) == [elder]
    assert _friends(db, elder) == [child]


def test_friends_get_no_second_event_and_no_second_entry(db):
    """A pair that is friends already is left alone."""
    first = _add(db)
    second = _add(db)
    _befriend(db, first, second)
    friends.make_friends(_step(db))
    assert _friends(db, first) == [second]
    assert _friends(db, second) == [first]
    assert _events(db) == []


def test_a_friendship_with_a_blob_that_is_away_is_kept(db):
    """Going on a trip ends nothing, and no new friends are made with it."""
    at_home = _add(db)
    away = _add(db, location="travelling")
    newcomer = _add(db)
    _befriend(db, at_home, away)
    friends.make_friends(_step(db))
    assert _friends(db, at_home) == [away, newcomer]
    assert _friends(db, away) == [at_home]
    assert _events(db) == [("befriended", [at_home, newcomer], None)]


def test_nothing_happens_at_a_rate_of_zero(db):
    """With befriending off the step changes nothing and adds no news."""
    first = _add(db)
    second = _add(db)
    friends.make_friends(_step(db, config=_config(chance=0)))
    assert (_friends(db, first), _friends(db, second)) == ([], [])
    assert _events(db) == []


def test_a_step_that_covers_no_game_time_makes_no_friends(db):
    """Even at a rate of 1, no time means no chance."""
    first = _add(db)
    _add(db)
    assert friends.befriend_chance(0, _config(chance=1)) == 0
    friends.make_friends(_step(db, game_seconds=0, config=_config(chance=1)))
    assert _friends(db, first) == []
    assert _events(db) == []


def test_the_step_rolls_with_the_generator_it_is_given(db):
    """The same seeded generator gives the same friendships, another seed others."""

    def play(world_id, seed):
        ids = [_add(db, world_id=world_id) for _ in range(8)]
        ctx = _step(db, world_id, config=_config(chance=0.5), seed=seed)
        friends.make_friends(ctx)
        return [
            sorted(ids.index(friend) for friend in _friends(db, blob_id))
            for blob_id in ids
        ]

    first, second, other = play("world-1", 3), play("world-2", 3), play("world-3", 4)
    assert first == second
    assert first != other
    assert 0 < sum(len(row) for row in first) < 56


def test_a_friendship_is_stored_before_it_is_news(db, monkeypatch):
    """A crash on the event leaves both lists written and never repeats the news."""
    first = _add(db)
    second = _add(db)
    monkeypatch.setattr(friends, "add_event", _crash)
    with pytest.raises(RuntimeError):
        friends.make_friends(_step(db))
    monkeypatch.undo()
    assert _friends(db, first) == [second]
    assert _friends(db, second) == [first]
    friends.make_friends(_step(db))
    assert _events(db) == []


def test_a_crash_between_the_two_list_writes_is_repaired_without_news(db, monkeypatch):
    """The next step completes the friendship and adds no event for it."""
    first = _add(db)
    second = _add(db)
    update_one = db.blobs.update_one

    def crash_on_the_second(query, update):
        if query["_id"] == second:
            raise RuntimeError("the engine stopped")
        return update_one(query, update)

    monkeypatch.setattr(db.blobs, "update_one", crash_on_the_second)
    with pytest.raises(RuntimeError):
        friends.make_friends(_step(db))
    monkeypatch.undo()
    assert (_friends(db, first), _friends(db, second)) == ([second], [])
    assert _events(db) == []

    friends.make_friends(_step(db))
    assert (_friends(db, first), _friends(db, second)) == ([second], [first])
    assert _events(db) == []


def test_a_friendship_only_the_later_blob_lists_is_completed_without_news(db):
    """The repair works whichever blob holds the entry, even at a rate of 1."""
    first = _add(db)
    second = _add(db, friends=[first])
    friends.make_friends(_step(db))
    assert (_friends(db, first), _friends(db, second)) == ([second], [first])
    assert _events(db) == []


def test_pairs_are_rolled_in_the_order_of_their_ids(db):
    """The rolls follow the ids, not the order the database returns the blobs in.

    Three blobs stored with their ids out of order must befriend exactly as
    the same three taken in id order do, with the same seed.
    """
    ids = [ObjectId() for _ in range(3)]
    for blob_id in (ids[2], ids[0], ids[1]):
        _add(db, _id=blob_id)
    in_order = [{"_id": blob_id, "friends": []} for blob_id in ids]
    for seed in range(20):
        db.blobs.update_many({}, {"$set": {"friends": []}})
        db.events.delete_many({})
        friends.make_friends(_step(db, config=_config(chance=0.5), seed=seed))
        expected = friends.new_friendships(in_order, 0.5, random.Random(seed))
        made = [tuple(blob_ids) for _, blob_ids, _ in _events(db)]
        assert made == expected


def test_a_one_sided_entry_for_a_dead_blob_is_not_completed(db):
    """The repair never writes a friendship with a dead blob."""
    dead = _add(db, alive=False, location=None)
    living = _add(db, friends=[dead])
    friends.make_friends(_step(db, config=_config(chance=0)))
    assert _friends(db, dead) == []
    assert _friends(db, living) == [dead]


def test_a_death_that_failed_half_way_adds_no_befriended_event(db, monkeypatch):
    """A half-done death looks like a half-made friendship, so the repair is silent.

    The death's own write fails without stopping the engine. The friendship
    is put back while the blob still lives, with no news, and the next step's
    death ends it exactly once.
    """
    config = _config(chance=0)
    friend = _add(db)
    dying = _add(db, age=495, life_stage="elder")
    _befriend(db, friend, dying)
    update_one = db.blobs.update_one

    def fail_the_death(query, update):
        if update.get("$set", {}).get("alive") is False:
            raise RuntimeError("the write failed")
        return update_one(query, update)

    monkeypatch.setattr(db.blobs, "update_one", fail_the_death)
    with pytest.raises(RuntimeError):
        ageing.age_blobs(_step(db, game_seconds=10, config=config))
    assert (_friends(db, friend), _friends(db, dying)) == ([], [friend])
    friends.make_friends(_step(db, game_seconds=10, config=config))
    monkeypatch.undo()
    assert db.blobs.find_one({"_id": dying})["alive"] is True
    assert (_friends(db, friend), _friends(db, dying)) == ([dying], [friend])
    assert _events(db) == []

    ageing.age_blobs(_step(db, game_seconds=10, config=config))
    assert db.blobs.find_one({"_id": dying})["alive"] is False
    assert (_friends(db, friend), _friends(db, dying)) == ([], [])
    assert _events(db) == [
        ("friendship_ended", [dying, friend], None),
        ("died", [dying], "old_age"),
    ]


def test_run_by_the_clock_one_world_seed_gives_the_same_friendships(db, add_world):
    """Run by the clock, two worlds with one seed make the same friendships."""
    registry = Registry()
    registry.tick_step(order=30)(friends.make_friends)

    def play(seed):
        world = add_world(seed=seed)
        ids = [_add(db, world_id=world["_id"]) for _ in range(8)]
        advance_world(db, world, NOW, _config(chance=0.5, speed=HOUR), registry)
        assert db.worlds.find_one({"_id": world["_id"]})["step"] == 2
        return [
            sorted(ids.index(friend) for friend in _friends(db, blob_id))
            for blob_id in ids
        ]

    first, second, other = play(11), play(11), play(12)
    assert first == second
    assert first != other


def test_the_engine_loads_friends_between_ageing_and_the_world_ending():
    """The module is a named feature, and its step has the planned order."""
    assert "engine.friends" in FEATURES
    load_features()
    orders = {step.name: step.order for step in REGISTRY.steps()}
    assert orders["age_blobs"] == 10
    assert orders["make_friends"] == 30
    assert orders["end_empty_world"] == 90


# The friendship part of a death, as ageing and later trips call it.


def test_leaving_removes_the_blob_from_every_list_that_holds_it(db):
    """The others forget the blob, and its own list is returned and left alone."""
    first = _add(db)
    second = _add(db)
    leaving = _add(db)
    elsewhere = _add(db, world_id="world-2", friends=[leaving])
    _befriend(db, first, second)
    _befriend(db, first, leaving)
    _befriend(db, second, leaving)
    assert friends.leave_friends(_step(db), leaving) == [first, second]
    assert _friends(db, first) == [second]
    assert _friends(db, second) == [first]
    assert _friends(db, leaving) == [first, second]
    assert _friends(db, elsewhere) == [leaving]
    assert _events(db) == []


def test_leaving_also_clears_a_list_the_blob_does_not_know_of(db):
    """A one-sided entry for the blob is removed too, so no dead blob stays listed."""
    leaving = _add(db)
    other = _add(db, friends=[leaving])
    assert friends.leave_friends(_step(db), leaving) == []
    assert _friends(db, other) == []


def test_each_ended_friendship_is_one_event(db):
    """One friendship_ended per friend, the blob first, in the order given."""
    friends.add_friendships_ended(_step(db), "gone", ["one", "two"])
    assert _events(db) == [
        ("friendship_ended", ["gone", "one"], None),
        ("friendship_ended", ["gone", "two"], None),
    ]


def test_a_blob_with_no_friends_ends_no_friendship(db):
    """No friends, no news."""
    friends.add_friendships_ended(_step(db), "gone", [])
    assert _events(db) == []


# End to end.


def test_founders_make_friends_and_death_ends_every_friendship_once(db):
    """The real loop: four founders befriend, and their deaths end it all.

    At 3600 times real speed one real second is one game hour and one step.
    With a rate of 1 every pair befriends on the first step. Founders die
    together after 144 hours.
    """
    load_features()
    stored = {"time": {"speed": HOUR}, "friends": {"befriend_chance_per_hour": 1}}
    db.config.insert_one({"_id": "config", **stored})
    user_id = db.users.insert_one({"last_seen_at": NOW}).inserted_id
    action = {"_id": ObjectId(), "user_id": user_id, "type": "create_world"}
    world_id = create_world(ActionContext(db, action, None, NOW, DEFAULT_CONFIG), 5)
    founders = sorted(blob["_id"] for blob in db.blobs.find({"world_id": world_id}))
    assert len(founders) == 4

    loop.run_tick(db, NOW + timedelta(seconds=1))
    made = [ids for kind, ids, _ in _events(db, world_id) if kind == "befriended"]
    assert made == [
        [founders[0], founders[1]],
        [founders[0], founders[2]],
        [founders[0], founders[3]],
        [founders[1], founders[2]],
        [founders[1], founders[3]],
        [founders[2], founders[3]],
    ]
    for blob_id in founders:
        others = [other for other in founders if other != blob_id]
        assert sorted(_friends(db, blob_id)) == others

    for seconds in (50, 100, 150):
        loop.run_tick(db, NOW + timedelta(seconds=seconds))
    assert db.worlds.find_one({"_id": world_id})["status"] == "ended"
    news = _events(db, world_id)
    assert len([kind for kind, _, _ in news if kind == "befriended"]) == 6
    ended = [frozenset(ids) for kind, ids, _ in news if kind == "friendship_ended"]
    assert len(ended) == 6
    assert set(ended) == {frozenset(pair) for pair in made}
    for blob in db.blobs.find({"world_id": world_id}):
        assert (blob["alive"], blob["friends"]) == (False, [])
