"""Tests for the formula library."""

import math
import random

import pytest

from lab import formulas


def test_linear_is_a_straight_line():
    assert formulas.linear(3, slope=2, intercept=1) == 7


def test_exponential_grows_faster_and_faster():
    gaps = [formulas.exponential(x + 1) - formulas.exponential(x) for x in range(3)]
    assert gaps[0] < gaps[1] < gaps[2]


def test_logistic_is_halfway_at_the_midpoint_and_stays_in_range():
    assert formulas.logistic(2, midpoint=2, low=0.1, high=0.5) == pytest.approx(0.3)
    assert formulas.logistic(1e6, steepness=5) == pytest.approx(1.0)
    assert formulas.logistic(-1e6, steepness=5) == pytest.approx(0.0)


def test_negative_steepness_flips_the_s_curve():
    assert formulas.logistic(-5, steepness=-1) > formulas.logistic(5, steepness=-1)


def test_step_switches_at_the_threshold():
    assert formulas.step(0.99, threshold=1, below=2, above=5) == 2
    assert formulas.step(1, threshold=1, below=2, above=5) == 5


def test_clamp_keeps_a_chance_between_zero_and_one():
    assert formulas.clamp(1.4) == 1.0
    assert formulas.clamp(-0.2) == 0.0
    assert formulas.clamp(0.3) == 0.3


def test_softmax_adds_up_to_one_and_favours_higher_scores():
    odds = formulas.softmax({"a": 1.0, "b": 2.0, "c": 0.0})
    assert sum(odds.values()) == pytest.approx(1.0)
    assert odds["b"] > odds["a"] > odds["c"]


def test_softmax_temperature_evens_out_or_sharpens_the_odds():
    scores = {"a": 1.0, "b": 2.0}
    assert formulas.softmax(scores, 100)["b"] == pytest.approx(0.5, abs=0.01)
    assert formulas.softmax(scores, 0.01)["b"] == pytest.approx(1.0)


def test_softmax_rejects_a_zero_temperature_and_handles_no_scores():
    with pytest.raises(ValueError):
        formulas.softmax({"a": 1.0}, 0)
    assert formulas.softmax({}) == {}


def test_softmax_survives_huge_scores():
    odds = formulas.softmax({"a": 1000.0, "b": 999.0})
    assert sum(odds.values()) == pytest.approx(1.0)


def test_uniform_draws_stay_in_range_and_density_is_flat():
    rng = random.Random(4)
    draws = [formulas.sample("uniform", rng, {"low": 2, "high": 4}) for _ in range(500)]
    assert min(draws) >= 2 and max(draws) <= 4
    assert formulas.density("uniform", 3, {"low": 2, "high": 4}) == 0.5
    assert formulas.density("uniform", 5, {"low": 2, "high": 4}) == 0.0
    assert formulas.density("uniform", 3, {"low": 4, "high": 4}) == 0.0


def test_gaussian_draws_centre_on_the_mean():
    rng = random.Random(7)
    draws = [
        formulas.sample("gaussian", rng, {"mean": 10, "spread": 2}) for _ in range(4000)
    ]
    assert sum(draws) / len(draws) == pytest.approx(10, abs=0.15)
    within = sum(8 <= d <= 12 for d in draws) / len(draws)
    assert within == pytest.approx(0.68, abs=0.03)


def test_gaussian_density_peaks_at_the_mean():
    peak = formulas.density("gaussian", 0, {"mean": 0, "spread": 1})
    assert peak == pytest.approx(1 / math.sqrt(2 * math.pi))
    assert formulas.density("gaussian", 1, {"mean": 0, "spread": 1}) < peak
    assert formulas.density("gaussian", 0, {"mean": 0, "spread": 0}) == 0.0


def test_every_listed_formula_runs_with_its_defaults():
    for name, spec in formulas.CURVES.items():
        assert isinstance(formulas.curve(name, 0.5, spec.params), float)
    for name, spec in formulas.DISTRIBUTIONS.items():
        assert isinstance(formulas.sample(name, random.Random(1), spec.params), float)


@pytest.mark.parametrize(
    "roll, expected", [(0.0, "a"), (0.29, "a"), (0.3, "b"), (0.99, "c"), (1.0, "c")]
)
def test_pick_walks_the_odds_in_order(roll, expected):
    assert formulas.pick({"a": 0.3, "b": 0.5, "c": 0.2}, roll) == expected
