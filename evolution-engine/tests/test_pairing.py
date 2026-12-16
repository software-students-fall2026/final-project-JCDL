"""Tests for blobs pairing at home and having children."""

import random
from datetime import datetime, timedelta

import pytest
from bson import ObjectId
from test_ageing import _config as _short_life
from test_ageing import _events, _friend

from engine import loop, pairing
from engine.achievements import TOO_FEW_POINTS
from engine.actions import NO_BLOB_FOUND, NOT_UNDERSTOOD, ActionContext, Rejected
from engine.clock import StepContext
from engine.config import DEFAULT_CONFIG
from engine.create_world import create_world, make_founder
from engine.features import FEATURES, load_features
from engine.registry import REGISTRY

NOW = datetime(2026, 12, 12, 12, 0, 0)
HOUR = 3600
DAY = 24 * HOUR
THROWBACK = {"blend": 0, "throwback": 1, "mutation": 0}
TEN = {"strength": 10, "speed": 10, "health": 10, "stamina": 10}


def _config(rate=1.0, **breeding):
    """The short life tests/test_ageing.py uses, with the given pairing rate.

    Every child roll succeeds unless `child_chance` says otherwise, so a
    pairing gives `max_children` children when there is room. Any other
    argument replaces a breeding setting.
    """
    config = _short_life()
    config["breeding"].update(
        {"pair_chance_per_hour": rate, "child_chance": 1.0, "fertility_bonus": 0.0}
    )
    config["breeding"].update(breeding)
    return config


def _blob(**changes):
    """An adult at home that is able to breed, as `blobs` stores it.

    It is a founder with 10 in every base stat and 5 in every hidden one, so
    the numbers in the tests are easy to read.
    """
    blob = make_founder("world-1", NOW, DEFAULT_CONFIG, random.Random(0))
    blob["age"] = 200
    blob["base"] = dict(TEN)
    blob["stats_now"] = dict(TEN)
    blob["health_now"] = TEN["health"]
    blob["hidden"] = {"luck": 5, "talent": 5, "fertility": 5}
    blob.update(changes)
    return blob


def _add(db, **changes):
    """Store a blob and return its id."""
    return db.blobs.insert_one(_blob(**changes)).inserted_id


def _world(db, capacity=8, generation=0, world_id="world-1"):
    """Store an active world with room in its Meadow."""
    db.worlds.insert_one(
        {
            "_id": world_id,
            "status": "active",
            "capacity": capacity,
            "generation": generation,
            "seed": 1,
        }
    )


def _step(db, config=None, game_seconds=HOUR, seed=1, world_id="world-1"):
    """What a tick step gets for one step of a world."""
    world = db.worlds.find_one({"_id": world_id})
    return StepContext(
        db, world, NOW, config or _config(), 1, game_seconds, random.Random(seed)
    )


def _children(db, world_id="world-1"):
    """The blobs born in a world, oldest first."""
    return list(db.blobs.find({"world_id": world_id, "origin": "born"}).sort("_id", 1))


def _parent(db, blob_id):
    """What a blob's breeding fields hold."""
    blob = db.blobs.find_one({"_id": blob_id})
    return blob["times_bred"], blob["last_bred_at"]


# The chance that a pair pairs.


@pytest.mark.parametrize(
    "game_seconds, chance",
    [(HOUR, 0.1), (HOUR / 2, 0.05), (2 * HOUR, 0.2), (20 * HOUR, 1.0), (0, 0.0)],
)
def test_the_chance_for_a_step_is_the_rate_times_its_hours(game_seconds, chance):
    """One game hour gives the config rate, other lengths their share, 1 at most."""
    first, second = _blob(_id=1), _blob(_id=2)
    found = pairing.pair_chance(first, second, game_seconds, _config(rate=0.1))
    assert found == pytest.approx(chance)


@pytest.mark.parametrize("rate, chance", [(0, 0.0), (-0.5, 0.0), (1.5, 1.0)])
def test_a_rate_outside_zero_to_one_is_held_inside_it(rate, chance):
    """A chance is a number from 0 to 1, whatever the config holds."""
    first, second = _blob(_id=1), _blob(_id=2)
    assert pairing.pair_chance(first, second, HOUR, _config(rate=rate)) == chance


