"""Tests for friendships growing through five tiers, fading, and ending on a death."""

import itertools
import random
from datetime import datetime, timedelta

import pytest
from bson import ObjectId
from test_ageing import _add, _events, _friend
from test_ageing import _config as _short_life

from engine import ageing, friends, loop
from engine.actions import ActionContext
from engine.clock import StepContext, advance_world
from engine.config import DEFAULT_CONFIG, load_config
from engine.create_world import create_world
from engine.features import FEATURES, load_features
from engine.registry import REGISTRY, Registry

NOW = datetime(2026, 12, 12, 12, 0, 0)
HOUR = 3600
DAY = 24 * HOUR


def _config(chance=1.0, speed=1):
    """The short life tests/test_ageing.py uses, with the given meeting rate.

    The rest of `friends` is the default: 1 strength a meeting, 0.05 faded an
    hour apart, and tiers that start at 3, 9, 16 and 24.
    """
    config = _short_life(speed)
    config["friends"]["meet_chance_per_hour"] = chance
    return config


def _link(db, first, second, strength=3.0, tier="acquaintances"):
    """Store a friendship on both blobs, as the engine leaves it."""
    for blob_id, other in ((first, second), (second, first)):
        db.blobs.update_one(
            {"_id": blob_id}, {"$push": {"friends": _friend(other, strength, tier)}}
        )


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
    [(HOUR, 0.25), (HOUR / 2, 0.125), (2 * HOUR, 0.5), (8 * HOUR, 1.0), (0, 0.0)],
)
def test_the_chance_for_a_step_is_the_rate_times_its_hours(game_seconds, chance):
    """One game hour gives the config rate, other lengths their share, 1 at most."""
    config = _config(chance=0.25)
    assert friends.meet_chance(game_seconds, config) == pytest.approx(chance)


@pytest.mark.parametrize(
    "rate, chance", [(0, 0.0), (1, 1.0), (-0.5, 0.0), (1.5, 1.0), (0.3, 0.3)]
)
def test_a_rate_outside_zero_to_one_is_held_inside_it(rate, chance):
    """A chance is a number from 0 to 1, whatever the config holds."""
    config = _config(chance=rate)
    assert friends.meet_chance(HOUR, config) == pytest.approx(chance)


@pytest.mark.parametrize(
    "strength, tier",
    [
        (0, "strangers"),
        (2.99, "strangers"),
        (3, "acquaintances"),
        (8.99, "acquaintances"),
        (9, "friends"),
        (15.99, "friends"),
        (16, "close_friends"),
        (23.99, "close_friends"),
        (24, "best_friends"),
        (500, "best_friends"),
    ],
)
def test_a_tier_starts_at_exactly_its_strength(strength, tier):
    """The tier is the highest one whose start the strength has reached."""
    assert friends.tier_for(strength, _config()) == tier


def test_the_default_tiers_and_bonuses_are_the_agreed_ones():
    """The starting values settled for #115, each bonus above the one before."""
    group = DEFAULT_CONFIG["friends"]
    assert group["meet_chance_per_hour"] == 0.25
    assert group["strength_per_meeting"] == 1
    assert group["fade_per_hour"] == 0.05
    assert group["tier_starts"] == {
        "acquaintances": 3,
        "friends": 9,
        "close_friends": 16,
        "best_friends": 24,
    }
    assert [group["tier_pairing"][tier] for tier in friends.TIERS] == [
        1.0,
        1.25,
        1.5,
        2.0,
        2.5,
    ]


@pytest.mark.parametrize(
    "strength, tier, grown",
    [
        (0.0, "strangers", (1.0, "strangers")),
        (2.0, "strangers", (3.0, "acquaintances")),
        (8.0, "acquaintances", (9.0, "friends")),
        (15.5, "friends", (16.5, "close_friends")),
        (23.0, "close_friends", (24.0, "best_friends")),
        (40.0, "best_friends", (41.0, "best_friends")),
    ],
)
def test_a_meeting_adds_the_gain_and_reaches_the_tier_it_earns(strength, tier, grown):
    """Strength rises by `strength_per_meeting`, and the tier follows it up."""
    assert friends.grown(strength, tier, _config()) == grown


def test_growing_never_lowers_a_tier():
    """A pair kept at a tier above its strength stays there when it grows."""
    assert friends.grown(4.0, "friends", _config()) == (5.0, "friends")


