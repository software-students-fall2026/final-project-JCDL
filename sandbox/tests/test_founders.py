"""Tests for how founders are rolled."""

import random

import pytest

from walk import founders
from walk.decisions import DEFAULTS, with_values


def test_even_rolls_give_every_value_the_same_share():
    spread = founders.distribution(DEFAULTS)
    assert [value for value, _ in spread] == [8, 9, 10, 11, 12]
    assert all(share == pytest.approx(0.2) for _, share in spread)


def test_a_bell_curve_is_highest_in_the_middle_and_sums_to_one():
    spread = dict(
        founders.distribution(with_values(DEFAULTS, f_lo=5, f_hi=15, f_shape="bell"))
    )
    assert sum(spread.values()) == pytest.approx(1)
    assert spread[10] > spread[8] > spread[5]
    assert spread[5] == pytest.approx(spread[15])


def test_typical_and_share_at_least():
    assert founders.typical(DEFAULTS) == 10
    assert founders.share_at_least(DEFAULTS, 10) == pytest.approx(0.6)
    assert founders.share_at_least(DEFAULTS, 13) == 0


def test_a_single_value_range_still_works():
    one = with_values(DEFAULTS, f_lo=7, f_hi=7, f_shape="bell")
    assert founders.distribution(one) == [(7, 1.0)]


def test_rolled_founders_stay_in_range_and_follow_the_shape():
    bell = with_values(DEFAULTS, f_lo=5, f_hi=15, f_shape="bell")
    rng = random.Random(1)
    blobs = [founders.roll(bell, rng) for _ in range(2000)]
    strengths = [blob["stats_now"]["strength"] for blob in blobs]
    assert min(strengths) >= 5 and max(strengths) <= 15
    middle = sum(9 <= value <= 11 for value in strengths) / len(strengths)
    assert middle > 0.45
    assert all(0 <= blob["hidden"]["luck"] <= 10 for blob in blobs)
    assert all(blob["health_now"] == blob["stats_now"]["health"] for blob in blobs)


def test_the_typical_blob_has_the_middle_in_every_base_stat():
    stats = founders.typical_blob(with_values(DEFAULTS, f_lo=6, f_hi=9))["stats_now"]
    assert stats == {"strength": 7.5, "speed": 7.5, "health": 7.5, "stamina": 7.5}