@pytest.mark.parametrize(
    "tier, times",
    [
        ("strangers", 1.0),
        ("acquaintances", 1.25),
        ("friends", 1.5),
        ("close_friends", 2.0),
        ("best_friends", 2.5),
    ],
)
def test_a_closer_friendship_makes_a_pair_likelier(tier, times):
    """The pair's tier multiplies the chance by `friends.tier_pairing`."""
    first = _blob(
        _id=1, friends=[_friend(3, 30.0, "best_friends"), _friend(2, 0, tier)]
    )
    second = _blob(_id=2)
    found = pairing.pair_chance(first, second, HOUR, _config(rate=0.1))
    assert found == pytest.approx(0.1 * times)


def test_a_pair_with_no_entry_is_strangers_and_a_bare_id_is_acquaintances():
    """No entry gives no bonus, and an id from before tiers counts as befriended."""
    assert pairing.friendship_tier(_blob(friends=[_friend(7)]), 2) == "strangers"
    assert pairing.friendship_tier(_blob(friends=[7, 2]), 2) == "acquaintances"


@pytest.mark.parametrize(
    "levels, times",
    [
        (("stranger", "stranger"), 1.0),
        (("loved", "stranger"), 1.25),
        (("loved", "loved"), 1.5),
        (("liked", "cared_for"), 1.175),
        (("beloved", "beloved"), 1.5),
    ],
)
def test_love_helps_by_the_average_of_the_two_levels(levels, times):
    """Each blob's love level gives a multiplier, and the pair gets their average."""
    first = _blob(_id=1, love_level=levels[0])
    second = _blob(_id=2, love_level=levels[1])
    found = pairing.pair_chance(first, second, HOUR, _config(rate=0.1))
    assert found == pytest.approx(0.1 * times)


def test_friendship_and_love_multiply_and_the_chance_stops_at_one():
    """Loved best friends get both bonuses, and never more than a sure thing."""
    first = _blob(_id=1, love_level="loved", friends=[_friend(2, 30.0, "best_friends")])
    second = _blob(_id=2, love_level="loved")
    assert pairing.pair_chance(first, second, HOUR, _config(rate=0.1)) == (
        pytest.approx(0.1 * 2.5 * 1.5)
    )
    assert pairing.pair_chance(first, second, HOUR, _config(rate=0.5)) == 1.0


def test_no_pair_pairs_at_a_rate_of_zero(db):
    """With the rate at 0 a step changes nothing."""
    _world(db)
    parents = [_add(db), _add(db)]
    pairing.pair_blobs(_step(db, _config(rate=0)))
    assert not _children(db)
    assert [_parent(db, blob_id) for blob_id in parents] == [(0, None), (0, None)]
    assert _events(db) == []


# Who can pair.


@pytest.mark.parametrize(
    "changes",
    [
        {"life_stage": "child", "age": 50},
        {"life_stage": "elder", "age": 450},
        {"location": "travelling"},
        {"location": "resting"},
        {"times_bred": 3},
        {"times_bred": 1, "last_bred_at": NOW - timedelta(hours=11)},
        {"alive": False, "location": None},
        {"world_id": "world-2"},
    ],
)
def test_only_rested_adults_at_home_have_children(db, changes):
    """A pair with one blob that cannot breed has no children, however sure the roll."""
    _world(db)
    _add(db)
    _add(db, **changes)
    pairing.pair_blobs(_step(db))
    assert not _children(db)
    assert _events(db) == []


def test_a_blob_that_has_rested_long_enough_pairs_again(db):
    """After the rest between breedings the same two blobs have children again."""
    _world(db)
    rested = NOW - timedelta(hours=12)
    parents = [_add(db, times_bred=1, last_bred_at=rested) for _ in range(2)]
    pairing.pair_blobs(_step(db))
    assert len(_children(db)) == 3
    assert [_parent(db, blob_id) for blob_id in parents] == [(2, NOW), (2, NOW)]


# What a child is.