@pytest.mark.parametrize(
    "strength, tier, game_seconds, faded",
    [
        (12.0, "friends", HOUR, 11.95),
        (12.0, "friends", 10 * HOUR, 11.5),
        (12.0, "friends", 30 * DAY, 9.0),
        (9.0, "friends", HOUR, 9.0),
        (2.0, "strangers", 10 * HOUR, 1.5),
        (2.0, "strangers", 30 * DAY, 0.0),
        (30.0, "best_friends", 30 * DAY, 24.0),
        (12.0, "friends", 0, 12.0),
    ],
)
def test_fading_stops_at_the_start_of_the_tier(strength, tier, game_seconds, faded):
    """Time apart costs `fade_per_hour`, but never takes a pair below its tier."""
    assert friends.faded(strength, tier, game_seconds, _config()) == (
        pytest.approx(faded),
        tier,
    )


def test_fading_never_raises_a_strength_below_the_start_of_its_tier():
    """After tier starts are raised in the config, time apart lifts nobody."""
    assert friends.faded(5.0, "friends", HOUR, _config()) == (5.0, "friends")


def test_a_negative_fade_rate_fades_nothing():
    """Time apart never adds strength, whatever the config holds."""
    config = _config()
    config["friends"]["fade_per_hour"] = -1
    assert friends.faded(12.0, "friends", HOUR, config) == (12.0, "friends")


def test_a_negative_gain_gains_nothing():
    """Time together never costs strength, whatever the config holds."""
    config = _config()
    config["friends"]["strength_per_meeting"] = -1
    assert friends.grown(5.0, "acquaintances", config) == (5.0, "acquaintances")


def test_every_pair_meets_at_a_chance_of_one():
    """Three blobs make three pairs, each listed once with the lower id first."""
    assert friends.meetings([1, 2, 3], 1.0, random.Random(1)) == [
        (1, 2),
        (1, 3),
        (2, 3),
    ]


def test_no_pair_meets_at_a_chance_of_zero():
    """A chance of 0 never brings two blobs together."""
    assert not friends.meetings([1, 2, 3], 0.0, random.Random(1))


def test_the_same_seed_gives_the_same_meetings():
    """The rolls come only from the generator passed in, in a fixed order."""
    ids = list(range(8))
    first = friends.meetings(ids, 0.5, random.Random(7))
    second = friends.meetings(ids, 0.5, random.Random(7))
    other = friends.meetings(ids, 0.5, random.Random(8))
    assert first == second
    assert 0 < len(first) < 28
    assert first != other


def test_a_pair_always_at_home_reaches_each_tier_on_the_planned_day():
    """The tuning target: tiers after about 0.5, 1.5, 2.7 and 4 game days.

    One pair is played hour by hour at the default rate for 7 game days,
    over many seeds. Six meetings a day make the tiers start, on average,
    after 12, 36, 64 and 96 game hours together.
    """
    config = DEFAULT_CONFIG
    chance = friends.meet_chance(HOUR, config)
    reached = {tier: [] for tier in friends.TIERS[1:]}
    for seed in range(400):
        rng = random.Random(seed)
        strength, tier = 0.0, "strangers"
        for hour in range(1, 7 * 24 + 1):
            if not friends.meetings([1, 2], chance, rng):
                continue
            before = tier
            strength, tier = friends.grown(strength, tier, config)
            if tier != before:
                reached[tier].append(hour)
    for tier, hours in zip(friends.TIERS[1:], (12, 36, 64, 96)):
        assert len(reached[tier]) >= 396
        assert sum(reached[tier]) / len(reached[tier]) == pytest.approx(hours, abs=3)


# The tick step, against the database.


def test_a_first_meeting_is_stored_on_both_blobs_without_news(db):
    """Each holds an entry for the other at strength 1, still Strangers."""
    first = _add(db)
    second = _add(db)
    friends.make_friends(_step(db))
    assert _friends(db, first) == [_friend(second, 1.0, "strangers")]
    assert _friends(db, second) == [_friend(first, 1.0, "strangers")]
    assert isinstance(_friends(db, first)[0]["strength"], float)
    assert _events(db) == []


def test_reaching_acquaintances_is_one_befriended_event(db):
    """The pair's third meeting names both blobs once, lower id first."""
    first = _add(db)
    second = _add(db)
    _link(db, first, second, 2.0, "strangers")
    friends.make_friends(_step(db))
    assert _friends(db, first) == [_friend(second, 3.0, "acquaintances")]
    assert _friends(db, second) == [_friend(first, 3.0, "acquaintances")]
    assert _events(db) == [("befriended", [first, second], None)]


