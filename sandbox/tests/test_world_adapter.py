"""Tests for the adapter that runs a world over time with the engine's clock."""

import pytest

from adapters import expeditions
from adapters import world

DAY, HOUR = world.DAY, world.HOUR


@pytest.fixture
def config():
    return expeditions.default_config()


def test_the_cap_counts_real_time_by_default(config):
    assert world.real_cap_seconds(config["time"], "real") == 2 * DAY


def test_a_game_time_cap_follows_the_speed(config):
    config["time"]["speed"] = 300
    assert world.real_cap_seconds(config["time"], "game") == pytest.approx(
        2 * DAY / 300
    )
    assert world.real_cap_seconds(config["time"], "game", 6 * HOUR) == 72


def test_both_takes_whichever_comes_first(config):
    config["time"]["speed"] = 300
    assert world.real_cap_seconds(config["time"], "both", 1000 * DAY) == 2 * DAY
    assert world.real_cap_seconds(config["time"], "both", 2 * DAY) < 2 * DAY


def test_an_unknown_cap_mode_is_refused(config):
    with pytest.raises(ValueError):
        world.real_cap_seconds(config["time"], "sometimes")


def test_a_frozen_world_has_a_real_cap(config):
    config["time"]["speed"] = 0
    assert world.real_cap_seconds(config["time"], "game") == 2 * DAY


def test_a_short_absence_is_lived_in_full(config):
    result = world.away(config, 1 * DAY)
    assert result["lived_real_seconds"] == DAY
    assert result["paused_real_seconds"] == 0


def test_a_long_absence_lives_up_to_the_cap_then_pauses(config):
    result = world.away(config, 5 * DAY)
    assert result["lived_real_seconds"] == 2 * DAY
    assert result["paused_real_seconds"] == 3 * DAY


def test_at_demo_speed_a_game_time_cap_protects_the_world(config):
    config["time"]["speed"] = 300
    real = world.away(config, 3600, "real")
    game = world.away(config, 3600, "game")
    assert real["lived_game_seconds"] == 300 * 3600
    assert game["lived_game_seconds"] == pytest.approx(2 * DAY)
    assert game["paused_real_seconds"] > 0


def test_one_wake_up_at_normal_and_demo_speed(config):
    assert world.tick_load(config, 2) == {
        "game_seconds": 2,
        "steps": 1,
        "keeps_up": True,
    }
    config["time"]["speed"] = 300
    slow = world.tick_load(config, 2000)
    assert slow["steps"] == config["time"]["max_steps_per_tick"]
    assert not slow["keeps_up"]


def test_life_stages_follow_the_config(config):
    life = config["life"]
    assert world.stage(0, config) == "child"
    assert world.stage(life["child_seconds"], config) == "adult"
    assert world.stage(world.lifespan(config) - 1, config) == "elder"
    assert world.stage(world.lifespan(config), config) is None


def test_a_world_runs_and_founders_die_of_old_age(config):
    timeline = world.simulate(config, 10, seed=1)
    assert timeline[0]["alive"] >= config["blobs"]["founders"]
    assert timeline[-1]["old age"] >= config["blobs"]["founders"]
    assert all(row["alive"] <= config["meadow"]["start_capacity"] for row in timeline)


def test_children_are_born_with_inherited_stats(config):
    config["meadow"]["start_capacity"] = 20
    timeline = world.simulate(config, 3, seed=1)
    assert timeline[-1]["births"] > 0
    assert timeline[-1]["strength"] > 0


def test_the_same_seed_gives_the_same_world(config):
    assert world.simulate(config, 4, 3) == world.simulate(config, 4, 3)


def test_a_paused_world_stands_still(config):
    away = world.simulate(config, 6, 1, away_window=(1, 4))
    paused = [row for row in away if 3.05 < row["day"] < 4.95]
    assert paused
    assert len({(row["alive"], row["births"]) for row in paused}) == 1