def test_a_child_has_every_field_a_blob_stores(db):
    """A newborn has the fields of a founder and its checkpoint visits."""
    _world(db)
    parents = [_add(db), _add(db)]
    pairing.pair_blobs(_step(db))
    child = _children(db)[0]
    founder = make_founder("world-1", NOW, DEFAULT_CONFIG, random.Random(1))
    assert set(child) == set(founder) | {"_id", "checkpoint_visits"}
    assert child["world_id"] == "world-1"
    assert (child["origin"], child["parents"], child["found_by"]) == (
        "born",
        parents,
        None,
    )
    assert (child["generation"], child["born_at"]) == (1, NOW)
    assert isinstance(child["name"], str) and child["name"]
    assert child["named_by_player"] is False
    assert (child["age"], child["life_stage"]) == (0, "child")
    assert (child["love"], child["love_level"], child["rank"]) == (
        0,
        "stranger",
        "rookie",
    )
    assert (child["location"], child["expedition_id"]) == ("home", None)
    assert (child["checkpoint_visits"], child["friends"]) == ({}, [])
    assert (child["times_bred"], child["last_bred_at"]) == (0, None)
    assert (child["alive"], child["died_at"], child["death_cause"]) == (
        True,
        None,
        None,
    )
    assert set(child["genes"]) == set(_blob()["genes"])
    assert set(child["base"]) == {"strength", "speed", "health", "stamina"}
    assert set(child["hidden"]) == {"luck", "talent", "fertility"}


def test_a_newborn_has_the_stats_of_its_age_and_full_health(db):
    """`stats_now` is the birth share of the full-grown stats, with nothing lost."""
    _world(db)
    evolved = {"regen": 4}
    _add(db, evolved=evolved)
    _add(db, evolved=evolved)
    pairing.pair_blobs(_step(db))
    for child in _children(db):
        full = {**child["base"], **child["evolved"]}
        assert "regen" in full
        assert child["stats_now"] == {
            key: round(value * 0.3, 2) for key, value in full.items()
        }
        assert child["health_now"] == child["stats_now"]["health"]
        assert child["fatigue"] == 0


def test_a_childs_numbers_are_kept_to_two_decimals(db):
    """Stats and number genes are stored like a founder's, with no long tail."""
    _world(db)
    evolved = {"regen": 4.444}
    _add(
        db,
        base={"strength": 10.111, "speed": 9.777, "health": 10, "stamina": 10},
        evolved=evolved,
    )
    _add(db, genes={**_blob()["genes"], "hue": 200, "pattern": 3.333}, evolved=evolved)
    pairing.pair_blobs(_step(db))
    children = _children(db)
    assert children
    for child in children:
        assert "regen" in child["evolved"]
        numbers = [*child["base"].values(), *child["hidden"].values()]
        numbers += child["evolved"].values()
        numbers += [
            value for value in child["genes"].values() if not isinstance(value, str)
        ]
        assert all(value == round(value, 2) for value in numbers)
        assert 0 <= child["genes"]["hue"] < 360
        assert all(isinstance(child["genes"][key], int) for key in ("eyes", "legs"))


def test_an_angle_that_rounds_up_to_the_full_wheel_goes_back_to_zero():
    """A hue of 359.999 is stored as 0, never as 360."""
    inherited = {
        "genes": {**_blob()["genes"], "hue": 359.999, "shape": "mound"},
        "base": {"strength": 10.006, "speed": 10, "health": 10, "stamina": 10},
        "evolved": {},
        "hidden": {"luck": 5, "talent": 5, "fertility": 5},
        "mutations": ["strength"],
        "generation": 4,
        "parents": [1, 2],
        "rank": "rookie",
    }
    child = pairing.make_child(inherited, "world-1", NOW, _config(), random.Random(1))
    assert child["genes"]["hue"] == 0
    assert child["genes"]["shape"] == "mound"
    assert child["base"]["strength"] == 10.01
    assert (child["mutations"], child["generation"]) == (["strength"], 4)


def test_a_child_can_take_after_a_grandparent(db):
    """The parents' own parents are read, living or dead, and passed to `inherit`."""
    _world(db)
    strong = {"strength": 50, "speed": 50, "health": 50, "stamina": 50}
    old = [_add(db, base=strong, alive=False, location=None) for _ in range(4)]
    _add(db, parents=old[:2], generation=1)
    _add(db, parents=old[2:], generation=1)
    config = _config(odds=THROWBACK, grandparent_chance=1.0)
    pairing.pair_blobs(_step(db, config))
    children = _children(db)
    assert len(children) == 3
    for child in children:
        assert child["base"] == strong
        assert child["generation"] == 2


def test_a_grandparent_of_both_parents_is_read_once(db):
    """Two siblings share their parents, who are passed on once each."""
    _world(db)
    old = [_add(db, alive=False, location=None) for _ in range(2)]
    first = _blob(_id=10, parents=old)
    second = _blob(_id=11, parents=old)
    found = pairing.grandparents_of(_step(db), (first, second))
    assert [blob["_id"] for blob in found] == old


