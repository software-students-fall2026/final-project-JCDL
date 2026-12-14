"""Tests for the adapter that runs the engine's real expedition rules."""

import copy
import pytest

from adapters import expeditions as trips

WOODS = "whispering_woods"


@pytest.fixture
def config():
    return trips.default_config()


def test_the_default_config_is_the_engines_and_a_copy(config):
    assert config == trips.DEFAULT_CONFIG
    config["expeditions"]["stamina"]["per_checkpoint"] = 99
    assert trips.DEFAULT_CONFIG["expeditions"]["stamina"]["per_checkpoint"] != 99


def test_check_config_catches_a_broken_config(config):
    assert trips.check_config(config) is None
    config["expeditions"]["odds"]["death_curve"] = {"shape": "logistic"}
    assert "KeyError" in trips.check_config(config)


def test_check_config_evaluates_curves_a_founder_never_reaches(config):
    config["expeditions"]["damage"]["evasion_curve"] = {"shape": "linear"}
    assert "KeyError" in trips.check_config(config)


def test_check_config_refuses_nan_and_wrong_types(config):
    broken = copy.deepcopy(config)
    broken["expeditions"]["odds"]["death_curve"]["y1"] = float("nan")
    assert "NaN" in trips.check_config(broken)
    broken = copy.deepcopy(config)
    broken["expeditions"]["odds"]["death_curve"] = [1, 2]
    assert trips.check_config(broken)
    broken = copy.deepcopy(config)
    broken["expeditions"]["biomes"][WOODS]["checkpoints"][0]["recommended"] = "x"
    assert "AttributeError" in trips.check_config(broken)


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
        trip = trips.run_trip(trips.make_blob(**settings), WOODS, config, 1)
        assert trip["outcome"] in trips.TRIP_OUTCOMES


def test_explain_checkpoint_shows_the_real_odds_and_every_roll(config):
    shown = trips.explain_checkpoint(trips.make_blob(), WOODS, 2, config, seed=1)
    assert sum(shown["odds"].values()) == pytest.approx(1)
    assert shown["result"] in shown["odds"]
    # face_checkpoint makes 3 draws; checkpoint 2 tests 3 stats, then 5 evolved.
    assert len(shown["rolls"]) == 3 + 3 + 5


def test_founders_sent_straight_on_meet_the_survival_targets(config):
    """ai/decisions.md: about 80%, 65% and 45% alive after checkpoints 1 to 3."""
    summary = trips.summarize(
        trips.run_trips(trips.make_blob(), WOODS, config, seed=1, times=600)
    )
    alive = [point["reached"] - point["died"] for point in summary["checkpoints"]]
    assert alive == pytest.approx([0.80, 0.65, 0.45], abs=0.1)
    assert summary["outcomes"]["came_home"] + summary["outcomes"]["died"] == 1


def test_a_strong_blob_with_stamina_finishes_the_woods(config):
    blob = trips.make_blob(strength=25, speed=25, stamina=20)
    summary = trips.summarize(trips.run_trips(blob, WOODS, config, 1, 200))
    assert summary["outcomes"]["came_home"] > 0.5


def test_a_trip_never_changes_the_blob_it_was_given(config):
    blob = trips.make_blob()
    before = copy.deepcopy(blob)
    trips.run_trip(blob, WOODS, config, 3)
    assert blob == before


def test_a_dead_blob_gains_no_stamina(config):
    weak = trips.make_blob(strength=1, speed=1, stamina=30)
    for number in range(50):
        trip = trips.run_trip(weak, WOODS, config, number)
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
    trip = trips.run_trip(trips.make_blob(), WOODS, config, 2)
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


def test_the_shown_steps_give_the_engines_death_chance(config):
    for blob in (
        trips.make_blob(),
        trips.make_blob(strength=5, rank="master", luck=7),
        trips.make_blob(strength=20, speed=20),
    ):
        blob["fatigue"] = 8
        shown = trips.explain_checkpoint(blob, WOODS, 2, config, seed=1)
        death = shown["death_base"] * shown["rank_death"] * (1 - shown["luck_push"])
        assert death == pytest.approx(shown["odds"]["died"])


