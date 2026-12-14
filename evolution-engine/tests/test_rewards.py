"""Tests for what a blob gains on an expedition (docs/game-spec.md section 12).

The numbers are the default config's. Each test names the spec rule it checks.
"""

import copy
import random

import pytest

from engine.config import DEFAULT_CONFIG
from expeditions import rewards, rules
from expeditions.curves import evaluate

CONFIG = DEFAULT_CONFIG
WOODS = "whispering_woods"


class CountingRandom(random.Random):
    """A seeded generator that counts its draws."""

    def __init__(self, seed=0, value=None):
        super().__init__(seed)
        self.draws = 0
        self.value = value

    def random(self):
        """One draw, or the fixed value when one was given."""
        self.draws += 1
        drawn = super().random()
        return drawn if self.value is None else self.value


def _checkpoint(number):
    """A Whispering Woods checkpoint from the default config."""
    return rules.checkpoint_at(WOODS, number, CONFIG)


def _growth(blob, number=1, breakthrough=False, seed=3):
    """Stat growth at a checkpoint with a fixed seed."""
    return rewards.stat_growth(
        blob, _checkpoint(number), CONFIG, random.Random(seed), breakthrough
    )


def test_growth_covers_only_the_tested_stats(make_explorer):
    """Checkpoint 1 tests strength and speed, so only they grow."""
    assert set(_growth(make_explorer(10))) == {"strength", "speed"}


def test_a_stat_below_the_checkpoint_grows_more(make_explorer):
    """Rules 1 and 2: a weak blob learns more than a strong one."""
    weak = _growth(make_explorer(6))
    strong = _growth(make_explorer(20))
    assert weak["strength"] > strong["strength"] > 0


def test_children_grow_faster(make_explorer):
    """Rule 9: a child grows by child_factor more."""
    adult = _growth(make_explorer(10))
    child = _growth(make_explorer(10, life_stage="child"))
    factor = CONFIG["expeditions"]["growth"]["child_factor"]
    assert child["strength"] == pytest.approx(adult["strength"] * factor)


def test_a_breakthrough_multiplies_the_growth(make_explorer):
    """Rule 2: a breakthrough is a big jump."""
    normal = _growth(make_explorer(10))
    jump = _growth(make_explorer(10), breakthrough=True)
    factor = CONFIG["expeditions"]["breakthrough"]["jump_factor"]
    assert jump["speed"] == pytest.approx(normal["speed"] * factor)


def test_growth_stays_within_the_spread(make_explorer):
    """The spread moves growth at most spread up or down."""
    blob = make_explorer(12)
    checkpoint = _checkpoint(1)
    growth = CONFIG["expeditions"]["growth"]
    middle = 12 * evaluate(growth["curve"], 1.0)
    for value in (0.0, 0.999):
        gains = rewards.stat_growth(
            blob, checkpoint, CONFIG, CountingRandom(value=value)
        )
        assert abs(gains["strength"] / middle - 1) <= growth["spread"] + 1e-9


def test_a_missing_evolved_stat_does_not_grow_but_still_draws(make_explorer):
    """A blob without physical resistance gets no growth for it, same draw count."""
    lacking = CountingRandom()
    gains = rewards.stat_growth(make_explorer(10), _checkpoint(2), CONFIG, lacking)
    assert "physical_resistance" not in gains
    having = CountingRandom()
    blob = make_explorer(10, stats_now={"physical_resistance": 3})
    gains = rewards.stat_growth(blob, _checkpoint(2), CONFIG, having)
    assert gains["physical_resistance"] > 0
    assert lacking.draws == having.draws == 3


def test_next_rank_moves_up_one_and_stops_at_grandmaster():
    """Section 10: one rank per breakthrough, none above Grandmaster."""
    assert rewards.next_rank("rookie") == "experienced"
    assert rewards.next_rank("master") == "grandmaster"
    assert rewards.next_rank("grandmaster") == "grandmaster"


def test_a_hazard_can_give_its_evolved_stat(make_explorer):
    """Rule 6: surviving a hazard without its stat may give the stat."""
    gained = rewards.new_evolved_stats(
        make_explorer(10), _checkpoint(2), 1, CONFIG, CountingRandom(value=0.0)
    )
    start = CONFIG["expeditions"]["evolved"]["start_value"]
    assert gained == {"physical_resistance": start}


def test_a_high_draw_gives_nothing(make_explorer):
    """The gain chance is a chance, not a certainty."""
    gained = rewards.new_evolved_stats(
        make_explorer(10), _checkpoint(3), 1, CONFIG, CountingRandom(value=0.99)
    )
    assert not gained


def test_no_evolved_stat_at_the_first_checkpoint(make_explorer):
    """The first checkpoint has no hazards, so it gives no evolved stat."""
    gained = rewards.new_evolved_stats(
        make_explorer(10), _checkpoint(1), 1, CONFIG, CountingRandom(value=0.0)
    )
    assert not gained