@pytest.mark.parametrize(
    "strength, before, after",
    [
        (8.0, "acquaintances", "friends"),
        (15.0, "friends", "close_friends"),
        (23.0, "close_friends", "best_friends"),
    ],
)
def test_reaching_a_higher_tier_is_one_friendship_grew_event(
    db, strength, before, after
):
    """The event's detail is the tier the pair reached."""
    first = _add(db)
    second = _add(db)
    _link(db, first, second, strength, before)
    friends.make_friends(_step(db))
    assert _friends(db, first) == [_friend(second, strength + 1, after)]
    assert _friends(db, second) == [_friend(first, strength + 1, after)]
    assert _events(db) == [("friendship_grew", [first, second], after)]


@pytest.mark.parametrize(
    "strength, tier",
    [(0.5, "strangers"), (4.0, "acquaintances"), (30.0, "best_friends")],
)
def test_growing_inside_a_tier_is_not_news(db, strength, tier):
    """Strength rises on both blobs and no event is added."""
    first = _add(db)
    second = _add(db)
    _link(db, first, second, strength, tier)
    friends.make_friends(_step(db))
    assert _friends(db, first) == [_friend(second, strength + 1, tier)]
    assert _friends(db, second) == [_friend(first, strength + 1, tier)]
    assert _events(db) == []


def test_a_gain_that_passes_two_tiers_is_news_for_each(db):
    """With a large gain a pair can pass a tier, and every tier reached is told."""
    config = _config()
    config["friends"]["strength_per_meeting"] = 10
    first = _add(db)
    second = _add(db)
    friends.make_friends(_step(db, config=config))
    assert _friends(db, first) == [_friend(second, 10.0, "friends")]
    assert _events(db) == [
        ("befriended", [first, second], None),
        ("friendship_grew", [first, second], "friends"),
    ]


def test_only_the_friends_list_of_a_blob_changes(db):
    """A meeting writes nothing but `friends`."""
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
def test_a_blob_that_is_not_at_home_in_this_world_meets_nobody(db, changes):
    """A blob away, dead or in another world is left exactly as it was."""
    at_home = _add(db)
    outsider = _add(db, **changes)
    before = db.blobs.find_one({"_id": outsider})
    friends.make_friends(_step(db))
    assert db.blobs.find_one({"_id": outsider}) == before
    assert _friends(db, at_home) == []
    assert _events(db) == []


def test_a_child_and_an_elder_at_home_grow_closer(db):
    """Every life stage makes friends."""
    child = _add(db, age=10, life_stage="child")
    elder = _add(db, age=450, life_stage="elder")
    friends.make_friends(_step(db))
    assert _friends(db, child) == [_friend(elder, 1.0, "strangers")]
    assert _friends(db, elder) == [_friend(child, 1.0, "strangers")]


@pytest.mark.parametrize(
    "locations",
    [("home", "travelling"), ("resting", "home"), ("travelling", "resting")],
)
def test_a_friendship_fades_while_the_two_are_apart(db, locations):
    """One away or both away: strength falls on both blobs, with no news."""
    first = _add(db, location=locations[0])
    second = _add(db, location=locations[1])
    _link(db, first, second, 12.0, "friends")
    friends.make_friends(_step(db, game_seconds=10 * HOUR))
    assert _friends(db, first) == [_friend(second, 11.5, "friends")]
    assert _friends(db, second) == [_friend(first, 11.5, "friends")]
    assert _events(db) == []


def test_fading_never_takes_a_pair_below_its_tier(db):
    """A long time apart stops at the start of the tier, and the tier stays."""
    at_home = _add(db)
    away = _add(db, location="travelling")
    _link(db, at_home, away, 9.2, "friends")
    for _ in range(20):
        friends.make_friends(_step(db))
    assert _friends(db, at_home) == [_friend(away, 9.0, "friends")]
    assert _friends(db, away) == [_friend(at_home, 9.0, "friends")]
    assert _events(db) == []


def test_two_blobs_apart_that_never_met_get_no_entry(db):
    """Only a meeting makes an entry. Time apart makes none."""
    at_home = _add(db)
    away = _add(db, location="travelling")
    friends.make_friends(_step(db))
    assert (_friends(db, at_home), _friends(db, away)) == ([], [])


def test_a_pair_at_home_that_does_not_meet_neither_grows_nor_fades(db):
    """With the rate at 0 the step changes nothing and adds no news."""
    first = _add(db)
    second = _add(db)
    _link(db, first, second, 12.0, "friends")
    friends.make_friends(_step(db, config=_config(chance=0)))
    assert _friends(db, first) == [_friend(second, 12.0, "friends")]
    assert _friends(db, second) == [_friend(first, 12.0, "friends")]
    assert _events(db) == []


