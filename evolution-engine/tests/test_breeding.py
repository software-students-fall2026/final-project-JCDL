"""Tests for who can breed and how many children a breeding gives."""

import random
from datetime import datetime, timedelta, timezone

import pytest

from engine.breeding import can_breed, count_children, pair_can_breed

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)


def test_adult_at_home_can_breed(make_blob, make_config):
    """A living adult at home that has never bred can breed."""
    assert can_breed(make_blob(), NOW, make_config())


@pytest.mark.parametrize(
    "changes",
    [
        {"life_stage": "child"},
        {"life_stage": "elder"},
        {"location": "travelling"},
        {"location": "resting"},
        {"alive": False, "location": None},
        {"times_bred": 3},
    ],
)
def test_blob_outside_the_limits_cannot_breed(make_blob, make_config, changes):
    """Children, elders, blobs away, dead blobs and blobs at the limit cannot."""
    assert not can_breed(make_blob(**changes), NOW, make_config())


def test_blob_below_the_limit_can_still_breed(make_blob, make_config):
    """A blob that has bred fewer times than the limit can breed again."""
    blob = make_blob(times_bred=2)
    assert can_breed(blob, NOW, make_config(max_times_bred=3))


def test_blob_must_rest_between_breedings(make_blob, make_config):
    """A blob cannot breed until the rest since its last breeding is over."""
    config = make_config(rest_seconds=3600)
    resting = make_blob(times_bred=1, last_bred_at=NOW - timedelta(seconds=3599))
    rested = make_blob(times_bred=1, last_bred_at=NOW - timedelta(seconds=3600))
    assert not can_breed(resting, NOW, config)
    assert can_breed(rested, NOW, config)


def test_matchmake_skips_the_rest_only(make_blob, make_config):
    """A Matchmake ignores the rest, but not the other limits."""
    config = make_config(rest_seconds=3600, max_times_bred=3)
    resting = make_blob(times_bred=1, last_bred_at=NOW)
    spent = make_blob(times_bred=3, last_bred_at=NOW)
    child = make_blob(life_stage="child")
    assert can_breed(resting, NOW, config, matchmake=True)
    assert not can_breed(spent, NOW, config, matchmake=True)
    assert not can_breed(child, NOW, config, matchmake=True)


def test_pair_of_able_blobs_can_breed(make_blob, make_config):
    """Two able blobs can breed when the Meadow has room."""
    pair = (make_blob(), make_blob())
    assert pair_can_breed(pair, 1, NOW, make_config())


def test_pair_cannot_breed_while_the_meadow_is_full(make_blob, make_config):
    """No children are born while the Meadow is full, even by Matchmake."""
    pair = (make_blob(), make_blob())
    assert not pair_can_breed(pair, 0, NOW, make_config())
    assert not pair_can_breed(pair, 0, NOW, make_config(), matchmake=True)


def test_pair_needs_both_blobs_to_be_able(make_blob, make_config):
    """One blob that cannot breed stops the pair."""
    pair = (make_blob(), make_blob(life_stage="elder"))
    assert not pair_can_breed(pair, 5, NOW, make_config())


def test_blob_cannot_breed_with_itself(make_blob, make_config):
    """A pair is two different blobs."""
    blob = make_blob()
    assert not pair_can_breed((blob, blob), 5, NOW, make_config())


def test_matchmade_pair_skips_the_rest(make_blob, make_config):
    """A Matchmake lets a resting pair breed."""
    pair = (make_blob(last_bred_at=NOW, times_bred=1), make_blob())
    assert not pair_can_breed(pair, 5, NOW, make_config())
    assert pair_can_breed(pair, 5, NOW, make_config(), matchmake=True)


def test_no_children_when_the_chance_is_zero(make_blob, make_config):
    """A pairing can produce no child."""
    pair = (make_blob(), make_blob())
    config = make_config(child_chance=0.0)
    assert count_children(pair, 10, config, random.Random(1)) == 0