# What a pairing stores.


def test_a_pairing_marks_both_parents_and_tells_of_each_child(db):
    """Both parents have bred now, and each child is one `born` event."""
    _world(db)
    parents = [_add(db), _add(db)]
    pairing.pair_blobs(_step(db))
    children = [child["_id"] for child in _children(db)]
    assert len(children) == 3
    assert [_parent(db, blob_id) for blob_id in parents] == [(1, NOW), (1, NOW)]
    assert _events(db) == [
        *[("born", [child, *parents], None) for child in children],
        ("achievement", [], "new_generation"),
    ]


def test_a_birth_earns_its_achievements(db):
    """A first child of generation 1 pays the world, and a later one does not."""
    _world(db)
    db.worlds.update_one({"_id": "world-1"}, {"$set": {"deity_points": 1}})
    _add(db)
    _add(db)
    pairing.pair_blobs(_step(db, _config(max_children=1)))
    world = db.worlds.find_one({"_id": "world-1"})
    assert [(e["key"], e["item"]) for e in world["achievements"]] == [
        ("new_generation", 1)
    ]
    assert world["deity_points"] == 1 + 1
    for blob in db.blobs.find({"origin": {"$ne": "born"}}):
        db.blobs.update_one({"_id": blob["_id"]}, {"$set": {"last_bred_at": None}})
    pairing.pair_blobs(_step(db, _config(max_children=1), seed=2))
    assert len(_children(db)) == 2
    world = db.worlds.find_one({"_id": "world-1"})
    earned = [e["key"] for e in world["achievements"]]
    assert earned.count("new_generation") == 1


def test_the_child_that_fills_the_meadow_earns_meadow_full(db):
    """Two parents and one child fill a Meadow with room for three."""
    _world(db, capacity=3)
    _add(db)
    _add(db)
    pairing.pair_blobs(_step(db))
    world = db.worlds.find_one({"_id": "world-1"})
    assert {e["key"] for e in world["achievements"]} == {
        "new_generation",
        "meadow_full",
    }


def test_a_pairing_with_no_children_changes_nothing(db):
    """When every child roll fails the two have not bred: no count, no rest, no news."""
    _world(db)
    parents = [_add(db), _add(db)]
    pairing.pair_blobs(_step(db, _config(child_chance=0.0)))
    assert db.blobs.count_documents({}) == 2
    assert [_parent(db, blob_id) for blob_id in parents] == [(0, None), (0, None)]
    assert db.worlds.find_one({"_id": "world-1"})["generation"] == 0
    assert _events(db) == []


def test_a_blob_whose_pairing_gave_no_children_can_still_pair_in_that_step(db):
    """Only a pairing with children uses up a blob's turn in a step.

    Two blobs with no Fertility have no children together, and each has
    children with the third. Whichever pair the shuffle takes first, one of
    the two has children with the third in the same step.
    """
    config = _config(child_chance=0.0, fertility_bonus=0.2)
    barren = {"luck": 5, "talent": 5, "fertility": 0}
    fertile = {"luck": 5, "talent": 5, "fertility": 10}
    barren_first = 0
    for seed in range(20):
        world_id = f"world-{seed + 10}"
        _world(db, capacity=20, world_id=world_id)
        first = _blob(_id=f"{seed}-a", world_id=world_id, hidden=barren)
        second = _blob(_id=f"{seed}-b", world_id=world_id, hidden=barren)
        third = _blob(_id=f"{seed}-c", world_id=world_id, hidden=fertile)
        db.blobs.insert_many([first, second, third])
        order = pairing.pairs_that_pair(
            [first, second, third], HOUR, config, random.Random(seed)
        )
        barren_first += order[0] == (first, second)
        pairing.pair_blobs(_step(db, config, seed=seed, world_id=world_id))
        children = _children(db, world_id)
        assert len(children) == 3
        assert third["_id"] in children[0]["parents"]
    assert barren_first


@pytest.mark.parametrize(
    "start, parent_generations, after",
    [(0, (0, 0), 1), (1, (0, 1), 2), (3, (0, 0), 3), (2, (1, 1), 2)],
)
def test_the_worlds_generation_is_the_highest_born(
    db, start, parent_generations, after
):
    """A child of a new generation raises it, and a child of an old one does not."""
    _world(db, generation=start)
    for generation in parent_generations:
        _add(db, generation=generation)
    pairing.pair_blobs(_step(db))
    assert {child["generation"] for child in _children(db)} == {
        max(parent_generations) + 1
    }
    assert db.worlds.find_one({"_id": "world-1"})["generation"] == after


