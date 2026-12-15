"""Tests for the eight steps: what they show, say and recommend."""

import json
import math

import pytest

from adapters.expeditions import evaluate
from walk import blob_steps, steps, trip_steps, trips, world_steps
from walk.decisions import DEFAULTS, build, clean, with_values

EVERY_STEP = [(step["id"], biome) for step in steps.STEPS for biome in ("w", "d")]
WOODS = "whispering_woods"


def numbers_in(found):
    """Every number anywhere inside a nested result."""
    if isinstance(found, dict):
        found = list(found.values())
    if isinstance(found, list):
        return [number for item in found for number in numbers_in(item)]
    return [found] if isinstance(found, float) else []


@pytest.mark.parametrize("step_id,biome", EVERY_STEP)
def test_every_step_draws_with_the_engines_numbers(step_id, biome):
    view = steps.view(step_id, biome, DEFAULTS)
    json.dumps(view)
    assert all(math.isfinite(number) for number in numbers_in(view))
    assert view["fields"] and view["means"] and view["picture"]
    assert all(field["path"] for field in view["fields"])


@pytest.mark.parametrize("step_id,biome", EVERY_STEP)
def test_every_step_survives_the_most_awkward_numbers(step_id, biome):
    for value in (0, 1e308):
        awkward = clean({key: value for key in DEFAULTS})
        view = steps.view(step_id, biome, awkward)
        json.dumps(view, allow_nan=False)
        assert all(math.isfinite(number) for number in numbers_in(view))
        json.dumps(steps.recommend(step_id, biome, awkward), allow_nan=False)


@pytest.mark.parametrize("step_id,biome", EVERY_STEP)
def test_every_chart_names_both_axes(step_id, biome):
    for block in steps.view(step_id, biome, DEFAULTS)["picture"]:
        if block["type"] == "chart":
            assert block["x_title"].startswith("Across:")
            assert block["y_title"].startswith("Up:")
            assert block["label"]


@pytest.mark.parametrize("step_id,biome", EVERY_STEP)
def test_a_recommendation_only_sets_real_decisions(step_id, biome):
    found = steps.recommend(step_id, biome, DEFAULTS)
    assert found["text"]
    assert set(found["set"]) <= set(DEFAULTS)
    assert clean(with_values(DEFAULTS, **found["set"]))


def test_each_decision_belongs_to_exactly_one_step():
    owners = steps.owners()
    assert set(owners) == set(DEFAULTS)
    assert owners["wd2"] == "trip" and owners["w2"] == "levels"


def test_the_outline_lists_the_eight_steps_in_order():
    found = steps.outline()
    assert [step["id"] for step in found["steps"]] == [
        "founders",
        "growth",
        "levels",
        "ready",
        "trip",
        "pace",
        "long",
        "rewards",
    ]
    assert found["defaults"] == DEFAULTS


def test_a_step_without_two_places_ignores_the_biome():
    assert steps.view("founders", "d", DEFAULTS)["biome"] == "w"
    assert steps.view("levels", "d", DEFAULTS)["biome"] == "d"
    assert steps.view("levels", "x", DEFAULTS)["biome"] == "w"


def test_field_names_carry_the_place_only_where_the_two_differ():
    step = steps.BY_ID["trip"]
    fields = dict(
        (field["k"], (biome, field)) for biome, field in steps.all_fields(step)
    )
    assert steps.field_name(step, *fields["dd1"]).startswith("Sunscorch Desert, ")
    assert steps.field_name(step, *fields["wd1"]).startswith("Whispering Woods, ")
    assert steps.field_name(step, *fields["x_ready"]).startswith("Damage multiplier")


def test_readiness_comes_from_the_engines_rule():
    ready = blob_steps.readiness_at(DEFAULTS, WOODS)
    # Checkpoint 1: a typical founder (10) against a level of 12.
    assert ready[0] == pytest.approx(10 / 12)
    # Checkpoint 2: 10/13 twice, and a missing hazard at half weight.
    assert ready[1] == pytest.approx((10 / 13 + 10 / 13) / 2.5)
    assert ready[0] > ready[1] > ready[2]


def test_growth_slows_as_the_gap_closes():
    points = blob_steps.growth_line(DEFAULTS, 20)
    gains = [later[1] - earlier[1] for earlier, later in zip(points, points[1:])]
    assert gains == sorted(gains, reverse=True)
    assert points[0] == [0, 10]


def test_who_a_level_is_for():
    assert blob_steps.who_for(10, 9) == "for a below-average founder"
    assert blob_steps.who_for(10, 10) == "for a typical founder"
    assert "several trips" in blob_steps.who_for(10, 13)
    assert blob_steps.who_for(10, 18) == "for a later generation"
    assert blob_steps.who_for(10, 32) == "far beyond any founder"


def test_the_survival_recommendation_hits_ten_percent_at_the_level():
    middle = blob_steps.midpoint_for(DEFAULTS, 0.1)
    curve = build(with_values(DEFAULTS, k_mid=middle))["expeditions"]["odds"][
        "death_curve"
    ]
    assert evaluate(curve, 1) == pytest.approx(0.1, abs=0.004)


def test_level_recommendations_scale_with_the_founders():
    small = steps.recommend("levels", "w", DEFAULTS)["set"]
    big = steps.recommend("levels", "w", with_values(DEFAULTS, f_lo=18, f_hi=22))["set"]
    assert big["w1"] == 2 * small["w1"]
    assert small["w1"] < small["w2"] < small["w3"]
    assert set(steps.recommend("levels", "d", DEFAULTS)["set"]) == {"d1", "d2", "d3"}


