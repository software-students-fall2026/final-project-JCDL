"""Tests for the checkpoint rules: each of the spec's rules pushes the way it says.

Section 12 of docs/game-spec.md lists ten rules. Each test names the rule it
checks. The numbers are the default config's.
"""

import copy
import random
from types import SimpleNamespace

import pytest

from engine.config import DEFAULT_CONFIG
from expeditions import rules
from expeditions.rules import BREAKTHROUGH, DIED, GREW, WILD_MATE

# The default config, with the wild mate curve the decision entry suggests
# for when wild blobs exist (the default is 0 until then).
CONFIG = copy.deepcopy(DEFAULT_CONFIG)
CONFIG["expeditions"]["odds"]["wild_mate_curve"] = {
    "shape": "logistic",
    "y0": 0.01,
    "y1": 0.08,
    "midpoint": 1.5,
    "steepness": 6,
}
WOODS = "whispering_woods"


def _odds(blob, number=1, room=4):
    """The odds at a Whispering Woods checkpoint with the default config."""
    return rules.checkpoint_odds(
        blob, rules.checkpoint_at(WOODS, number, CONFIG), room, CONFIG
    )


def test_odds_always_add_up_to_one(make_explorer):
    """Every combination gives four chances that sum to 1."""
    for stats in (1, 5, 10, 20, 40):
        for fatigue in (0, 8, 10):
            odds = _odds(make_explorer(stats, fatigue=fatigue))
            assert sum(odds.values()) == pytest.approx(1.0)
            assert all(0 <= chance <= 1 for chance in odds.values())


def test_readiness_is_one_at_exactly_the_recommended_stats(make_explorer):
    """A blob that exactly meets checkpoint 1 is ready 1.0."""
    checkpoint = rules.checkpoint_at(WOODS, 1, CONFIG)
    assert rules.readiness(make_explorer(12), checkpoint, CONFIG) == pytest.approx(1.0)


def test_rule_1_stats_too_low_make_death_likelier(make_explorer):
    """Rule 1: a weaker blob is more likely to die."""
    assert _odds(make_explorer(5))[DIED] > _odds(make_explorer(10))[DIED]


def test_rule_2_stats_far_too_high_make_death_rare_breakthroughs_rare_and_mates_likelier(
    make_explorer,
):
    """Rule 2: a blob far above the checkpoint rarely dies or breaks through."""
    even, strong = _odds(make_explorer(10)), _odds(make_explorer(30))
    assert strong[DIED] < even[DIED]
    assert strong[DIED] < 0.05
    assert strong[BREAKTHROUGH] < even[BREAKTHROUGH]
    assert strong[WILD_MATE] > even[WILD_MATE]


def test_rule_2_a_single_huge_stat_cannot_carry_the_rest(make_explorer):
    """Each stat counts for at most ratio_cap times its level."""
    checkpoint = rules.checkpoint_at(WOODS, 1, CONFIG)
    lopsided = make_explorer(stats_now={"strength": 1000, "speed": 0})
    assert rules.readiness(lopsided, checkpoint, CONFIG) == pytest.approx(1.0)


def test_rule_3_rank_lowers_death_and_softens_a_shortfall(make_explorer):
    """Rule 3: a Master dies less than a Rookie, even when both are too weak."""
    assert _odds(make_explorer(6, rank="master"))[DIED] < _odds(make_explorer(6))[DIED]
    assert (
        _odds(make_explorer(20, rank="master"))[DIED] < _odds(make_explorer(20))[DIED]
    )


def test_rule_4_luck_and_love_push_toward_good_outcomes(make_explorer):
    """Rule 4: luck lowers death and raises breakthroughs; love adds more."""
    plain, lucky = _odds(make_explorer(10)), _odds(
        make_explorer(10, hidden={"luck": 10})
    )
    assert lucky[DIED] < plain[DIED]
    assert lucky[BREAKTHROUGH] > plain[BREAKTHROUGH]
    loved = _odds(make_explorer(10, hidden={"luck": 10}, love_level="loved"))
    assert loved[DIED] < lucky[DIED]