# Capacity.


@pytest.mark.parametrize("capacity, born", [(2, 0), (3, 1), (4, 2), (5, 3), (9, 3)])
def test_no_child_is_born_past_the_meadows_capacity(db, capacity, born):
    """A pairing gives only as many children as there is room for."""
    _world(db, capacity=capacity)
    parents = [_add(db), _add(db)]
    pairing.pair_blobs(_step(db))
    assert len(_children(db)) == born
    bred = (1, NOW) if born else (0, None)
    assert [_parent(db, blob_id) for blob_id in parents] == [bred, bred]


def test_blobs_away_and_children_take_up_room_and_the_dead_do_not(db):
    """Every living blob counts against the capacity, wherever it is."""
    _world(db, capacity=5)
    _add(db)
    _add(db)
    _add(db, location="travelling")
    _add(db, life_stage="child", age=10)
    _add(db, alive=False, location=None)
    pairing.pair_blobs(_step(db))
    assert len(_children(db)) == 1


def test_several_pairings_in_one_step_share_the_room(db):
    """The second pair gets only the room the first pair's children left."""
    _world(db, capacity=8)
    for _ in range(4):
        _add(db)
    pairing.pair_blobs(_step(db))
    assert len(_children(db)) == 4
    assert db.blobs.count_documents({"alive": True}) == 8
    bred = [blob["times_bred"] for blob in db.blobs.find({"origin": "founder"})]
    assert bred == [1, 1, 1, 1]


# One pairing per blob in a step, and the same seed gives the same result.


def test_a_blob_has_children_at_most_once_in_a_step(db):
    """Of three blobs that all win their rolls, one pair breeds and one is left."""
    _world(db, capacity=20)
    for _ in range(3):
        _add(db)
    pairing.pair_blobs(_step(db))
    bred = sorted(blob["times_bred"] for blob in db.blobs.find({"origin": "founder"}))
    assert bred == [0, 1, 1]
    families = {tuple(child["parents"]) for child in _children(db)}
    assert len(families) == 1
    assert len(_children(db)) == 3


def test_the_pair_that_breeds_is_not_always_the_oldest_blobs(db):
    """The pairs are shuffled, so over many seeds each of three blobs is left out."""
    left_out = set()
    for seed in range(20):
        world_id = f"world-{seed + 10}"
        _world(db, capacity=20, world_id=world_id)
        ids = [_add(db, world_id=world_id) for _ in range(3)]
        pairing.pair_blobs(_step(db, seed=seed, world_id=world_id))
        idle = [blob_id for blob_id in ids if _parent(db, blob_id) == (0, None)]
        assert len(idle) == 1
        left_out.add(ids.index(idle[0]))
    assert left_out == {0, 1, 2}


def test_the_lower_id_comes_first_in_parents_and_in_the_news(db):
    """Parents are stored in the order of their ids, however the blobs were stored."""
    for seed in range(10):
        world_id = f"world-{seed + 10}"
        _world(db, capacity=20, world_id=world_id)
        for number in (4, 2, 3, 1):
            _add(db, _id=f"{seed}-{number}", world_id=world_id)
        pairing.pair_blobs(_step(db, seed=seed, world_id=world_id))
        children = _children(db, world_id)
        assert len(children) == 6
        for child in children:
            assert child["parents"] == sorted(child["parents"])
        for _, blob_ids, _ in _events(db, world_id):
            assert blob_ids[1:] == sorted(blob_ids[1:])


def test_one_seed_gives_the_same_children(db):
    """Two worlds with one seed have the same children, and another seed differs."""

    def play(world_id, seed):
        _world(db, world_id=world_id)
        low = {"strength": 5, "speed": 6, "health": 7, "stamina": 8}
        _add(db, world_id=world_id, base=low)
        _add(db, world_id=world_id, genes={**_blob()["genes"], "hue": 300})
        config = _config(rate=0.5, child_chance=0.6)
        for _ in range(4):
            pairing.pair_blobs(_step(db, config, seed=seed, world_id=world_id))
        return [
            (child["name"], child["genes"], child["base"], child["hidden"])
            for child in _children(db, world_id)
        ]

    first, second, other = play("a", 4), play("b", 4), play("c", 5)
    assert first and first == second
    assert first != other


