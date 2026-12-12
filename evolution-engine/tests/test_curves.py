"""Tests for curves whose shape comes from config."""

import pytest

from expeditions.curves import SHAPES, evaluate


def test_linear_is_flat_outside_its_points_and_straight_between():
    """A linear curve holds y0 below x0, y1 above x1, and a line between."""
    curve = {"shape": "linear", "x0": 0, "y0": 0, "x1": 10, "y1": 1}
    assert [evaluate(curve, x) for x in (-5, 0, 5, 10, 20)] == [0, 0, 0.5, 1, 1]


def test_logistic_steps_from_y0_to_y1_around_the_midpoint():
    """Half way at the midpoint, near the ends far away, and safe at extremes."""
    curve = {"shape": "logistic", "y0": 1.0, "y1": 0.0, "midpoint": 2, "steepness": 5}
    assert evaluate(curve, 2) == pytest.approx(0.5)
    assert evaluate(curve, -10) == pytest.approx(1.0)
    assert evaluate(curve, 10) == pytest.approx(0.0)
    assert evaluate(curve, 1e9) == pytest.approx(0.0)


def test_exponential_starts_at_y0_and_closes_in_on_y1():
    """y0 at zero (and below), heading for y1."""
    curve = {"shape": "exponential", "y0": 1.0, "y1": 0.2, "rate": 1}
    assert evaluate(curve, 0) == evaluate(curve, -3) == 1.0
    assert 0.2 < evaluate(curve, 5) < evaluate(curve, 1) < 1.0


def test_an_unknown_shape_is_refused():
    """A typo in config is caught, not silently read as something else."""
    with pytest.raises(ValueError):
        evaluate({"shape": "zigzag"}, 1)


def test_the_shapes_match_the_contract_enum():
    """The data contract's Curve shape enum lists exactly these."""
    assert set(SHAPES) == {"linear", "logistic", "exponential"}


def test_a_negative_exponential_rate_does_not_overflow():
    """A sandbox can try a growing exponential without crashing."""
    curve = {"shape": "exponential", "y0": 1.0, "y1": 0.0, "rate": -1.0}
    assert evaluate(curve, 1e6) > 1e300
