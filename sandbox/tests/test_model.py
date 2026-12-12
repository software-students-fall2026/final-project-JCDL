"""Tests for running, saving and loading models."""

import copy
import random

import pytest

from lab import model as models

EXAMPLE = {
    "name": "Test model",
    "inputs": {"gap": {"label": "Gap", "value": 0.0, "min": -5, "max": 5}},
    "steps": [
        {
            "id": "death",
            "kind": "chance",
            "outcome": "died",
            "input": "gap",
            "formula": "step",
            "params": {"threshold": 0, "below": 1.0, "above": 0.0},
        },
        {
            "id": "result",
            "kind": "choice",
            "outcomes": {
                "grew": {
                    "input": "gap",
                    "formula": "linear",
                    "params": {"slope": 0, "intercept": 0},
                },
                "other": {
                    "input": "gap",
                    "formula": "linear",
                    "params": {"slope": 0, "intercept": 0},
                },
            },
        },
        {
            "id": "growth",
            "kind": "amount",
            "when": ["grew"],
            "formula": "uniform",
            "params": {"low": 1, "high": 2},
        },
    ],
}


@pytest.fixture
def example():
    return copy.deepcopy(EXAMPLE)


def test_a_chance_that_hits_stops_the_run(example):
    outcome, amounts, trace = models.run_once(example, {"gap": -1}, random.Random(1))
    assert outcome == "died"
    assert not amounts
    assert [e["id"] for e in trace] == ["death"]
    assert trace[0]["chance"] == 1.0 and trace[0]["hit"]


def test_a_survivor_goes_on_to_the_choice_and_amount(example):
    seen = set()
    for seed in range(40):
        outcome, amounts, trace = models.run_once(
            example, {"gap": 1}, random.Random(seed)
        )
        seen.add(outcome)
        assert trace[1]["odds"] == pytest.approx({"grew": 0.5, "other": 0.5})
        if outcome == "grew":
            assert 1 <= amounts["growth"] <= 2
        else:
            assert not amounts
    assert seen == {"grew", "other"}


def test_run_many_counts_every_run_and_repeats_with_a_seed(example):
    counts, amounts = models.run_many(example, {"gap": 1}, 500, seed=3)
    assert sum(counts.values()) == 500
    assert len(amounts["growth"]) == counts["grew"]
    assert models.run_many(example, {"gap": 1}, 500, seed=3)[0] == counts


def test_run_many_needs_at_least_one_run(example):
    with pytest.raises(ValueError):
        models.run_many(example, {"gap": 1}, 0)


def test_input_values_uses_defaults_and_overrides(example):
    assert models.input_values(example) == {"gap": 0.0}
    assert models.input_values(example, {"gap": 2}) == {"gap": 2}


def test_save_then_load_gives_the_same_model(example, tmp_path):
    path = models.save(example, tmp_path)
    assert path.name == "test-model.json"
    assert models.load("Test model", tmp_path) == example
    assert models.saved(tmp_path) == ["test-model"]


def test_saved_is_empty_for_a_missing_folder(tmp_path):
    assert models.saved(tmp_path / "nothing") == []


def test_slug_needs_letters_or_digits():
    with pytest.raises(ValueError):
        models.slug("!!!")


def test_duplicate_does_not_share_steps(example):
    copied = models.duplicate(example)
    copied["steps"][0]["params"]["below"] = 0.5
    assert example["steps"][0]["params"]["below"] == 1.0


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda m: m.pop("steps"), "missing 'steps'"),
        (lambda m: m["steps"][0].update(kind="guess"), "unknown kind"),
        (lambda m: m["steps"][0].update(formula="wiggle"), "unknown curve"),
        (lambda m: m["steps"][0].update(input="speed"), "unknown input"),
        (lambda m: m["steps"][1].update(outcomes={}), "no outcomes"),
        (lambda m: m["steps"][2].update(formula="poisson"), "unknown distribution"),
    ],
)
def test_check_rejects_a_broken_model(example, change, message):
    change(example)
    with pytest.raises(ValueError, match=message):
        models.check(example)


def test_the_saved_example_model_runs():
    example = models.load("example")
    counts, _ = models.run_many(example, models.input_values(example), 200, seed=1)
    assert sum(counts.values()) == 200