def test_every_child_when_the_chance_is_certain(make_blob, make_config):
    """With a certain chance, every possible child is born."""
    pair = (make_blob(), make_blob())
    config = make_config(child_chance=1.0, max_children=4)
    assert count_children(pair, 10, config, random.Random(1)) == 4


def test_children_never_exceed_the_room_left(make_blob, make_config):
    """A litter is cut down to the room left in the Meadow."""
    pair = (make_blob(), make_blob())
    config = make_config(child_chance=1.0, max_children=4)
    assert count_children(pair, 2, config, random.Random(1)) == 2
    assert count_children(pair, 0, config, random.Random(1)) == 0


def test_one_pairing_can_give_none_one_or_several(make_blob, make_config):
    """Over many seeds, a middling chance gives every size of litter."""
    pair = (make_blob(), make_blob())
    config = make_config(child_chance=0.5, max_children=3)
    sizes = {
        count_children(pair, 10, config, random.Random(seed)) for seed in range(200)
    }
    assert sizes == {0, 1, 2, 3}


def test_higher_fertility_gives_more_children(make_blob, make_config):
    """Fertility raises the chance of more children from one breeding."""
    config = make_config(child_chance=0.2, fertility_bonus=0.05)
    barren = (make_blob(hidden={"fertility": 0}), make_blob(hidden={"fertility": 0}))
    fertile = (make_blob(hidden={"fertility": 10}), make_blob(hidden={"fertility": 10}))
    few = sum(count_children(barren, 10, config, random.Random(s)) for s in range(200))
    many = sum(
        count_children(fertile, 10, config, random.Random(s)) for s in range(200)
    )
    assert many > few


def test_same_seed_gives_the_same_number_of_children(make_blob, make_config):
    """A seeded generator repeats an exact result."""
    pair = (make_blob(), make_blob())
    config = make_config()
    first = [count_children(pair, 10, config, random.Random(7)) for _ in range(3)]
    assert first[0] == first[1] == first[2]


def test_room_does_not_change_the_rolls_that_follow(make_blob, make_config):
    """The same rolls are used whatever the room, so later rolls stay in step."""
    pair = (make_blob(), make_blob())
    config = make_config(child_chance=1.0)
    full, roomy = random.Random(3), random.Random(3)
    count_children(pair, 0, config, full)
    count_children(pair, 10, config, roomy)
    assert full.random() == roomy.random()


def test_the_rest_is_game_time(make_blob, make_config):
    """At a faster game speed the rest takes that many times less real time."""
    config = make_config(rest_seconds=3600)
    config["time"]["speed"] = 60
    resting = make_blob(times_bred=1, last_bred_at=NOW - timedelta(seconds=59))
    rested = make_blob(times_bred=1, last_bred_at=NOW - timedelta(seconds=60))
    assert not can_breed(resting, NOW, config)
    assert can_breed(rested, NOW, config)


@pytest.mark.parametrize("speed", [0, -1])
def test_the_rest_never_ends_in_a_frozen_world(make_blob, make_config, speed):
    """At a speed of 0 or less no game time passes, so a resting blob stays resting."""
    config = make_config(rest_seconds=3600)
    config["time"]["speed"] = speed
    blob = make_blob(times_bred=1, last_bred_at=NOW - timedelta(days=365))
    assert not can_breed(blob, NOW, config)
    assert not pair_can_breed((blob, make_blob()), 5, NOW, config)


def test_a_frozen_world_changes_only_the_rest(make_blob, make_config):
    """A blob that never bred, and a Matchmake, do not depend on the speed."""
    config = make_config()
    config["time"]["speed"] = 0
    resting = make_blob(times_bred=1, last_bred_at=NOW)
    assert can_breed(make_blob(), NOW, config)
    assert can_breed(resting, NOW, config, matchmake=True)
