"""Tests for the adapter that runs the engine's real expedition rules."""

import copy
import random

import pytest

from adapters import expeditions as trips

WOODS = "whispering_woods"


@pytest.fixture
def config():
    return trips.default_config()


def test_the_default_config_is_the_engines_and_a_copy(config):
    assert config == trips.DEFAULT_CONFIG
    config["expeditions"]["rest_seconds"] = 1
    assert trips.DEFAULT_CONFIG["expeditions"]["rest_seconds"] != 1


def test_check_config_catches_a_broken_config(config):
    assert trips.check_config(config) is None
    config["expeditions"]["odds"]["death_curve"] = {"shape": "logistic"}
    assert "KeyError" in trips.check_config(config)


def test_biomes_and_love_levels_come_from_the_config(config):
    assert WOODS in trips.biomes(config)
    assert trips.love_levels(config)[0] == "stranger"


def test_make_blob_builds_what_the_rules_read():
    blob = trips.make_blob(strength=12, evolved={"evasion": 4}, rank="master")
    assert blob["stats_now"]["strength"] == 12
    assert blob["stats_now"]["evasion"] == 4
    assert blob["health_now"] == blob["stats_now"]["health"]
    assert blob["rank"] == "master"
    assert blob["fatigue"] == 0


def test_every_preset_makes_a_blob_that_can_travel(config):
    for settings in trips.PRESETS.values():
        trip = trips.run_trip(
            trips.make_blob(**settings), WOODS, config, random.Random(1)
        )
        assert trip["outcome"] in trips.TRIP_OUTCOMES


def test_explain_checkpoint_shows_the_real_odds_and_every_roll(config):
    shown = trips.explain_checkpoint(trips.make_blob(), WOODS, 2, config, seed=1)
    assert sum(shown["odds"].values()) == pytest.approx(1)
    assert shown["result"] in shown["odds"]
    # face_checkpoint makes 3 draws; checkpoint 2 tests 3 stats, then 5 evolved.
    assert len(shown["rolls"]) == 3 + 3 + 5


def test_a_founder_turns_back_at_checkpoint_2_or_dies(config):
    """The worked example in the decision entry: no founder reaches checkpoint 3."""
    summary = trips.summarize(
        trips.run_trips(trips.make_blob(), WOODS, config, seed=1, times=300)
    )
    assert summary["checkpoints"][2]["reached"] == 0
    assert summary["outcomes"]["turned_back"] + summary["outcomes"]["died"] == 1
    assert summary["checkpoints"][1]["death_rate"] == pytest.approx(0.28, abs=0.08)


def test_a_strong_blob_with_stamina_finishes_the_woods(config):
    blob = trips.make_blob(strength=25, speed=25, stamina=20)
    summary = trips.summarize(trips.run_trips(blob, WOODS, config, 1, 200))
    assert summary["outcomes"]["came_home"] > 0.5


def test_a_trip_never_changes_the_blob_it_was_given(config):
    blob = trips.make_blob()
    before = copy.deepcopy(blob)
    trips.run_trip(blob, WOODS, config, random.Random(3))
    assert blob == before


def test_a_dead_blob_gains_no_stamina(config):
    weak = trips.make_blob(strength=1, speed=1, stamina=30)
    for number in range(50):
        trip = trips.run_trip(weak, WOODS, config, random.Random(number))
        if trip["outcome"] == trips.DIED:
            assert trip["stamina_gain"] == 0
            assert trip["checkpoints"][-1]["result"] == trips.DIED
            return
    pytest.fail("a blob with strength 1 never died")


def test_a_wild_mate_ends_the_trip(config):
    config["expeditions"]["odds"]["wild_mate_curve"] = {
        "shape": "linear",
        "x0": 0,
        "y0": 1.0,
        "x1": 1,
        "y1": 1.0,
    }
    trip = trips.run_trip(trips.make_blob(), WOODS, config, random.Random(2))
    assert trip["outcome"] == trips.WILD_MATE
    assert trip["cleared"] == trip["checkpoints"][-1]["number"]


def test_the_same_seed_gives_the_same_trips(config):
    blob = trips.make_blob()
    first = trips.run_trips(blob, WOODS, config, 7, 20)
    assert first == trips.run_trips(blob, WOODS, config, 7, 20)
    assert first != trips.run_trips(blob, WOODS, config, 8, 20)


def test_run_trips_needs_at_least_one(config):
    with pytest.raises(ValueError):
        trips.run_trips(trips.make_blob(), WOODS, config, 1, 0)


def test_compare_finds_what_a_deadlier_curve_does(config):
    blob = trips.make_blob()
    before = trips.summarize(trips.run_trips(blob, WOODS, config, 1, 300))
    deadly = copy.deepcopy(config)
    deadly["expeditions"]["odds"]["death_curve"]["y1"] = 0.3
    after = trips.summarize(trips.run_trips(blob, WOODS, deadly, 1, 300))
    rows = trips.compare(before, after)
    changes = [abs(row[3]) for row in rows]
    assert changes == sorted(changes, reverse=True)
    died = next(row for row in rows if row[0] == "trips that end died")
    assert died[3] > 0


def test_summarize_counts_the_funnel(config):
    results = trips.run_trips(trips.make_blob(), WOODS, config, 1, 100)
    summary = trips.summarize(results)
    first = summary["checkpoints"][0]
    assert first["reached"] == 1
    assert sum(first["results"].values()) == pytest.approx(1)
    assert summary["trips"] == 100


def test_check_config_names_missing_groups_and_empty_biomes(config):
    broken = copy.deepcopy(config)
    del broken["expeditions"]["odds"]
    assert "expeditions.odds" in trips.check_config(broken)
    broken = copy.deepcopy(config)
    broken["expeditions"]["fatigue"] = 3
    assert "expeditions.fatigue" in trips.check_config(broken)
    broken = copy.deepcopy(config)
    broken["expeditions"]["biomes"] = {}
    assert trips.check_config(broken) == "no biomes"
