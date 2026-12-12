"""Tests for comparing two versions of a model."""

import copy

import pytest

from lab import compare as comparing


@pytest.fixture
def before(example):
    """The test model with a fixed 20% chance of death."""
    example["steps"][0].update(
        formula="linear", params={"slope": 0.0, "intercept": 0.2}
    )
    return example


@pytest.fixture
def after(before):
    """The same model with a 50% chance of death."""
    changed = copy.deepcopy(before)
    changed["steps"][0]["params"]["intercept"] = 0.5
    return changed


def test_differences_names_each_changed_rule(before, after):
    assert comparing.differences(before, after) == [
        ("steps > death > params > intercept", 0.2, 0.5)
    ]


def test_differences_ignores_notes_and_titles(before):
    edited = copy.deepcopy(before)
    edited["steps"][0]["notes"] = "second idea"
    edited["title"] = "New title"
    assert not comparing.differences(before, edited)


def test_differences_reports_a_swapped_formula_and_added_key(before):
    edited = copy.deepcopy(before)
    edited["steps"][2]["formula"] = "gaussian"
    edited["steps"][2]["params"] = {"mean": 1, "spread": 0.2}
    found = {
        where: (old, new) for where, old, new in comparing.differences(before, edited)
    }
    assert found["steps > growth > formula"] == ("uniform", "gaussian")
    assert found["steps > growth > params > mean"] == (None, 1)
    assert found["steps > growth > params > low"] == (1, None)


def test_differences_reports_a_whole_list_when_its_length_changes(before):
    edited = copy.deepcopy(before)
    edited["steps"] = edited["steps"][:2]
    assert comparing.differences(before, edited) == [
        ("steps", before["steps"], edited["steps"])
    ]


def test_compare_shows_more_deaths_when_death_is_likelier(before, after):
    result = comparing.compare(before, after, {"gap": 0}, 2000, seed=5)
    died = next(row for row in result["outcomes"] if row["outcome"] == "died")
    assert died["before_share"] == pytest.approx(0.2, abs=0.03)
    assert died["after_share"] == pytest.approx(0.5, abs=0.03)
    assert died["change_runs"] == died["after_runs"] - died["before_runs"] > 0
    assert died["change_points"] == pytest.approx(100 * died["change_runs"] / 2000)
    assert result["summary"][0].startswith("died:")
    assert "more out of 2,000 runs" in result["summary"][0]


def test_a_likelier_death_only_takes_runs_from_the_other_outcomes(before, after):
    result = comparing.compare(before, after, {"gap": 0}, 2000, seed=8)
    for row in result["outcomes"]:
        if row["outcome"] == "died":
            assert row["change_runs"] > 0
        else:
            assert row["change_runs"] <= 0


def test_compare_counts_add_up_and_amounts_follow_the_outcome(before, after):
    result = comparing.compare(before, after, {"gap": 0}, 500, seed=2)
    assert sum(row["before_runs"] for row in result["outcomes"]) == 500
    assert sum(row["after_runs"] for row in result["outcomes"]) == 500
    grew = next(row for row in result["outcomes"] if row["outcome"] == "grew")
    growth = result["amounts"]["growth"]
    assert growth["before_count"] == grew["before_runs"]
    assert growth["after_count"] == grew["after_runs"]
    assert 1 <= growth["after_mean"] <= 2


def test_the_same_version_changes_nothing(before):
    result = comparing.compare(before, copy.deepcopy(before), {"gap": 0}, 300, seed=1)
    assert all(row["change_runs"] == 0 for row in result["outcomes"])
    assert result["summary"] == ["No outcome changed."]


def test_an_outcome_that_disappears_is_shown_and_amounts_can_be_empty(before):
    certain = copy.deepcopy(before)
    certain["steps"][0]["params"]["intercept"] = 1.0
    result = comparing.compare(before, certain, {"gap": 0}, 200, seed=1)
    grew = next(row for row in result["outcomes"] if row["outcome"] == "grew")
    assert grew["after_runs"] == 0 and grew["after_share"] == 0
    assert result["amounts"]["growth"]["after_mean"] is None
    assert any("fewer" in sentence for sentence in result["summary"])


def test_a_run_with_no_outcome_is_named(before):
    quiet = copy.deepcopy(before)
    quiet["steps"] = [quiet["steps"][2]]
    del quiet["steps"][0]["when"]
    result = comparing.compare(quiet, quiet, {"gap": 0}, 10, seed=1)
    assert result["outcomes"][0]["outcome"] == "nothing decided"
