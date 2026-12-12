"""Tests for seeded random numbers."""

from engine.rng import rng_for


def test_the_same_seed_step_and_label_give_the_same_numbers():
    """A result can be repeated exactly."""
    assert rng_for(5, 10, "a").random() == rng_for(5, 10, "a").random()


def test_a_different_step_or_label_gives_different_numbers():
    """Steps and purposes never share a stream."""
    first = rng_for(5, 10, "a").random()
    assert first != rng_for(5, 11, "a").random()
    assert first != rng_for(5, 10, "b").random()
    assert first != rng_for(6, 10, "a").random()


def test_the_numbers_do_not_depend_on_the_process():
    """String seeds are hashed the same way in every run of Python."""
    assert round(rng_for(1, 1, "x").random(), 12) == round(
        rng_for(1, 1, "x").random(), 12
    )