def test_a_stat_the_blob_has_is_not_given_again(make_explorer):
    """A blob that already has a hazard's stat gains nothing new for it."""
    blob = make_explorer(10, stats_now={"physical_resistance": 3})
    gained = rewards.new_evolved_stats(
        blob, _checkpoint(2), 1, CONFIG, CountingRandom(value=0.0)
    )
    assert not gained


def test_near_death_gives_regen(make_explorer):
    """Section 4: a blob brought down to 30% of its Health gains Regen."""
    gained = rewards.new_evolved_stats(
        make_explorer(10), _checkpoint(1), 7, CONFIG, CountingRandom(value=0.5)
    )
    assert gained == {"regen": CONFIG["expeditions"]["evolved"]["start_value"]}


def test_a_light_hit_gives_no_regen(make_explorer):
    """Damage that leaves more than the share gives no Regen."""
    gained = rewards.new_evolved_stats(
        make_explorer(10), _checkpoint(1), 6, CONFIG, CountingRandom(value=0.0)
    )
    assert not gained


def test_evolved_stats_always_draw_five_times(make_explorer):
    """One draw per evolved stat, whatever the checkpoint and the blob."""
    for number in (1, 2, 3):
        counter = CountingRandom()
        rewards.new_evolved_stats(
            make_explorer(10), _checkpoint(number), 0, CONFIG, counter
        )
        assert counter.draws == 5


def _gains(blob, result, damage=1.0, number=2, value=0.0):
    """checkpoint_gains for a result, with every draw set to `value`."""
    counter = CountingRandom(value=value)
    outcome = {"result": result, "damage": damage}
    gains = rewards.checkpoint_gains(
        blob, _checkpoint(number), outcome, CONFIG, counter
    )
    return gains, counter.draws


def test_a_dead_blob_gains_nothing(make_explorer):
    """A blob that dies gains nothing and keeps its rank."""
    gains, _ = _gains(make_explorer(10), rules.DIED, damage=10)
    assert gains == {"gains": {}, "rank": "rookie"}


def test_a_blob_that_grew_gains_stats_and_keeps_its_rank(make_explorer):
    """Grew: growth plus any new evolved stat, same rank."""
    gains, _ = _gains(make_explorer(10), rules.GREW)
    assert set(gains["gains"]) == {"strength", "speed", "physical_resistance"}
    assert gains["rank"] == "rookie"


def test_a_breakthrough_moves_up_a_rank_and_grows_more(make_explorer):
    """Breakthrough: bigger growth and one rank up."""
    grew, _ = _gains(make_explorer(10), rules.GREW)
    jump, _ = _gains(make_explorer(10), rules.BREAKTHROUGH)
    assert jump["rank"] == "experienced"
    assert jump["gains"]["strength"] > grew["gains"]["strength"]


def test_a_wild_mate_gives_only_evolved_stats(make_explorer):
    """Wild mate: no growth, but a hazard's stat can still be gained."""
    gains, _ = _gains(make_explorer(10), rules.WILD_MATE)
    assert gains == {"gains": {"physical_resistance": 3}, "rank": "rookie"}


def test_every_result_makes_the_same_draws(make_explorer):
    """The draw count never depends on the result."""
    counts = {
        _gains(make_explorer(10), result)[1]
        for result in (rules.DIED, rules.GREW, rules.BREAKTHROUGH, rules.WILD_MATE)
    }
    assert counts == {3 + 5}


def test_inputs_are_not_changed(make_explorer):
    """The reward functions are pure."""
    blob = make_explorer(10)
    before = copy.deepcopy(blob)
    _gains(blob, rules.BREAKTHROUGH)
    assert blob == before


def test_stamina_grows_with_each_checkpoint_cleared(make_explorer):
    """Rule 5: deeper trips build more Stamina."""
    per = CONFIG["expeditions"]["stamina"]["per_checkpoint"]
    blob = make_explorer(10)
    assert rewards.stamina_growth(blob, 3, "came_home", CONFIG) == pytest.approx(
        3 * per
    )
    assert rewards.stamina_growth(blob, 0, "came_home", CONFIG) == 0


def test_setting_off_home_exhausted_gives_a_share(make_explorer):
    """Rule 5: a blob that set off home at its limit gains only exhausted_factor."""
    settings = CONFIG["expeditions"]["stamina"]
    gain = rewards.stamina_growth(make_explorer(10), 2, "came_home", CONFIG, True)
    expected = 2 * settings["per_checkpoint"] * settings["exhausted_factor"]
    assert gain == pytest.approx(expected)


def test_a_wild_mate_trip_counts_in_full(make_explorer):
    """A wild mate trip is not cut like an exhausted one."""
    full = rewards.stamina_growth(make_explorer(10), 2, "came_home", CONFIG)
    mate = rewards.stamina_growth(make_explorer(10), 2, "wild_mate", CONFIG)
    assert mate == full


class SequenceRandom(random.Random):
    """A generator that hands out the given draws in order."""

    def __init__(self, *draws):
        super().__init__(0)
        self.draws = list(draws)

    def random(self):
        """The next given draw."""
        return self.draws.pop(0)