def test_rule_5_fatigue_hurts_only_past_its_threshold(make_explorer):
    """Rule 5: below 40% of the limit fatigue does nothing; above, death rises."""
    fresh = _odds(make_explorer(10))
    assert _odds(make_explorer(10, fatigue=4))[DIED] == pytest.approx(fresh[DIED])
    assert _odds(make_explorer(10, fatigue=9.5))[DIED] > fresh[DIED]


def test_rule_5_a_tired_blob_breaks_through_less(make_explorer):
    """Rule 5: tiredness scales down the good rare results."""
    assert (
        _odds(make_explorer(10, fatigue=10))[BREAKTHROUGH]
        < _odds(make_explorer(10))[BREAKTHROUGH]
    )


def test_rule_5_fatigue_per_stretch_is_higher_in_a_harsher_biome():
    """The desert's fatigue_rate makes the same stretch more tiring."""
    woods = rules.stretch_fatigue(WOODS, 1, CONFIG)
    desert = rules.stretch_fatigue("sunscorch_desert", 1, CONFIG)
    assert desert > woods


def test_any_blob_may_keep_going_until_the_last_checkpoint():
    """The player decides, however tired the blob: only checkpoint 3 ends it."""
    for number in (0, 1, 2):
        assert rules.can_keep_going({"biome": WOODS, "checkpoint": number}, CONFIG)
    assert not rules.can_keep_going({"biome": WOODS, "checkpoint": 3}, CONFIG)


def test_tired_and_exhausted(make_explorer):
    """Tired past 40% of Stamina, exhausted at Stamina itself."""
    assert not rules.is_tired(make_explorer(10, fatigue=4), CONFIG)
    assert rules.is_tired(make_explorer(10, fatigue=4.1), CONFIG)
    assert not rules.is_exhausted(make_explorer(10, fatigue=9.9))
    assert rules.is_exhausted(make_explorer(10, fatigue=10))


def test_arrival_fatigue_adds_the_stretch_and_stops_at_stamina(make_explorer):
    """Nothing is recovered on the way, and a pushed blob stays at its limit."""
    assert rules.arrival_fatigue(make_explorer(10, fatigue=1), WOODS, 2, CONFIG) == 5
    assert rules.arrival_fatigue(make_explorer(10, fatigue=8), WOODS, 3, CONFIG) == 10


def test_the_roll_on_departure_uses_the_fatigue_on_arrival(make_explorer):
    """A blob that will arrive worn out is rolled as worn out.

    One draw between the two blobs' chances of dying kills the worn blob and
    spares the rested one.
    """
    rested = make_explorer(10, fatigue=0)
    worn = make_explorer(10, fatigue=8)
    low = _odds({**rested, "fatigue": 4}, number=2, room=0)[DIED]
    high = _odds({**worn, "fatigue": 10}, number=2, room=0)[DIED]
    assert high > low
    draw = (low + high) / 2

    def roll(blob):
        rng = SimpleNamespace(random=lambda: draw)
        return rules.roll_on_departure(blob, WOODS, 2, CONFIG, rng)["result"]

    assert roll(worn) == DIED
    assert roll(rested) != DIED


def test_a_doomed_roll_says_where_on_the_stretch_it_dies(make_explorer):
    """Death on the way: the second draw is the share of the stretch."""
    draws = iter([0.0, 0.25])
    rng = SimpleNamespace(random=lambda: next(draws))
    roll = rules.roll_on_departure(make_explorer(1), WOODS, 1, CONFIG, rng)
    assert roll == {"result": DIED, "doom_share": 0.25}
    draws = iter([0.9999, 0.25])
    roll = rules.roll_on_departure(make_explorer(30), WOODS, 1, CONFIG, rng)
    assert roll == {"result": GREW, "doom_share": None}


def test_landing_applies_the_roll_and_the_damage(make_explorer):
    """A spared blob takes the damage; one it would kill dies; a doomed one dies."""
    checkpoint = rules.checkpoint_at(WOODS, 1, CONFIG)
    blob = make_explorer(10, health_now=10)
    spared = rules.land(blob, checkpoint, GREW, CONFIG, random.Random(2))
    assert spared["result"] == GREW and 0 <= spared["damage"] < 10
    weak = make_explorer(10, health_now=0.01)
    assert rules.land(weak, checkpoint, GREW, CONFIG, random.Random(2)) == {
        "result": DIED,
        "damage": 0.01,
    }
    assert (
        rules.land(blob, checkpoint, DIED, CONFIG, random.Random(2))["result"] == DIED
    )