def test_a_step_that_covers_no_game_time_changes_nothing(db):
    """Even at a rate of 1, no time means no meeting and no fading."""
    first = _add(db)
    second = _add(db)
    away = _add(db, location="travelling")
    _link(db, first, away, 12.0, "friends")
    friends.make_friends(_step(db, game_seconds=0, config=_config(chance=1)))
    assert _friends(db, first) == [_friend(away, 12.0, "friends")]
    assert _friends(db, second) == []
    assert _events(db) == []


def test_a_friend_coming_home_grows_again_from_where_it_faded_to(db):
    """Fading undoes progress, and the next meeting builds on what is left."""
    first = _add(db)
    second = _add(db, location="travelling")
    _link(db, first, second, 12.0, "friends")
    friends.make_friends(_step(db, game_seconds=10 * HOUR))
    db.blobs.update_one({"_id": second}, {"$set": {"location": "home"}})
    friends.make_friends(_step(db))
    assert _friends(db, first) == [_friend(second, 12.5, "friends")]
    assert _friends(db, second) == [_friend(first, 12.5, "friends")]


def test_both_blobs_always_hold_the_same_strength_and_tier(db):
    """After many seeded steps with blobs coming and going, the sides agree."""
    ids = [_add(db) for _ in range(5)]
    config = _config(chance=0.5)
    for seed in range(60):
        away = ids[seed % 5]
        db.blobs.update_many({}, {"$set": {"location": "home"}})
        db.blobs.update_one({"_id": away}, {"$set": {"location": "travelling"}})
        friends.make_friends(_step(db, config=config, seed=seed))
    tiers = set()
    for first, second in itertools.combinations(ids, 2):
        mine = [entry for entry in _friends(db, first) if entry["blob_id"] == second]
        theirs = [entry for entry in _friends(db, second) if entry["blob_id"] == first]
        assert len(mine) == len(theirs) == 1
        assert (mine[0]["strength"], mine[0]["tier"]) == (
            theirs[0]["strength"],
            theirs[0]["tier"],
        )
        assert mine[0]["strength"] >= friends.tier_start(mine[0]["tier"], config)
        tiers.add(mine[0]["tier"])
    assert len(tiers) > 1


def test_the_step_rolls_with_the_generator_it_is_given(db):
    """The same seeded generator gives the same meetings, another seed others."""

    def play(world_id, seed):
        ids = [_add(db, world_id=world_id) for _ in range(8)]
        ctx = _step(db, world_id, config=_config(chance=0.5), seed=seed)
        friends.make_friends(ctx)
        return [
            sorted(ids.index(entry["blob_id"]) for entry in _friends(db, blob_id))
            for blob_id in ids
        ]

    first, second, other = play("world-1", 3), play("world-2", 3), play("world-3", 4)
    assert first == second
    assert first != other
    assert 0 < sum(len(row) for row in first) < 56


def test_pairs_are_rolled_in_the_order_of_their_ids(db):
    """The rolls follow the ids, not the order the database returns the blobs in.

    Three blobs stored with their ids out of order must meet exactly as the
    same three taken in id order do, with the same seed.
    """
    ids = [ObjectId() for _ in range(3)]
    for blob_id in (ids[2], ids[0], ids[1]):
        _add(db, _id=blob_id)
    for seed in range(20):
        db.blobs.update_many({}, {"$set": {"friends": []}})
        friends.make_friends(_step(db, config=_config(chance=0.5), seed=seed))
        expected = friends.meetings(ids, 0.5, random.Random(seed))
        met = [
            (blob_id, entry["blob_id"])
            for blob_id in ids
            for entry in _friends(db, blob_id)
            if blob_id < entry["blob_id"]
        ]
        assert sorted(met) == expected


def test_a_stranger_entry_fades_to_nothing_and_stays_stored(db):
    """Two blobs that met once and are long apart keep their entry at 0."""
    at_home = _add(db)
    away = _add(db, location="travelling")
    _link(db, at_home, away, 0.3, "strangers")
    friends.make_friends(_step(db, game_seconds=10 * HOUR))
    assert _friends(db, at_home) == [_friend(away, 0.0, "strangers")]
    assert _friends(db, away) == [_friend(at_home, 0.0, "strangers")]
    assert _events(db) == []


def test_a_blob_whose_list_did_not_change_is_not_written(db, monkeypatch):
    """Only the two blobs that met are written, each once."""
    first = _add(db)
    second = _add(db)
    _add(db, location="travelling")
    update_one = db.blobs.update_one
    written = []

    def record(query, update):
        written.append(query["_id"])
        return update_one(query, update)

    monkeypatch.setattr(db.blobs, "update_one", record)
    friends.make_friends(_step(db))
    assert written == [first, second]
    friends.make_friends(_step(db, config=_config(chance=0)))
    assert written == [first, second]