# Crash safety.


def test_a_crash_before_the_news_leaves_the_litter_whole(db, monkeypatch):
    """The state is written before the news, so a crash there loses only events."""

    def crash(*_args):
        raise RuntimeError("the engine stopped")

    _world(db)
    parents = [_add(db), _add(db)]
    monkeypatch.setattr(pairing, "add_event", crash)
    with pytest.raises(RuntimeError):
        pairing.pair_blobs(_step(db))
    monkeypatch.undo()
    assert len(_children(db)) == 3
    assert [_parent(db, blob_id) for blob_id in parents] == [(1, NOW), (1, NOW)]
    assert db.worlds.find_one({"_id": "world-1"})["generation"] == 1

    pairing.pair_blobs(_step(db))
    assert len(_children(db)) == 3
    assert _events(db) == []


def test_a_crash_before_the_children_never_gives_a_pair_children_twice(db, monkeypatch):
    """The parents are written first, so the next step finds them resting."""

    def crash(*_args, **_kwargs):
        raise RuntimeError("the engine stopped")

    _world(db)
    parents = [_add(db), _add(db)]
    monkeypatch.setattr(pairing, "make_child", crash)
    with pytest.raises(RuntimeError):
        pairing.pair_blobs(_step(db))
    monkeypatch.undo()
    assert [_parent(db, blob_id) for blob_id in parents] == [(0, None), (0, None)]

    blobs = db.blobs
    monkeypatch.setattr(blobs, "insert_many", crash)
    with pytest.raises(RuntimeError):
        pairing.pair_blobs(_step(db))
    monkeypatch.undo()
    assert [_parent(db, blob_id) for blob_id in parents] == [(1, NOW), (1, NOW)]
    pairing.pair_blobs(_step(db))
    assert not _children(db)


# The engine.


def test_the_engine_loads_pairing_after_friends():
    """The module is a named feature, and its step has the planned order."""
    assert "engine.pairing" in FEATURES
    load_features()
    orders = {step.name: step.order for step in REGISTRY.steps()}
    assert orders["make_friends"] == 30
    assert orders["pair_blobs"] == 40
    assert orders["end_empty_world"] == 90


def test_a_world_left_running_has_children_and_outlives_its_founders(db):
    """The real loop: founders pair, their children grow up, and the world goes on.

    At 3600 times real speed one real second is one game hour and one step.
    The world runs for nine game days, past the death of every founder. It
    is never over capacity, and every child has one `born` event.
    """
    load_features()
    stored = {
        "time": {"speed": HOUR, "away_cap_seconds": 30 * DAY},
        "breeding": {"pair_chance_per_hour": 1},
    }
    db.config.insert_one({"_id": "config", **stored})
    user_id = db.users.insert_one({"last_seen_at": NOW}).inserted_id
    action = {"_id": ObjectId(), "user_id": user_id, "type": "create_world"}
    world_id = create_world(ActionContext(db, action, None, NOW, DEFAULT_CONFIG), 5)
    capacity = db.worlds.find_one({"_id": world_id})["capacity"]

    for hours in range(24, 9 * 24 + 1, 24):
        db.users.update_one({"_id": user_id}, {"$set": {"last_seen_at": NOW}})
        loop.run_tick(db, NOW + timedelta(seconds=hours))
        living = db.blobs.count_documents({"world_id": world_id, "alive": True})
        assert 0 < living <= capacity

    world = db.worlds.find_one({"_id": world_id})
    children = _children(db, world_id)
    founders = list(db.blobs.find({"world_id": world_id, "origin": "founder"}))
    assert all(not blob["alive"] for blob in founders)
    assert world["status"] == "active"
    assert world["generation"] == max(child["generation"] for child in children) >= 2
    born = [ids for kind, ids, _ in _events(db, world_id) if kind == "born"]
    assert [ids[0] for ids in born] == [child["_id"] for child in children]
    for child, ids in zip(children, born):
        assert ids[1:] == child["parents"]
        assert len(child["parents"]) == 2


# Matchmake.