def test_known_paths_take_half_the_time_and_home_is_all_known(make_explorer):
    """The known-path factor halves a stretch; the way home adds every stretch."""
    blob = make_explorer(10)
    checkpoint = rules.checkpoint_at(WOODS, 2, CONFIG)
    first = rules.travel_seconds(blob, checkpoint, CONFIG, random.Random(4))
    known = rules.travel_seconds(blob, checkpoint, CONFIG, random.Random(4), True)
    assert known == pytest.approx(first * 0.5)
    rng, again = random.Random(5), random.Random(5)
    home = rules.home_seconds(blob, WOODS, 2, CONFIG, rng)
    parts = [
        rules.travel_seconds(
            blob, rules.checkpoint_at(WOODS, n, CONFIG), CONFIG, again, True
        )
        for n in (2, 1)
    ]
    assert home == pytest.approx(sum(parts))


def test_rule_6_a_missing_hazard_stat_counts_as_nothing(make_explorer):
    """Rule 6: at checkpoint 2, a blob with Physical damage resistance is readier."""
    checkpoint = rules.checkpoint_at(WOODS, 2, CONFIG)
    bare = make_explorer(13)
    armoured = make_explorer(13, stats_now={"physical_resistance": 5})
    assert rules.readiness(armoured, checkpoint, CONFIG) > rules.readiness(
        bare, checkpoint, CONFIG
    )
    assert rules.readiness(armoured, checkpoint, CONFIG) == pytest.approx(1.0)


def test_rule_6_talent_makes_a_breakthrough_likelier(make_explorer):
    """Rule 6: Talent raises the breakthrough chance."""
    gifted = _odds(make_explorer(10, hidden={"talent": 10}))
    assert gifted[BREAKTHROUGH] > _odds(make_explorer(10))[BREAKTHROUGH]


def test_no_wild_mate_while_the_meadow_is_full(make_explorer):
    """With no room in the Meadow, a wild mate cannot happen."""
    assert _odds(make_explorer(30), room=0)[WILD_MATE] == 0


def test_a_grandmaster_cannot_break_through(make_explorer):
    """There is no rank above Grandmaster."""
    assert _odds(make_explorer(10, rank="grandmaster"))[BREAKTHROUGH] == 0


def test_rule_7_damage_that_empties_health_kills(make_explorer):
    """Rule 7: a blob on its last bit of health dies of the damage."""
    checkpoint = rules.checkpoint_at(WOODS, 1, CONFIG)
    for seed in range(20):
        outcome = rules.face_checkpoint(
            make_explorer(10, health_now=0.01),
            checkpoint,
            4,
            CONFIG,
            random.Random(seed),
        )
        assert outcome == {"result": DIED, "damage": 0.01}


def test_rule_7_a_weaker_blob_takes_more_damage(make_explorer):
    """Less ready means more damage, on the same draws."""
    checkpoint = rules.checkpoint_at(WOODS, 1, CONFIG)
    weak = rules.checkpoint_damage(
        make_explorer(5), checkpoint, CONFIG, random.Random(1)
    )
    strong = rules.checkpoint_damage(
        make_explorer(20), checkpoint, CONFIG, random.Random(1)
    )
    assert weak > strong > 0


def test_evasion_can_avoid_all_damage_only_where_it_is_tested(make_explorer):
    """At checkpoint 3 an evasive blob sometimes takes nothing; at 1 it never dodges."""
    dodger = make_explorer(18, stats_now={"evasion": 12, "physical_resistance": 9})
    third = rules.checkpoint_at(WOODS, 3, CONFIG)
    first = rules.checkpoint_at(WOODS, 1, CONFIG)
    third_hits = [
        rules.checkpoint_damage(dodger, third, CONFIG, random.Random(s))
        for s in range(200)
    ]
    first_hits = [
        rules.checkpoint_damage(dodger, first, CONFIG, random.Random(s))
        for s in range(200)
    ]
    assert 0 < third_hits.count(0.0) < 200
    assert first_hits.count(0.0) == 0