def test_a_change_at_one_checkpoint_never_shifts_the_rolls_at_another(config):
    """Adding a stat to checkpoint 1 adds a draw there, but checkpoint 2 still
    gets the same rolls, so its damage roll lands in the same place."""
    blob = trips.make_blob(strength=25, speed=25, stamina=20)
    changed = copy.deepcopy(config)
    first = changed["expeditions"]["biomes"][WOODS]["checkpoints"][0]
    first["recommended"]["health"] = 10
    for seed in range(20):
        before = trips.run_trip(blob, WOODS, config, seed)
        after = trips.run_trip(blob, WOODS, changed, seed)
        assert before["checkpoints"][0]["result"] == after["checkpoints"][0]["result"]
        if len(before["checkpoints"]) > 1 and len(after["checkpoints"]) > 1:
            assert (
                before["checkpoints"][1]["result"] == after["checkpoints"][1]["result"]
            )


def test_fatigue_never_passes_stamina(config):
    blob = trips.make_blob(strength=40, speed=40, stamina=2)
    blob["fatigue"] = 1.5
    trip = trips.run_trip(blob, WOODS, config, 1)
    assert all(line["fatigue"] <= 2 for line in trip["checkpoints"])


def test_a_blob_is_sent_straight_on_however_tired(config):
    """No blob turns back by itself: it goes on until it dies or comes home."""
    blob = trips.make_blob(strength=40, speed=40, stamina=2)
    trip = trips.run_trip(blob, WOODS, config, 3)
    assert trip["outcome"] in (trips.CAME_HOME, trips.DIED)
    assert all(line["fatigue"] <= 2 for line in trip["checkpoints"])
    if trip["outcome"] == trips.CAME_HOME:
        assert len(trip["checkpoints"]) == 3


def test_a_trip_takes_only_its_travel_time(config):
    blob = trips.make_blob(strength=40, speed=40, stamina=30)
    trip = trips.run_trip(blob, WOODS, config, 2)
    assert trip["outcome"] == trips.CAME_HOME
    travel = trip["seconds"]
    longest = sum(
        point["travel_seconds"] * 1.3 * 1.15
        for point in config["expeditions"]["biomes"][WOODS]["checkpoints"]
    )
    assert 0 < travel <= longest


def test_what_happens_next_adds_up_to_who_arrived(config):
    summary = trips.summarize(trips.run_trips(trips.make_blob(), WOODS, config, 1, 200))
    for line in summary["checkpoints"]:
        assert sum(line["next"].values()) == pytest.approx(line["reached"])


def test_new_evolved_stats_are_counted_apart_from_growth(config):
    summary = trips.summarize(trips.run_trips(trips.make_blob(), WOODS, config, 1, 200))
    assert 0 < summary["new_stat_share"]["physical_resistance"] <= 1
    # A new stat's starting value is not counted as growth.
    start = config["expeditions"]["evolved"]["start_value"]
    assert summary["average_gains"].get("physical_resistance", 0) < start


def test_a_death_says_whether_the_roll_or_the_damage_caused_it(config):
    blob = trips.make_blob(strength=4, speed=4, health=6)
    lines = [
        line
        for trip in trips.run_trips(blob, WOODS, config, "cause", 300)
        for line in trip["checkpoints"]
    ]
    dead = [line for line in lines if line["result"] == trips.DIED]
    assert {line["cause"] for line in dead} == {"roll", "damage"}
    assert all("cause" not in line for line in lines if line["result"] != trips.DIED)
    config["expeditions"]["odds"]["death_curve"].update(y0=0, y1=0)
    spared = trips.run_trips(blob, WOODS, config, "cause", 100)
    causes = {
        line["cause"]
        for trip in spared
        for line in trip["checkpoints"]
        if line["result"] == trips.DIED
    }
    assert causes <= {"damage"}
