"""Tests for founders' first trips and the player's choice of when to stop."""

import pytest

from walk import trips
from walk.decisions import DEFAULTS, with_values

WOODS = "whispering_woods"


def line(result, strength=0.0, cause=None):
    found = {"result": result, "gains": {"strength": strength}}
    if cause:
        found["cause"] = cause
    return found


MADE_UP = (
    {
        "outcome": "came_home",
        "checkpoints": [line("grew", 1), line("grew", 2), line("grew", 3)],
    },
    {"outcome": "died", "checkpoints": [line("grew", 1), line("died", cause="roll")]},
    {"outcome": "died", "checkpoints": [line("grew", 1), line("died", cause="damage")]},
    {"outcome": "turned_back", "checkpoints": [line("grew", 1)]},
)


def test_stopping_after_checkpoint_one_ignores_everything_later():
    found = trips.outcomes(MADE_UP, 1)
    assert found["home"] == 1
    assert found["past"] == [4, 0, 0]
    assert found["reach"] == [4, 0, 0]
    assert found["turned"] == [0, 0, 0]
    assert found["strength"] == 1


def test_going_on_counts_each_kind_of_ending_where_it_happened():
    found = trips.outcomes(MADE_UP, 3)
    assert found["home"] == 0.5
    assert found["reach"] == [4, 3, 1]
    assert found["past"] == [4, 1, 1]
    assert found["roll"] == [0, 1, 0]
    assert found["damage"] == [0, 1, 0]
    assert found["turned"] == [0, 1, 0]
    assert found["strength"] == pytest.approx((1 + 2 + 3 + 1 + 1 + 1) / 4)


def test_a_blob_that_turned_back_tired_counts_as_home():
    assert trips.outcomes(MADE_UP[3:], 2)["home"] == 1
    assert trips.outcomes(MADE_UP[3:], 2)["turned"] == [0, 1, 0]


def test_the_same_decisions_always_give_the_same_trips():
    first = trips.choices(DEFAULTS, WOODS, 200)
    assert trips.choices(dict(DEFAULTS), WOODS, 200) == first


def test_pushing_further_never_makes_more_founders_come_home():
    one, two, three = trips.choices(DEFAULTS, WOODS, 400)
    assert one["home"] >= two["home"] >= three["home"]
    assert one["strength"] <= two["strength"] <= three["strength"]
    assert one["sent"] == 400


def test_every_founder_sent_is_accounted_for_at_each_checkpoint():
    found = trips.choices(DEFAULTS, WOODS, 300)[2]
    for index in range(trips.CHECKPOINTS):
        ended = found["past"][index] + found["roll"][index] + found["damage"][index]
        assert ended == found["reach"][index]
    assert found["reach"][0] == 300
    assert found["reach"][1] + found["turned"][1] == found["past"][0]


def test_more_damage_at_checkpoint_two_kills_more_founders_there():
    mild = trips.choices(with_values(DEFAULTS, wd2=1), WOODS, 400)[1]
    harsh = trips.choices(with_values(DEFAULTS, wd2=9), WOODS, 400)[1]
    assert harsh["damage"][1] > mild["damage"][1]
    assert harsh["home"] < mild["home"]
    assert harsh["roll"][0] == mild["roll"][0]


def test_heavy_fatigue_turns_founders_back_before_checkpoint_two():
    found = trips.choices(with_values(DEFAULTS, wf2=20), WOODS, 200)[2]
    assert found["turned"][1] == found["past"][0]
    assert found["reach"][1] == 0