def test_growth_draws_follow_the_table_order_not_the_config_order(make_explorer):
    """Checkpoint 3 lists physical_resistance before evasion; draws go evasion first."""
    blob = make_explorer(10, stats_now={"evasion": 3, "physical_resistance": 3})
    checkpoint = _checkpoint(3)
    assert list(checkpoint["recommended"]).index("physical_resistance") < list(
        checkpoint["recommended"]
    ).index("evasion")
    # strength, speed, evasion, physical_resistance
    gains = rewards.stat_growth(
        blob, checkpoint, CONFIG, SequenceRandom(0.5, 0.5, 0.0, 1.0)
    )
    growth = CONFIG["expeditions"]["growth"]

    def exact(stat, draw):
        recommended = checkpoint["recommended"][stat]
        middle = recommended * evaluate(growth["curve"], 3 / recommended)
        return middle * (1 + growth["spread"] * (2 * draw - 1))

    assert gains["evasion"] == pytest.approx(exact("evasion", 0.0))
    assert gains["physical_resistance"] == pytest.approx(
        exact("physical_resistance", 1.0)
    )


def test_a_child_breakthrough_multiplies_both_factors(make_explorer):
    """Child factor and jump factor stack."""
    adult = _growth(make_explorer(10))
    child = _growth(make_explorer(10, life_stage="child"), breakthrough=True)
    settings = CONFIG["expeditions"]
    factor = (
        settings["growth"]["child_factor"] * settings["breakthrough"]["jump_factor"]
    )
    assert child["strength"] == pytest.approx(adult["strength"] * factor)


def test_the_same_seed_gives_the_same_gains(make_explorer):
    """Rule 10: a seed repeats exactly."""
    outcome = {"result": "grew", "damage": 2.0}
    first, second = (
        rewards.checkpoint_gains(
            make_explorer(10), _checkpoint(2), outcome, CONFIG, random.Random(9)
        )
        for _ in range(2)
    )
    assert first == second


def test_a_draw_equal_to_the_gain_chance_gives_nothing(make_explorer):
    """The gain chance is strict: a draw of exactly the chance misses."""
    chance = CONFIG["expeditions"]["evolved"]["gain_chance"]
    gained = rewards.new_evolved_stats(
        make_explorer(10), _checkpoint(2), 1, CONFIG, CountingRandom(value=chance)
    )
    assert not gained


def test_regen_edge_cases(make_explorer):
    """No Regen for a blob that has it, or with no damage; exactly the share gives it."""
    start = CONFIG["expeditions"]["evolved"]["start_value"]
    has_regen = make_explorer(10, stats_now={"regen": 2})
    assert not rewards.new_evolved_stats(
        has_regen, _checkpoint(1), 8, CONFIG, CountingRandom(value=0.0)
    )
    low = make_explorer(10, health_now=1)
    assert not rewards.new_evolved_stats(
        low, _checkpoint(1), 0, CONFIG, CountingRandom(value=0.0)
    )
    exactly = rewards.new_evolved_stats(
        make_explorer(10), _checkpoint(1), 7, CONFIG, CountingRandom(value=0.99)
    )
    assert exactly == {"regen": start}


def test_regen_as_a_hazard_and_a_near_death_takes_the_larger_chance(make_explorer):
    """A draw above gain_chance still gives Regen when the blob nearly died."""
    checkpoint = {"recommended": {"strength": 10, "regen": 2}}
    gained = rewards.new_evolved_stats(
        make_explorer(10), checkpoint, 8, CONFIG, CountingRandom(value=0.9)
    )
    assert gained == {"regen": CONFIG["expeditions"]["evolved"]["start_value"]}


def test_a_blob_with_no_health_does_not_crash(make_explorer):
    """Health 0 with no damage is simply not a near death."""
    blob = make_explorer(10, stats_now={"health": 0}, health_now=0)
    assert not rewards.new_evolved_stats(
        blob, _checkpoint(1), 0, CONFIG, CountingRandom(value=0.0)
    )


def test_a_zero_level_still_draws_but_gives_no_growth(make_explorer):
    """A recommended level of 0 keeps the draw count and gives nothing."""
    counter = CountingRandom()
    checkpoint = {"recommended": {"strength": 0, "speed": 10}}
    gains = rewards.stat_growth(make_explorer(10), checkpoint, CONFIG, counter)
    assert set(gains) == {"speed"}
    assert counter.draws == 2


def test_a_grandmaster_breakthrough_keeps_the_rank(make_explorer):
    """There is no rank above Grandmaster."""
    gains, _ = _gains(make_explorer(10, rank="grandmaster"), "breakthrough")
    assert gains["rank"] == "grandmaster"


def test_an_unknown_result_is_refused(make_explorer):
    """A typo in a result must not pass as grew."""
    with pytest.raises(ValueError):
        _gains(make_explorer(10), "grewn")


def test_a_dead_blob_gains_no_stamina(make_explorer):
    """Stamina growth is for living blobs."""
    assert rewards.stamina_growth(make_explorer(10), 2, "died", CONFIG) == 0
