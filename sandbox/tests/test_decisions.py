"""Tests for turning the page's decisions into an engine config."""

import pytest

from adapters.expeditions import DEFAULT_CONFIG, check_config
from walk import decisions
from walk.decisions import DEFAULTS, build, clean, config_changes, config_path


def test_the_defaults_build_exactly_the_engines_config():
    assert build(DEFAULTS) == DEFAULT_CONFIG
    assert config_changes(DEFAULTS) == []
    assert decisions.changed(DEFAULTS) == []


def test_defaults_are_read_from_the_engine_in_the_pages_units():
    odds = DEFAULT_CONFIG["expeditions"]["odds"]["death_curve"]
    assert DEFAULTS["k_mid"] == odds["midpoint"] * 100
    assert DEFAULTS["p_adult"] * 86400 == DEFAULT_CONFIG["life"]["adult_seconds"]
    woods = DEFAULT_CONFIG["expeditions"]["biomes"]["whispering_woods"]
    assert DEFAULTS["w2"] == woods["checkpoints"][1]["recommended"]["strength"]
    assert DEFAULTS["wd3"] == woods["checkpoints"][2]["damage"]


def test_a_percentage_is_stored_as_a_share_and_days_as_seconds():
    config = build(clean({"k_mid": 67, "p_child": 2, "p_rest": 6}))
    assert config["expeditions"]["odds"]["death_curve"]["midpoint"] == pytest.approx(
        0.67
    )
    assert config["life"]["child_seconds"] == 2 * 86400
    assert config["breeding"]["rest_seconds"] == 6 * 3600


def test_a_checkpoint_level_sets_every_base_stat_it_tests_and_no_hazard():
    config = build(clean({"w2": 11, "w2_phys": 3, "d1": 20}))
    woods = config["expeditions"]["biomes"]["whispering_woods"]["checkpoints"][1]
    assert woods["recommended"] == {
        "strength": 11,
        "speed": 11,
        "physical_resistance": 3,
    }
    desert = config["expeditions"]["biomes"]["sunscorch_desert"]["checkpoints"][0]
    assert desert["recommended"] == {"strength": 20}


def test_founder_range_applies_to_all_four_base_stats():
    ranges = build(clean({"f_lo": 5, "f_hi": 15}))["blobs"]["founder_base_ranges"]
    assert set(ranges) == {"strength", "speed", "health", "stamina"}
    assert all(value == [5, 15] for value in ranges.values())


def test_clean_fills_gaps_and_refuses_what_is_not_a_number():
    found = clean({"wd2": "3.5", "k_mid": "oops", "w1": -4, "tg2": float("nan")})
    assert found["wd2"] == 3.5
    assert found["k_mid"] == DEFAULTS["k_mid"]
    assert found["w1"] == DEFAULTS["w1"]
    assert found["tg2"] == DEFAULTS["tg2"]
    assert clean(None) == DEFAULTS
    assert clean("nonsense") == DEFAULTS


def test_clean_only_limits_where_there_is_a_real_limit():
    found = clean({"f_lo": 0, "f_hi": 0, "p_speed": 0, "play_stop": 9, "wd1": 5000})
    assert found["f_lo"] == 1
    assert found["f_hi"] == 1
    assert found["p_speed"] > 0
    assert found["play_stop"] == 3
    assert found["wd1"] == 5000
    assert clean({"f_shape": "bell"})["f_shape"] == "bell"
    assert clean({"f_shape": "odd"})["f_shape"] == "even"
    assert clean({"f_lo": 9.6})["f_lo"] == 10


def test_every_cleaned_extreme_still_runs_in_the_engine():
    zeros = clean({key: 0 for key in DEFAULTS})
    assert check_config(build(zeros)) is None


def test_config_changes_lists_only_what_moved_with_both_values():
    found = config_changes(clean({"wf2": 8, "k_mid": 67, "tg2": 70, "play_stop": 1}))
    assert found == [
        ("expeditions.biomes.whispering_woods.checkpoints[1].fatigue", 4, 8),
        ("expeditions.odds.death_curve.midpoint", 0.95, 0.67),
    ]


def test_every_decision_says_where_it_lives():
    assert config_path("wd2") == (
        "expeditions.biomes.whispering_woods.checkpoints[1].damage"
    )
    assert config_path("f_lo") == "blobs.founder_base_ranges (low end)"
    assert config_path("f_hi") == "blobs.founder_base_ranges (high end)"
    assert "not a config value" in config_path("tg3")
    assert all(config_path(key) for key in DEFAULTS)


def test_with_values_leaves_the_original_alone():
    changed = decisions.with_values(DEFAULTS, wd2=1)
    assert changed["wd2"] == 1
    assert DEFAULTS["wd2"] != 1
    assert decisions.changed(changed) == ["wd2"]