# Crashes and repairs.


def test_a_new_tier_is_stored_before_it_is_news(db, monkeypatch):
    """A crash on the event leaves both lists written and never repeats the news."""
    first = _add(db)
    second = _add(db)
    _link(db, first, second, 2.0, "strangers")
    monkeypatch.setattr(friends, "add_event", _crash)
    with pytest.raises(RuntimeError):
        friends.make_friends(_step(db))
    monkeypatch.undo()
    assert _friends(db, first) == [_friend(second, 3.0, "acquaintances")]
    assert _friends(db, second) == [_friend(first, 3.0, "acquaintances")]
    friends.make_friends(_step(db))
    assert _friends(db, first) == [_friend(second, 4.0, "acquaintances")]
    assert _events(db) == []


def test_a_crash_between_the_two_list_writes_is_repaired_without_news(db, monkeypatch):
    """The next step gives both sides the higher strength and tier, silently."""
    first = _add(db)
    second = _add(db)
    _link(db, first, second, 2.0, "strangers")
    update_one = db.blobs.update_one

    def crash_on_the_second(query, update):
        if query["_id"] == second:
            raise RuntimeError("the engine stopped")
        return update_one(query, update)

    monkeypatch.setattr(db.blobs, "update_one", crash_on_the_second)
    with pytest.raises(RuntimeError):
        friends.make_friends(_step(db))
    monkeypatch.undo()
    assert _friends(db, first) == [_friend(second, 3.0, "acquaintances")]
    assert _friends(db, second) == [_friend(first, 2.0, "strangers")]
    assert _events(db) == []

    friends.make_friends(_step(db, config=_config(chance=0)))
    assert _friends(db, first) == [_friend(second, 3.0, "acquaintances")]
    assert _friends(db, second) == [_friend(first, 3.0, "acquaintances")]
    assert _events(db) == []


@pytest.mark.parametrize(
    "mine, theirs, both",
    [
        ((3.0, "acquaintances"), (5.0, "acquaintances"), (5.0, "acquaintances")),
        ((5.0, "acquaintances"), (3.0, "acquaintances"), (5.0, "acquaintances")),
        ((5.0, "acquaintances"), (4.0, "friends"), (5.0, "friends")),
        ((4.0, "friends"), (5.0, "acquaintances"), (5.0, "friends")),
    ],
)
def test_sides_that_disagree_get_the_higher_strength_and_tier(db, mine, theirs, both):
    """Whichever blob holds the higher strength or tier, both end with it."""
    first = _add(db)
    second = _add(db, friends=[_friend(first, *theirs)])
    db.blobs.update_one({"_id": first}, {"$set": {"friends": [_friend(second, *mine)]}})
    friends.make_friends(_step(db, config=_config(chance=0)))
    assert _friends(db, first) == [_friend(second, *both)]
    assert _friends(db, second) == [_friend(first, *both)]
    assert _events(db) == []


def test_a_crash_between_the_two_writes_of_a_fade_undoes_that_fade(db, monkeypatch):
    """The next step levels the pair up to the side that was not written."""
    at_home = _add(db)
    away = _add(db, location="travelling")
    _link(db, at_home, away, 12.0, "friends")
    update_one = db.blobs.update_one

    def crash_on_the_second(query, update):
        if query["_id"] == away:
            raise RuntimeError("the engine stopped")
        return update_one(query, update)

    monkeypatch.setattr(db.blobs, "update_one", crash_on_the_second)
    with pytest.raises(RuntimeError):
        friends.make_friends(_step(db))
    monkeypatch.undo()
    assert _friends(db, at_home) == [_friend(away, 11.95, "friends")]
    assert _friends(db, away) == [_friend(at_home, 12.0, "friends")]

    friends.make_friends(_step(db, game_seconds=0))
    assert _friends(db, at_home) == [_friend(away, 12.0, "friends")]
    assert _friends(db, away) == [_friend(at_home, 12.0, "friends")]
    assert _events(db) == []


@pytest.mark.parametrize("holder", [0, 1])
def test_an_entry_only_one_blob_holds_is_completed_without_news(db, holder):
    """The repair works whichever blob holds the entry."""
    ids = [_add(db), _add(db)]
    db.blobs.update_one(
        {"_id": ids[holder]},
        {"$set": {"friends": [_friend(ids[1 - holder], 12.0, "friends")]}},
    )
    friends.make_friends(_step(db, config=_config(chance=0)))
    assert _friends(db, ids[0]) == [_friend(ids[1], 12.0, "friends")]
    assert _friends(db, ids[1]) == [_friend(ids[0], 12.0, "friends")]
    assert _events(db) == []