def _match(db, first, second, points=5, **world):
    """Ask for a Matchmake of two blobs in a world with `points` deity points."""
    fields = {"deity_points": points, "seed": 7, "step": 3, **world}
    db.worlds.update_one({"_id": "world-1"}, {"$set": fields})
    action = {
        "_id": ObjectId(),
        "type": "matchmake",
        "payload": {"blob_a": first, "blob_b": second},
    }
    stored = db.worlds.find_one({"_id": "world-1"})
    ctx = ActionContext(db, action, stored, NOW, _config())
    return pairing.matchmake(ctx)


def _points(db):
    return db.worlds.find_one({"_id": "world-1"})["deity_points"]


def test_a_matchmake_gives_children_and_takes_the_points(db):
    """The two have children at once, each has bred, and the price is paid."""
    _world(db)
    parents = sorted([_add(db), _add(db)])
    _match(db, parents[1], parents[0])
    children = _children(db)
    assert len(children) == 3
    assert all(child["parents"] == parents for child in children)
    assert [_parent(db, blob_id) for blob_id in parents] == [(1, NOW), (1, NOW)]
    # 5 points, less the price, plus what the births earned.
    world = db.worlds.find_one({"_id": "world-1"})
    earned = {entry["key"]: entry["points"] for entry in world["achievements"]}
    assert earned["new_generation"] == 1
    price = DEFAULT_CONFIG["deity"]["costs"]["matchmake"]
    assert _points(db) == 5 - price + sum(earned.values())
    kinds = [kind for kind, _, _ in _events(db)]
    assert kinds[:3] == ["born", "born", "born"]
    assert set(kinds[3:]) == {"achievement"}


def test_a_matchmake_skips_the_rest_between_breedings(db):
    """Two blobs that bred a moment ago can be matched, though not pair alone."""
    _world(db)
    first = _add(db, times_bred=1, last_bred_at=NOW)
    second = _add(db, times_bred=1, last_bred_at=NOW)
    pairing.pair_blobs(_step(db))
    assert not _children(db)
    _match(db, first, second)
    assert len(_children(db)) == 3
    assert _parent(db, first) == (2, NOW)


def test_a_matchmake_always_gives_a_child(db):
    """Even when every child roll fails, the points buy one child."""
    _world(db)
    first, second = _add(db), _add(db)
    db.worlds.update_one(
        {"_id": "world-1"}, {"$set": {"deity_points": 5, "seed": 7, "step": 3}}
    )
    action = {"_id": ObjectId(), "payload": {"blob_a": first, "blob_b": second}}
    world = db.worlds.find_one({"_id": "world-1"})
    config = _config(child_chance=0.0)
    pairing.matchmake(ActionContext(db, action, world, NOW, config))
    assert len(_children(db)) == 1
    assert _parent(db, first) == (1, NOW)
    price = DEFAULT_CONFIG["deity"]["costs"]["matchmake"]
    earned = db.worlds.find_one({"_id": "world-1"})["achievements"]
    assert _points(db) == 5 - price + sum(entry["points"] for entry in earned)


def test_a_matchmake_never_fills_the_meadow_past_its_room(db):
    """With room for one more, one child is born."""
    _world(db, capacity=3)
    first, second = _add(db), _add(db)
    _match(db, first, second)
    assert len(_children(db)) == 1


def test_the_same_matchmake_action_gives_the_same_children(db):
    """The rolls are seeded by the world and the action, not by the clock."""
    names = []
    for world_id in ("world-1", "world-2"):
        _world(db, world_id=world_id)
        first = _add(db, world_id=world_id)
        second = _add(db, world_id=world_id)
        db.worlds.update_one(
            {"_id": world_id}, {"$set": {"deity_points": 5, "seed": 7, "step": 3}}
        )
        action = {"_id": "same", "payload": {"blob_a": first, "blob_b": second}}
        world = db.worlds.find_one({"_id": world_id})
        pairing.matchmake(ActionContext(db, action, world, NOW, _config()))
        names.append([child["name"] for child in _children(db, world_id)])
    assert names[0] == names[1] and names[0]


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"life_stage": "child"}, pairing.NOT_ABLE),
        ({"life_stage": "elder"}, pairing.NOT_ABLE),
        ({"location": "travelling"}, pairing.NOT_ABLE),
        ({"alive": False}, pairing.NOT_ABLE),
        ({"times_bred": 3}, pairing.NOT_ABLE),
        ({"world_id": "world-2"}, NO_BLOB_FOUND),
    ],
)
def test_a_matchmake_is_refused_for_a_blob_that_cannot_breed(db, changes, reason):
    """Either blob failing a rule refuses it, and nothing is paid or born."""
    _world(db)
    first, second = _add(db), _add(db, **changes)
    for pair in ((first, second), (second, first)):
        with pytest.raises(Rejected) as refused:
            _match(db, *pair)
        assert refused.value.reason == reason
    assert _points(db) == 5
    assert not _children(db)
    assert _parent(db, first) == (0, None)