def test_a_spared_blob_keeps_the_rolled_result_and_takes_damage(make_explorer):
    """When the roll spares a healthy blob, the result stands and damage is taken."""
    checkpoint = rules.checkpoint_at(WOODS, 1, CONFIG)
    results = {
        rules.face_checkpoint(
            make_explorer(10), checkpoint, 4, CONFIG, random.Random(s)
        )["result"]
        for s in range(300)
    }
    assert {GREW, DIED} <= results


def test_rule_7_healing_is_slow_faster_with_regen_and_capped(make_explorer):
    """Every blob heals; Regen heals faster; never above Health."""
    hurt = make_explorer(10, health_now=2)
    regen = make_explorer(10, health_now=2, stats_now={"regen": 5})
    hour = 3600
    assert 2 < rules.heal(hurt, hour, CONFIG) < rules.heal(regen, hour, CONFIG)
    assert rules.heal(hurt, 10**9, CONFIG) == 10


def test_fatigue_recovers_fast_at_home_slowly_resting_and_not_travelling(make_explorer):
    """Sections 5 and 6: home is where a blob recovers."""
    hour = 3600
    home = rules.recover(make_explorer(10, fatigue=8, location="home"), hour, CONFIG)
    resting = rules.recover(
        make_explorer(10, fatigue=8, location="resting"), hour, CONFIG
    )
    travelling = rules.recover(make_explorer(10, fatigue=8), hour, CONFIG)
    assert home < resting < travelling == 8
    assert (
        rules.recover(make_explorer(10, fatigue=8, location="home"), 10**9, CONFIG) == 0
    )


def test_rule_8_a_child_with_lower_stats_now_is_at_more_risk(make_explorer):
    """Rule 8: the rules read stats_now, so a child's lower stats raise its risk."""
    assert (
        _odds(make_explorer(4, life_stage="child"))[DIED]
        > _odds(make_explorer(10))[DIED]
    )


def test_speed_shortens_travel(make_explorer):
    """Section 4: Speed shortens the time between checkpoints."""
    checkpoint = rules.checkpoint_at(WOODS, 1, CONFIG)
    slow = rules.travel_seconds(make_explorer(5), checkpoint, CONFIG, random.Random(2))
    fast = rules.travel_seconds(make_explorer(30), checkpoint, CONFIG, random.Random(2))
    assert fast < slow


def test_rule_10_the_same_seed_gives_the_same_result(make_explorer):
    """Rule 10: a test can repeat an exact result."""
    checkpoint = rules.checkpoint_at(WOODS, 2, CONFIG)
    first = rules.face_checkpoint(
        make_explorer(11), checkpoint, 4, CONFIG, random.Random(9)
    )
    again = rules.face_checkpoint(
        make_explorer(11), checkpoint, 4, CONFIG, random.Random(9)
    )
    assert first == again


def test_rule_10_every_blob_makes_the_same_number_of_draws(make_explorer):
    """The next draw never depends on the blob, so one seed's stream stays in step."""
    checkpoint = rules.checkpoint_at(WOODS, 3, CONFIG)
    after = []
    for blob in (
        make_explorer(1),
        make_explorer(50, stats_now={"evasion": 30}),
        make_explorer(10, health_now=0.1),
    ):
        rng = random.Random(5)
        rules.face_checkpoint(blob, checkpoint, 4, CONFIG, rng)
        after.append(rng.random())
    assert len(set(after)) == 1


def test_the_roll_follows_the_odds(make_explorer):
    """Over many rolls, each result comes up about as often as its chance."""
    odds = _odds(make_explorer(8))
    rng = random.Random(0)
    rolls = [rules.roll_result(odds, rng) for _ in range(20000)]
    for result, chance in odds.items():
        assert rolls.count(result) / len(rolls) == pytest.approx(chance, abs=0.015)


def test_the_roll_falls_back_to_grew_on_rounding():
    """If the chances add up to a hair under 1, the last slice is still 'grew'."""

    always_top = SimpleNamespace(random=lambda: 0.9999999)
    odds = {DIED: 0.5, BREAKTHROUGH: 0.2, WILD_MATE: 0.1, GREW: 0.1999}
    assert rules.roll_result(odds, always_top) == GREW