def test_a_repaired_pair_that_meets_in_the_same_step_grows_once(db):
    """The repair comes first, so the meeting builds on the levelled strength."""
    first = _add(db)
    second = _add(db, friends=[_friend(first, 5.0, "acquaintances")])
    friends.make_friends(_step(db))
    assert _friends(db, first) == [_friend(second, 6.0, "acquaintances")]
    assert _friends(db, second) == [_friend(first, 6.0, "acquaintances")]
    assert _events(db) == []


def test_a_list_of_ids_from_before_tiers_becomes_acquaintances(db):
    """An old entry is a bare id: the pair had befriended, so no news again."""
    first = _add(db)
    second = _add(db)
    third = _add(db, friends=[first])
    db.blobs.update_one({"_id": first}, {"$set": {"friends": [second, third]}})
    db.blobs.update_one({"_id": second}, {"$set": {"friends": [first]}})
    friends.make_friends(_step(db, config=_config(chance=0)))
    assert _friends(db, first) == [_friend(second), _friend(third)]
    assert _friends(db, second) == [_friend(first)]
    assert _friends(db, third) == [_friend(first)]
    assert _events(db) == []


def test_an_old_id_only_one_blob_lists_is_converted_and_completed(db):
    """Both repairs together: the bare id becomes an entry on both blobs."""
    first = _add(db)
    second = _add(db, friends=[first])
    friends.make_friends(_step(db, config=_config(chance=0)))
    assert _friends(db, first) == [_friend(second)]
    assert _friends(db, second) == [_friend(first)]
    assert _events(db) == []


def test_a_list_that_mixes_old_ids_and_entries_is_converted(db):
    """A bare id next to an entry: the id is converted, the entry is kept."""
    first = _add(db)
    second = _add(db, friends=[first])
    third = _add(db, friends=[_friend(first, 12.0, "friends")])
    db.blobs.update_one(
        {"_id": first},
        {"$set": {"friends": [second, _friend(third, 12.0, "friends")]}},
    )
    friends.make_friends(_step(db, config=_config(chance=0)))
    assert _friends(db, first) == [_friend(second), _friend(third, 12.0, "friends")]
    assert _friends(db, second) == [_friend(first)]
    assert _friends(db, third) == [_friend(first, 12.0, "friends")]
    assert _events(db) == []


def test_a_one_sided_entry_for_a_dead_blob_is_not_completed(db):
    """An entry for a dead blob is dropped, and the dead blob gets none back.

    `friends` holds only living blobs of the same world (data contract), so
    a stale entry heals itself, with no news.
    """
    dead = _add(db, alive=False, location=None)
    living = _add(db, friends=[_friend(dead, 12.0, "friends")])
    friends.make_friends(_step(db, config=_config(chance=0)))
    assert _friends(db, dead) == []
    assert _friends(db, living) == []
    assert _events(db) == []


def test_an_entry_for_a_blob_of_another_world_is_dropped(db):
    """A friendship never crosses worlds, so such an entry heals the same way."""
    elsewhere = _add(db, world_id="world-2")
    friend = _add(db)
    living = _add(db, friends=[elsewhere, _friend(friend, 12.0, "friends")])
    db.blobs.update_one(
        {"_id": friend}, {"$set": {"friends": [_friend(living, 12.0, "friends")]}}
    )
    friends.make_friends(_step(db, config=_config(chance=0)))
    assert _friends(db, living) == [_friend(friend, 12.0, "friends")]
    assert _friends(db, elsewhere) == []
    assert _events(db) == []


@pytest.mark.parametrize("repaired_first", [False, True])
def test_a_blob_with_a_stale_entry_dies_with_no_news_for_the_dead_one(
    db, repaired_first
):
    """Its living friend gets a friendship_ended. The blob long dead gets none.

    Ageing runs before the friends step, so this holds whether or not the
    repair has dropped the stale entry yet.
    """
    config = _config(chance=0)
    dead = _add(db, alive=False, location=None)
    friend = _add(db)
    dying = _add(
        db,
        age=495,
        life_stage="elder",
        friends=[_friend(dead, 12.0, "friends"), _friend(friend, 12.0, "friends")],
    )
    db.blobs.update_one(
        {"_id": friend}, {"$set": {"friends": [_friend(dying, 12.0, "friends")]}}
    )
    if repaired_first:
        friends.make_friends(_step(db, game_seconds=0, config=config))
        assert _friends(db, dying) == [_friend(friend, 12.0, "friends")]
    ageing.age_blobs(_step(db, game_seconds=10, config=config))
    assert (_friends(db, friend), _friends(db, dying)) == ([], [])
    assert _events(db) == [
        ("friendship_ended", [dying, friend], None),
        ("died", [dying], "old_age"),
    ]