def test_a_matchmake_is_refused_in_a_full_meadow_or_without_points(db):
    """A full Meadow or too few points refuses it, and nothing changes."""
    _world(db, capacity=2)
    first, second = _add(db), _add(db)
    with pytest.raises(Rejected) as refused:
        _match(db, first, second)
    assert refused.value.reason == pairing.MEADOW_FULL
    db.worlds.update_one({"_id": "world-1"}, {"$set": {"capacity": 8}})
    with pytest.raises(Rejected) as refused:
        _match(db, first, second, points=1)
    assert refused.value.reason == TOO_FEW_POINTS
    assert not _children(db) and _points(db) == 1
    assert _parent(db, first) == (0, None)


@pytest.mark.parametrize("payload", [{}, {"blob_a": 1}, {"blob_a": 1, "blob_b": 1}])
def test_a_matchmake_needs_two_different_blobs(db, payload):
    """A missing blob, or the same blob twice, is not understood."""
    _world(db)
    db.worlds.update_one({"_id": "world-1"}, {"$set": {"deity_points": 5}})
    world = db.worlds.find_one({"_id": "world-1"})
    action = {"_id": ObjectId(), "payload": payload}
    with pytest.raises(Rejected) as refused:
        pairing.matchmake(ActionContext(db, action, world, NOW, _config()))
    assert refused.value.reason == NOT_UNDERSTOOD
    assert _points(db) == 5


def test_matchmake_is_a_registered_action():
    """The queue hands a matchmake action to this handler."""
    load_features(FEATURES)
    assert REGISTRY.handlers["matchmake"] is pairing.matchmake


def test_each_child_draws_its_own_life_and_keeps_its_other_rolls(db, monkeypatch):
    """A child's `life` comes from its own generator, so what it inherits is unchanged."""

    def children(draw):
        db.blobs.delete_many({})
        db.worlds.delete_many({})
        _world(db)
        _add(db)
        _add(db)
        if not draw:
            monkeypatch.setattr(pairing, "draw_life", lambda _config, _rng: None)
        pairing.pair_blobs(_step(db))
        monkeypatch.undo()
        return _children(db)

    drawn = children(draw=True)
    plain = children(draw=False)
    assert len(drawn) == len(plain) > 1
    lives = [tuple(child["life"].values()) for child in drawn]
    assert len(set(lives)) == len(lives)
    for child, usual in zip(drawn, plain):
        for key in ("name", "genes", "base", "hidden", "mutations"):
            assert child[key] == usual[key]
        assert child["life_stage"] == "child"


def test_a_matchmake_child_draws_its_own_life_and_keeps_its_other_rolls(
    db, monkeypatch
):
    """A Matchmake child's `life` comes from its own generator too."""

    def children(draw):
        db.blobs.delete_many({})
        db.worlds.delete_many({})
        db.events.delete_many({})
        _world(db)
        first, second = _add(db), _add(db)
        db.worlds.update_one(
            {"_id": "world-1"}, {"$set": {"deity_points": 5, "seed": 7, "step": 3}}
        )
        if not draw:
            monkeypatch.setattr(pairing, "draw_life", lambda _config, _rng: None)
        action = {"_id": "same", "payload": {"blob_a": first, "blob_b": second}}
        world = db.worlds.find_one({"_id": "world-1"})
        pairing.matchmake(ActionContext(db, action, world, NOW, _config()))
        monkeypatch.undo()
        return _children(db)

    drawn = children(draw=True)
    plain = children(draw=False)
    assert len(drawn) == len(plain) > 0
    usual = {"child_seconds": 100, "adult_seconds": 300, "elder_seconds": 100}
    assert all(child["life"] != usual for child in drawn)
    assert all(child["life"] == usual for child in plain)
    again = children(draw=True)
    assert [child["life"] for child in again] == [child["life"] for child in drawn]
    for child, other in zip(drawn, plain):
        for key in ("name", "genes", "base", "hidden", "mutations"):
            assert child[key] == other[key]