def test_rules_never_change_the_blob_they_are_given(make_explorer):
    """Pure functions: the blob dict is unchanged."""
    blob = make_explorer(9, fatigue=5)
    before = copy.deepcopy(blob)
    checkpoint = rules.checkpoint_at(WOODS, 2, CONFIG)
    rules.face_checkpoint(blob, checkpoint, 4, CONFIG, random.Random(1))
    rules.heal(blob, 100, CONFIG)
    rules.recover(blob, 100, CONFIG)
    rules.roll_on_departure(blob, WOODS, 2, CONFIG, random.Random(1))
    rules.land(blob, checkpoint, GREW, CONFIG, random.Random(1))
    rules.can_keep_going({"biome": WOODS, "checkpoint": 1}, CONFIG)
    assert blob == before


def test_a_blob_with_no_stamina_or_a_zero_level_does_not_crash(make_explorer):
    """Edge values from hand-tuned configs stay inside the rules."""
    assert rules.tiredness(
        make_explorer(10, stats_now={"stamina": 0}), CONFIG
    ) == pytest.approx(0.4)
    checkpoint = {"recommended": {"strength": 0}, "damage": 1}
    assert rules.readiness(make_explorer(10), checkpoint, CONFIG) == 1.0
    assert rules.readiness(make_explorer(10), {"recommended": {}}, CONFIG) == 1.0


def test_rare_results_are_scaled_down_to_fit_what_is_left(make_explorer):
    """If breakthrough and wild mate would add up past the survivors, both shrink."""
    config = copy.deepcopy(CONFIG)
    flat = {"shape": "linear", "x0": 0, "y0": 0.9, "x1": 1, "y1": 0.9}
    config["expeditions"]["breakthrough"]["curve"] = flat
    config["expeditions"]["odds"]["wild_mate_curve"] = flat
    odds = rules.checkpoint_odds(
        make_explorer(10), rules.checkpoint_at(WOODS, 1, config), 4, config
    )
    assert odds[GREW] == pytest.approx(0.0)
    assert odds[BREAKTHROUGH] == pytest.approx(odds[WILD_MATE])
    assert sum(odds.values()) == pytest.approx(1.0)


def test_the_default_config_has_no_wild_mates_yet(make_explorer):
    """Until wild blobs are specified, no trip ends in a wild mate."""
    checkpoint = rules.checkpoint_at(WOODS, 1, DEFAULT_CONFIG)
    odds = rules.checkpoint_odds(make_explorer(30), checkpoint, 4, DEFAULT_CONFIG)
    assert odds[WILD_MATE] == 0


class FixedDraws(random.Random):
    """A generator that hands out the given draws in order."""

    def __init__(self, *draws):
        super().__init__(0)
        self.draws = list(draws)

    def random(self):
        """The next given draw."""
        return self.draws.pop(0)


def test_checkpoint_numbers_outside_the_biome_are_refused():
    """Checkpoint 0 must not quietly mean the last one."""
    for number in (0, -1, 4):
        with pytest.raises(ValueError):
            rules.checkpoint_at(WOODS, number, CONFIG)


def test_the_default_numbers_give_the_documented_odds(make_explorer):
    """The tuned defaults for a rested blob.

    About 21% death at checkpoint 1 for a founder (stats 10), 13% for a blob
    exactly at the level (12), 3% at 30% above it, and 27% at checkpoint 2.
    """
    assert _odds(make_explorer(10), 1)[DIED] == pytest.approx(0.211, abs=5e-3)
    assert _odds(make_explorer(12), 1)[DIED] == pytest.approx(0.130, abs=5e-3)
    assert _odds(make_explorer(15.6), 1)[DIED] == pytest.approx(0.033, abs=5e-3)
    assert _odds(make_explorer(10), 2)[DIED] == pytest.approx(0.275, abs=5e-3)


def test_a_hazard_counts_half_as_much_as_a_base_stat(make_explorer):
    """Meeting both base stats but lacking the hazard gives (1 + 1 + 0) / 2.5."""
    blob = make_explorer(13)
    checkpoint = rules.checkpoint_at(WOODS, 2, CONFIG)
    assert rules.readiness(blob, checkpoint, CONFIG) == pytest.approx(0.8)