def test_a_death_that_failed_half_way_adds_no_news(db, monkeypatch):
    """A half-done death looks like a half-made entry, so the repair is silent.

    The death's own write fails without stopping the engine. The friendship
    is put back as it was while the blob still lives, with no news, and the
    next step's death ends it exactly once.
    """
    config = _config(chance=0)
    friend = _add(db)
    dying = _add(db, age=495, life_stage="elder")
    _link(db, friend, dying, 12.0, "friends")
    update_one = db.blobs.update_one

    def fail_the_death(query, update):
        if update.get("$set", {}).get("alive") is False:
            raise RuntimeError("the write failed")
        return update_one(query, update)

    monkeypatch.setattr(db.blobs, "update_one", fail_the_death)
    with pytest.raises(RuntimeError):
        ageing.age_blobs(_step(db, game_seconds=10, config=config))
    assert _friends(db, friend) == []
    assert _friends(db, dying) == [_friend(friend, 12.0, "friends")]
    friends.make_friends(_step(db, game_seconds=0, config=config))
    monkeypatch.undo()
    assert db.blobs.find_one({"_id": dying})["alive"] is True
    assert _friends(db, friend) == [_friend(dying, 12.0, "friends")]
    assert _friends(db, dying) == [_friend(friend, 12.0, "friends")]
    assert _events(db) == []

    ageing.age_blobs(_step(db, game_seconds=10, config=config))
    assert db.blobs.find_one({"_id": dying})["alive"] is False
    assert (_friends(db, friend), _friends(db, dying)) == ([], [])
    assert _events(db) == [
        ("friendship_ended", [dying, friend], None),
        ("died", [dying], "old_age"),
    ]


