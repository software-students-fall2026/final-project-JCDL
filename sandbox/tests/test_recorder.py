"""Tests for the random generator that records its rolls."""

import random

from lab.recorder import RecordingRandom


def test_gives_the_same_numbers_as_random_random():
    plain, recording = random.Random(42), RecordingRandom(42)
    for _ in range(5):
        assert recording.random() == plain.random()
        assert recording.uniform(1, 3) == plain.uniform(1, 3)
        assert recording.choice("abc") == plain.choice("abc")
        assert recording.choices("abc", weights=[1, 2, 3]) == plain.choices(
            "abc", weights=[1, 2, 3]
        )
        assert recording.gauss(0, 1) == plain.gauss(0, 1)


def test_logs_each_roll_once_in_order():
    rng = RecordingRandom(1)
    first = rng.random()
    rng.choices(["x", "y"], weights=[1, 1])
    rng.uniform(0, 10)
    assert [r.method for r in rng.rolls] == ["random", "choices", "uniform"]
    assert rng.rolls[0].result == first
    assert rng.rolls[2].args == (0, 10)


def test_logs_keyword_arguments():
    rng = RecordingRandom(1)
    rng.choices("ab", weights=[1, 3])
    assert "weights=[1, 3]" in rng.rolls[0].args


def test_clear_forgets_rolls_but_keeps_the_sequence():
    rng, plain = RecordingRandom(9), random.Random(9)
    rng.random()
    plain.random()
    rng.clear()
    assert not rng.rolls
    assert rng.random() == plain.random()