def test_the_trip_step_shows_only_the_checkpoints_the_player_reaches():
    def rows(stop):
        picture = steps.view("trip", "w", with_values(DEFAULTS, play_stop=stop))[
            "picture"
        ]
        return picture[-1]["rows"]

    assert len(rows(1)) == 1 and len(rows(3)) == 3
    assert rows(2)[0]["value"].endswith("get past")


def test_the_choice_rows_mark_the_targets_in_the_woods_only():
    woods = steps.view("trip", "w", DEFAULTS)["picture"][1]["rows"]
    assert [row["bars"][0]["mark"] for row in woods] == [0.8, 0.65, 0.45]
    assert woods[2]["bold"] and "(picked)" in woods[2]["label"]
    desert = steps.view("trip", "d", DEFAULTS)["picture"][1]["rows"]
    assert all(row["bars"][0]["mark"] is None for row in desert)


def test_the_fit_moves_survival_toward_the_targets():
    # The engine's numbers already fit, so start from a checkpoint 1 that is
    # too easy and check the fit pulls survival back.
    targets = (0.8, 0.65, 0.45)
    easy = with_values(DEFAULTS, w1=10)
    before = [choice["home"] for choice in trips.choices(easy, WOODS)]
    changes = trip_steps.fit(easy)
    assert changes and set(changes) <= set(trip_steps.KNOBS)
    after = [
        choice["home"] for choice in trips.choices(with_values(easy, **changes), WOODS)
    ]

    def miss(homes):
        return sum(abs(home - target) for home, target in zip(homes, targets))

    assert miss(after) <= miss(before)
    assert all(abs(home - target) < 0.1 for home, target in zip(after, targets))


def test_the_trip_recommendation_leaves_numbers_that_already_fit():
    homes = [choice["home"] * 100 for choice in trips.choices(DEFAULTS, WOODS)]
    on_target = with_values(DEFAULTS, tg1=homes[0], tg2=homes[1], tg3=homes[2])
    found = steps.recommend("trip", "w", on_target)
    assert found["set"] == {} and "already hit" in found["text"]


def test_a_typical_founders_fatigue_stops_at_its_stamina():
    means = " ".join(steps.view("trip", "w", DEFAULTS)["means"])
    assert "its fatigue is 3, then 7, then 10" in means
    assert "No blob turns back by itself" in means


def test_no_pairing_means_no_rounds_of_breeding():
    means = " ".join(steps.view("pace", "w", with_values(DEFAULTS, p_pair=0))["means"])
    assert "about 0 rounds of breeding" in means


def test_the_desert_trip_recommendation_waits_for_the_woods():
    found = steps.recommend("trip", "d", DEFAULTS)
    assert found["set"] == {} and "Settle the Woods first" in found["text"]


def test_a_generation_gets_shorter_when_the_clock_runs_faster():
    slow = world_steps.generation_seconds(DEFAULTS)
    fast = world_steps.generation_seconds(with_values(DEFAULTS, p_speed=10))
    assert fast == pytest.approx(slow / 10)
    assert slow == pytest.approx((24 + 10) * 3600)


def test_pace_copes_when_pairs_never_breed():
    means = steps.view("pace", "w", with_values(DEFAULTS, p_pair=0))["means"]
    assert "no pairing at all" in means[1]


def test_the_long_game_reaches_levels_in_order_and_then_flattens():
    run = world_steps.long_game(DEFAULTS, 200)
    reached = run["reached"]
    assert all(generation is not None for generation in reached)
    assert reached == sorted(reached)
    assert run["last_gain"] < 1
    assert [name for name, _ in run["levels"]][:3] == ["Woods 1", "Woods 2", "Woods 3"]


def test_extra_places_keep_the_family_growing_for_longer():
    more = with_values(DEFAULTS, l_places=3, l_ratio=2)
    assert len(world_steps.long_game(more, 10)["levels"]) == 15
    plain = world_steps.long_game(DEFAULTS, 60)["points"][-1][1]
    assert world_steps.long_game(more, 60)["points"][-1][1] > plain
    assert "extra places" in steps.view("long", "w", more)["means"][1]


def test_a_family_that_never_gets_there_is_told_so():
    stuck = with_values(DEFAULTS, l_clears=0)
    means = steps.view("long", "w", stuck)["means"]
    assert "not within 200 generations" in means[0]
    assert "never outgrows" in means[1]
    assert "no point in this run" in steps.recommend("long", "w", stuck)["text"]


def test_meadow_room_and_cost_grow_with_each_expansion():
    rows = world_steps.meadow_rows(DEFAULTS, 3)
    assert rows == [(0, 8, 0), (1, 10, 2), (2, 13, 6), (3, 17, 12)]


def test_rewards_count_each_checkpoint_at_its_own_pay():
    first = steps.view("rewards", "w", DEFAULTS)["means"][0]
    assert "earns 5 points: 1, 1, 3 for its three checkpoints and 0" in first


def test_rewards_say_when_the_woods_do_not_pay_for_the_desert():
    # The Woods pay 5 and the Desert costs 6: the start point makes up the rest.
    dear = steps.view("rewards", "w", DEFAULTS)["means"][1]
    assert "only part" in dear
    cheap = steps.view("rewards", "w", with_values(DEFAULTS, m_biome=4))["means"][1]
    assert "left over" in cheap


def test_the_context_text_carries_the_step_and_the_changes():
    text = steps.context("trip", "w", with_values(DEFAULTS, wd2=3))
    assert "CURRENT STEP: 5." in text
    assert "checkpoints[1].damage 4 to 3" in text
    assert text.endswith("MY QUESTION: ")
    assert "none" in steps.context("founders", "w", DEFAULTS)