def test_run_by_the_clock_one_world_seed_gives_the_same_friendships(db, add_world):
    """Run by the clock, two worlds with one seed grow the same friendships."""
    registry = Registry()
    registry.tick_step(order=30)(friends.make_friends)

    def play(seed):
        world = add_world(seed=seed)
        ids = [_add(db, world_id=world["_id"]) for _ in range(8)]
        advance_world(db, world, NOW, _config(chance=0.5, speed=HOUR), registry)
        assert db.worlds.find_one({"_id": world["_id"]})["step"] == 2
        return [
            sorted(
                (ids.index(entry["blob_id"]), entry["strength"])
                for entry in _friends(db, blob_id)
            )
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
    """The others forget the blob, and its own list is left alone."""
    first = _add(db)
    second = _add(db)
    leaving = _add(db)
    elsewhere = _add(db, world_id="world-2", friends=[_friend(leaving)])
    _link(db, first, second, 20.0, "close_friends")
    _link(db, first, leaving, 5.0, "acquaintances")
    _link(db, second, leaving, 30.0, "best_friends")
    assert friends.leave_friends(_step(db), leaving) == [first, second]
    assert _friends(db, first) == [_friend(second, 20.0, "close_friends")]
    assert _friends(db, second) == [_friend(first, 20.0, "close_friends")]
    assert _friends(db, leaving) == [
        _friend(first, 5.0, "acquaintances"),
        _friend(second, 30.0, "best_friends"),
    ]
    assert _friends(db, elsewhere) == [_friend(leaving)]
    assert _events(db) == []


def test_leaving_returns_no_blob_that_was_still_a_stranger(db):
    """A pair below Acquaintances loses its entry, but ends no friendship."""
    stranger = _add(db)
    friend = _add(db)
    leaving = _add(db)
    _link(db, stranger, leaving, 2.0, "strangers")
    _link(db, friend, leaving, 3.0, "acquaintances")
    assert friends.leave_friends(_step(db), leaving) == [friend]
    assert (_friends(db, stranger), _friends(db, friend)) == ([], [])


def test_leaving_also_clears_a_list_the_blob_does_not_know_of(db):
    """A one-sided entry for the blob is removed too, so no dead blob stays listed."""
    leaving = _add(db)
    other = _add(db, friends=[_friend(leaving)])
    assert friends.leave_friends(_step(db), leaving) == []
    assert _friends(db, other) == []


def test_leaving_works_on_lists_of_ids_from_before_tiers(db):
    """A blob that dies before its old list is converted still leaves cleanly."""
    first = _add(db)
    leaving = _add(db, friends=[first])
    db.blobs.update_one({"_id": first}, {"$set": {"friends": [leaving]}})
    assert friends.leave_friends(_step(db), leaving) == [first]
    assert _friends(db, first) == []


def test_leaving_works_on_a_list_that_mixes_old_ids_and_entries(db):
    """Both shapes are removed from the others, and both friends are returned."""
    first = _add(db)
    second = _add(db)
    leaving = _add(db, friends=[first, _friend(second, 12.0, "friends")])
    db.blobs.update_one({"_id": first}, {"$set": {"friends": [leaving]}})
    db.blobs.update_one(
        {"_id": second}, {"$set": {"friends": [_friend(leaving, 12.0, "friends")]}}
    )
    assert friends.leave_friends(_step(db), leaving) == [first, second]
    assert (_friends(db, first), _friends(db, second)) == ([], [])


def test_leaving_returns_only_living_blobs_of_the_same_world(db):
    """A stale entry for a dead blob or another world ends no friendship."""
    dead = _add(db, alive=False, location=None)
    elsewhere = _add(db, world_id="world-2")
    friend = _add(db)
    leaving = _add(db, friends=[_friend(dead), _friend(elsewhere), _friend(friend)])
    assert friends.leave_friends(_step(db), leaving) == [friend]


def test_a_strangers_death_is_not_a_friendship_ended(db):
    """Old age takes a blob that had only met another: the entry goes, no news of it."""
    other = _add(db)
    dying = _add(db, age=495, life_stage="elder")
    _link(db, other, dying, 2.0, "strangers")
    ageing.age_blobs(_step(db, game_seconds=10))
    assert (_friends(db, other), _friends(db, dying)) == ([], [])
    assert _events(db) == [("died", [dying], "old_age")]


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


def test_founders_grow_through_every_tier_and_death_ends_every_friendship(db):
    """The real loop: four founders grow close, and their deaths end it all.

    At 3600 times real speed one real second is one game hour and one step.
    With a rate of 1 every pair meets on every step, so it reaches
    Acquaintances on the third. Founders die together after 144 hours, long
    after every pair has passed 24 and become Best friends.
    """
    load_features()
    stored = {
        "time": {"speed": HOUR, "away_cap_seconds": 30 * 24 * HOUR},
        "friends": {"meet_chance_per_hour": 1},
        "breeding": {"pair_chance_per_hour": 0},
        # Every founder lives the usual life and none has a mishap.
        "life": {"spread": {"child": 0, "adult": 0, "elder": 0}},
        "mishaps": {"chance_per_day": {"child": 0, "adult": 0, "elder": 0}},
    }
    db.config.insert_one({"_id": "config", **stored})
    user_id = db.users.insert_one({"last_seen_at": NOW}).inserted_id
    action = {"_id": ObjectId(), "user_id": user_id, "type": "create_world"}
    world_id = create_world(ActionContext(db, action, None, NOW, load_config(db)), 5)
    founders = sorted(blob["_id"] for blob in db.blobs.find({"world_id": world_id}))
    assert len(founders) == 4
    pairs = [list(pair) for pair in itertools.combinations(founders, 2)]

    loop.run_tick(db, NOW + timedelta(seconds=2))
    assert _events(db, world_id) == []
    loop.run_tick(db, NOW + timedelta(seconds=3))
    made = [ids for kind, ids, _ in _events(db, world_id) if kind == "befriended"]
    assert made == pairs
    for blob_id in founders:
        others = [other for other in founders if other != blob_id]
        assert _friends(db, blob_id) == [_friend(other) for other in others]

    for seconds in (50, 100, 150):
        loop.run_tick(db, NOW + timedelta(seconds=seconds))
    assert db.worlds.find_one({"_id": world_id})["status"] == "ended"
    news = _events(db, world_id)
    assert len([kind for kind, _, _ in news if kind == "befriended"]) == 6
    grew = [(ids, tier) for kind, ids, tier in news if kind == "friendship_grew"]
    assert grew == [
        (pair, tier)
        for tier in ("friends", "close_friends", "best_friends")
        for pair in pairs
    ]
    ended = [frozenset(ids) for kind, ids, _ in news if kind == "friendship_ended"]
    assert len(ended) == 6
    assert set(ended) == {frozenset(pair) for pair in pairs}
    for blob in db.blobs.find({"world_id": world_id}):
        assert (blob["alive"], blob["friends"]) == (False, [])