def test_the_default_healing_and_recovery_rates(make_explorer):
    """One game hour heals 0.0828 of Health 10, half as fast again with Regen 5."""
    hurt = make_explorer(10, health_now=1)
    assert rules.heal(hurt, 3600, CONFIG) == pytest.approx(1.0828)
    regen = make_explorer(10, health_now=1, stats_now={"regen": 5})
    assert rules.heal(regen, 3600, CONFIG) == pytest.approx(1 + 0.0828 * 1.5)
    home = make_explorer(10, fatigue=5, location="home")
    assert rules.recover(home, 3600, CONFIG) == pytest.approx(3.2)
    resting = make_explorer(10, fatigue=5, location="resting")
    assert rules.recover(resting, 3600, CONFIG) == pytest.approx(4.496)


def test_rank_relief_alone_softens_only_a_shortfall(make_explorer):
    """Rule 3 without the rank death curve: rank helps a weak blob only."""
    config = copy.deepcopy(CONFIG)
    config["expeditions"]["odds"]["rank_death_curve"] = {
        "shape": "linear",
        "x0": 0,
        "y0": 1.0,
        "x1": 1,
        "y1": 1.0,
    }
    checkpoint = rules.checkpoint_at(WOODS, 1, config)

    def died(blob):
        return rules.checkpoint_odds(blob, checkpoint, 4, config)[DIED]

    assert died(make_explorer(6, rank="master")) < died(make_explorer(6))
    assert died(make_explorer(20, rank="master")) == died(make_explorer(20))


def test_tiredness_scales_rare_results_but_not_their_readiness(make_explorer):
    """Rule 5: a tired blob's breakthrough is the fresh one's times (1 - tiredness)."""
    fresh = _odds(make_explorer(10))
    tired_blob = make_explorer(10, fatigue=10)
    tired = _odds(tired_blob)
    alive_ratio = (1 - tired[DIED]) / (1 - fresh[DIED])
    expected = (1 - rules.tiredness(tired_blob, CONFIG)) * alive_ratio
    assert tired[BREAKTHROUGH] / fresh[BREAKTHROUGH] == pytest.approx(expected)


def test_a_death_roll_takes_all_the_health(make_explorer):
    """A blob the roll kills loses exactly its health_now."""
    checkpoint = rules.checkpoint_at(WOODS, 1, CONFIG)
    outcome = rules.face_checkpoint(
        make_explorer(10), checkpoint, 4, CONFIG, FixedDraws(0.0, 0.5, 0.5)
    )
    assert outcome == {"result": DIED, "damage": 10}


def test_a_spared_healthy_blob_takes_some_damage(make_explorer):
    """A spared blob keeps its result and loses some, not all, health."""
    checkpoint = rules.checkpoint_at(WOODS, 1, CONFIG)
    outcome = rules.face_checkpoint(
        make_explorer(10), checkpoint, 4, CONFIG, FixedDraws(0.999, 0.5, 0.5)
    )
    assert outcome["result"] == GREW
    assert 0 < outcome["damage"] < 10


def test_a_dodge_saves_a_blob_on_its_last_health(make_explorer):
    """Avoiding all damage lets a nearly dead blob live (rule 7)."""
    checkpoint = rules.checkpoint_at(WOODS, 3, CONFIG)
    blob = make_explorer(10, health_now=0.01, stats_now={"evasion": 30})
    outcome = rules.face_checkpoint(
        blob, checkpoint, 4, CONFIG, FixedDraws(0.999, 0.0, 0.5)
    )
    assert outcome == {"result": GREW, "damage": 0.0}


def test_each_rolling_function_makes_its_documented_draws(make_explorer):
    """face_checkpoint 3 draws, checkpoint_damage 2, travel_seconds 1."""
    checkpoint = rules.checkpoint_at(WOODS, 3, CONFIG)
    calls = (
        (
            lambda rng: rules.face_checkpoint(
                make_explorer(10), checkpoint, 4, CONFIG, rng
            ),
            3,
        ),
        (
            lambda rng: rules.checkpoint_damage(
                make_explorer(10), checkpoint, CONFIG, rng
            ),
            2,
        ),
        (
            lambda rng: rules.travel_seconds(
                make_explorer(10), checkpoint, CONFIG, rng
            ),
            1,
        ),
    )
    for call, draws in calls:
        rng, reference = random.Random(5), random.Random(5)
        call(rng)
        for _ in range(draws):
            reference.random()
        assert rng.random() == reference.random()
