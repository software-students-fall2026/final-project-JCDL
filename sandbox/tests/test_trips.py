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
    {"checkpoints": [line("grew", 1), line("grew", 2), line("grew", 3)]},
    {"checkpoints": [line("grew", 1), line("died", cause="roll")]},
    {"checkpoints": [line("grew", 1), line("died", cause="damage")]},
    {"checkpoints": [line("grew", 1), line("grew", 2), line("died", cause="roll")]},
)


def test_stopping_after_checkpoint_one_ignores_everything_later():
    found = trips.outcomes(MADE_UP, 1)
    assert found["home"] == 1
    assert found["past"] == [4, 0, 0]
    assert found["reach"] == [4, 0, 0]
    assert found["strength"] == 1


def test_going_on_counts_each_kind_of_ending_where_it_happened():
    found = trips.outcomes(MADE_UP, 3)
    assert found["home"] == 0.25
    assert found["reach"] == [4, 4, 2]
    assert found["past"] == [4, 2, 1]
    assert found["roll"] == [0, 1, 1]
    assert found["damage"] == [0, 1, 0]


def test_a_founder_that_dies_brings_no_strength_home():
    assert trips.outcomes(MADE_UP, 2)["strength"] == pytest.approx((3 + 3) / 4)
    assert trips.outcomes(MADE_UP, 3)["strength"] == pytest.approx(6 / 4)
    assert trips.outcomes(MADE_UP[1:3], 3)["strength"] == 0


def test_the_same_decisions_always_give_the_same_trips():
    first = trips.choices(DEFAULTS, WOODS, 200)
    assert trips.choices(dict(DEFAULTS), WOODS, 200) == first


def test_pushing_further_never_makes_more_founders_come_home():
    one, two, three = trips.choices(DEFAULTS, WOODS, 400)
    assert one["home"] >= two["home"] >= three["home"]
    assert one["sent"] == 400


def test_every_founder_sent_is_accounted_for_at_each_checkpoint():
    found = trips.choices(DEFAULTS, WOODS, 300)[2]
    for index in range(trips.CHECKPOINTS):
        ended = found["past"][index] + found["roll"][index] + found["damage"][index]
        assert ended == found["reach"][index]
    assert found["reach"][0] == 300
    assert found["reach"][1] == found["past"][0]
    assert found["reach"][2] == found["past"][1]


def test_more_damage_at_checkpoint_two_kills_more_founders_there():
    mild = trips.choices(with_values(DEFAULTS, wd2=1), WOODS, 400)[1]
    harsh = trips.choices(with_values(DEFAULTS, wd2=25), WOODS, 400)[1]
    assert harsh["damage"][1] > mild["damage"][1]
    assert harsh["home"] < mild["home"]
    assert harsh["roll"][0] == mild["roll"][0]


def test_no_founder_turns_back_however_tired():
    easy = trips.choices(DEFAULTS, WOODS, 200)[2]
    tired = trips.choices(with_values(DEFAULTS, wf2=20), WOODS, 200)[2]
    assert tired["reach"][1] == tired["past"][0]
    assert tired["past"][0] == easy["past"][0]
    assert tired["home"] <= easy["home"]
