"""Tests for what a child inherits by blend, throwback and big mutation."""

import random

import pytest

from genes import table
from genes.inheritance import BLEND, MUTATION, THROWBACK, inherit, pick_way

SEEDS = range(50)


def wheel_distance(first, second):
    """How far apart two hues are, going the shorter way round."""
    gap = abs(first - second) % 360
    return min(gap, 360 - gap)


# Picking the way


@pytest.mark.parametrize("way", [BLEND, THROWBACK, MUTATION])
def test_pick_way_gives_the_only_way_with_any_odds(way):
    """When one way has all the odds, it is always picked."""
    odds = {name: int(name == way) for name in (BLEND, THROWBACK, MUTATION)}
    assert {pick_way(odds, random.Random(seed)) for seed in SEEDS} == {way}


def test_pick_way_follows_the_odds():
    """Blend is the usual way and a big mutation is rare."""
    odds = {"blend": 90, "throwback": 8, "mutation": 2}
    rng = random.Random(1)
    picks = [pick_way(odds, rng) for _ in range(2000)]
    assert picks.count(BLEND) > picks.count(THROWBACK) > picks.count(MUTATION) > 0


# Blend


def test_blend_is_near_the_average_of_the_parents(make_blob, make_config):
    """A blended stat lands within the spread of the parents' average."""
    parents = (make_blob(base={"strength": 10}), make_blob(base={"strength": 20}))
    config = make_config(way=BLEND, blend_spread=0.05)
    values = set()
    for seed in SEEDS:
        child = inherit(parents, [], config, random.Random(seed))
        assert child["base"]["strength"] == pytest.approx(15, abs=0.75)
        assert not child["mutations"]
        values.add(child["base"]["strength"])
    assert len(values) > 1


def test_blend_with_no_spread_is_the_exact_average(make_blob, make_config):
    """With the spread at zero a blend is exactly the average."""
    parents = (make_blob(base={"speed": 4}), make_blob(base={"speed": 9}))
    config = make_config(way=BLEND, blend_spread=0.0)
    child = inherit(parents, [], config, random.Random(1))
    assert child["base"]["speed"] == 6.5


def test_blend_of_whole_genes_stays_whole_and_between_the_parents(
    make_blob, make_config
):
    """Two and three eyes give two or three eyes, never two and a half."""
    parents = (make_blob(genes={"eyes": 2}), make_blob(genes={"eyes": 3}))
    config = make_config(way=BLEND)
    seen = set()
    for seed in SEEDS:
        eyes = inherit(parents, [], config, random.Random(seed))["genes"]["eyes"]
        assert isinstance(eyes, int)
        seen.add(eyes)
    assert seen == {2, 3}


def test_blend_of_whole_genes_stays_inside_the_range(make_blob, make_config):
    """A blend never leaves the gene's range, even at its edge."""
    parents = (
        make_blob(genes={"legs": 8, "spikes": 0}),
        make_blob(genes={"legs": 8, "spikes": 0}),
    )
    config = make_config(way=BLEND, blend_spread=0.3)
    for seed in SEEDS:
        genes = inherit(parents, [], config, random.Random(seed))["genes"]
        assert 0 <= genes["legs"] <= 8
        assert 0 <= genes["spikes"] <= 12


def test_hue_blends_across_zero_degrees(make_blob, make_config):
    """Two reds either side of 0 degrees give a red, not the opposite colour."""
    parents = (make_blob(genes={"hue": 350}), make_blob(genes={"hue": 10}))
    config = make_config(way=BLEND, blend_spread=0.05)
    for seed in SEEDS:
        hue = inherit(parents, [], config, random.Random(seed))["genes"]["hue"]
        assert 0 <= hue < 360
        assert wheel_distance(hue, 0) <= 18


def test_hue_blends_to_the_middle_of_nearby_colours(make_blob, make_config):
    """Hues of 100 and 140 give exactly 120 when the spread is zero."""
    parents = (make_blob(genes={"hue": 140}), make_blob(genes={"hue": 100}))
    config = make_config(way=BLEND, blend_spread=0.0)
    child = inherit(parents, [], config, random.Random(1))
    assert child["genes"]["hue"] == 120


def test_opposite_hues_blend_to_either_side(make_blob, make_config):
    """Hues exactly opposite each other can meet on either side of the wheel."""
    parents = (make_blob(genes={"hue": 0}), make_blob(genes={"hue": 180}))
    config = make_config(way=BLEND, blend_spread=0.0)
    hues = {
        inherit(parents, [], config, random.Random(seed))["genes"]["hue"]
        for seed in SEEDS
    }
    assert hues == {90, 270}


def test_usual_word_gene_copies_one_parent(make_blob, make_config):
    """A word gene is not averaged: the child copies one parent's value."""
    parents = (
        make_blob(genes={"shape": "mound", "element": "frost"}),
        make_blob(genes={"shape": "dome", "element": "storm"}),
    )
    config = make_config(way=BLEND)
    shapes, elements = set(), set()
    for seed in SEEDS:
        child = inherit(parents, [], config, random.Random(seed))
        shapes.add(child["genes"]["shape"])
        elements.add(child["genes"]["element"])
        assert not child["mutations"]
    assert shapes == {"mound", "dome"}
    assert elements == {"frost", "storm"}


# Throwback


def test_throwback_copies_a_parent_exactly(make_blob, make_config):
    """With no grandparents, a throwback is a copy of one parent's value."""
    parents = (
        make_blob(
            genes={"hue": 30, "legs": 1, "element": "moon", "pattern": 3},
            base={"strength": 10},
            hidden={"luck": 2},
        ),
        make_blob(
            genes={"hue": 200, "legs": 7, "element": "cake", "pattern": 8},
            base={"strength": 20},
            hidden={"luck": 9},
        ),
    )
    config = make_config(way=THROWBACK, grandparent_chance=1.0)
    for seed in SEEDS:
        child = inherit(parents, [], config, random.Random(seed))
        assert child["genes"]["hue"] in (30, 200)
        assert child["genes"]["legs"] in (1, 7)
        assert child["genes"]["element"] in ("moon", "cake")
        assert child["genes"]["pattern"] in (3, 8)
        assert child["base"]["strength"] in (10, 20)
        assert child["hidden"]["luck"] in (2, 9)
        assert not child["mutations"]


def test_throwback_can_copy_a_grandparent(make_blob, make_config):
    """A throwback sometimes reaches back to a grandparent's value."""
    parents = (make_blob(), make_blob())
    grandparent = make_blob(
        genes={"hue": 300, "spikes": 11, "shape": "dome", "element": "galaxy"},
        base={"health": 42},
        hidden={"fertility": 1},
    )
    config = make_config(way=THROWBACK, grandparent_chance=1.0)
    child = inherit(parents, [grandparent], config, random.Random(1))
    assert child["genes"]["hue"] == 300
    assert child["genes"]["spikes"] == 11
    assert child["genes"]["shape"] == "dome"
    assert child["genes"]["element"] == "galaxy"
    assert child["base"]["health"] == 42
    assert child["hidden"]["fertility"] == 1
    assert not child["mutations"]


def test_throwback_usually_copies_a_parent(make_blob, make_config):
    """When the grandparent chance is zero, grandparents are never copied."""
    parents = (make_blob(), make_blob())
    grandparent = make_blob(genes={"element": "galaxy"}, base={"health": 42})
    config = make_config(way=THROWBACK, grandparent_chance=0.0)
    for seed in SEEDS:
        child = inherit(parents, [grandparent], config, random.Random(seed))
        assert child["genes"]["element"] == "classic"
        assert child["base"]["health"] == 10


# Big mutation


def test_big_mutation_jumps_a_stat_above_both_parents(make_blob, make_config):
    """A mutated stat is well above the higher parent, and is recorded."""
    parents = (make_blob(base={"strength": 10}), make_blob(base={"strength": 20}))
    config = make_config(way=MUTATION, mutation_jump=0.5)
    child = inherit(parents, [], config, random.Random(1))
    assert child["base"]["strength"] == 30
    assert set(table.BASE_STATS) <= set(child["mutations"])


def test_big_mutation_of_a_whole_gene_jumps_inside_its_range(make_blob, make_config):
    """Legs jump by half their range, and stay a whole number."""
    parents = (make_blob(genes={"legs": 2}), make_blob(genes={"legs": 3}))
    config = make_config(way=MUTATION, mutation_jump=0.5)
    child = inherit(parents, [], config, random.Random(1))
    assert child["genes"]["legs"] == 7
    assert isinstance(child["genes"]["legs"], int)
    assert "legs" in child["mutations"]


def test_small_jump_still_adds_at_least_one_to_a_whole_gene(make_blob, make_config):
    """A mutated whole gene is at least one more than the higher parent."""
    parents = (make_blob(genes={"eyes": 2}), make_blob(genes={"eyes": 2}))
    config = make_config(way=MUTATION, mutation_jump=0.01)
    child = inherit(parents, [], config, random.Random(1))
    assert child["genes"]["eyes"] == 3
    assert "eyes" in child["mutations"]


def test_gene_at_its_maximum_cannot_mutate(make_blob, make_config):
    """With no room to jump, the gene is decided the usual way and not recorded."""
    parents = (make_blob(genes={"eyes": 5}), make_blob(genes={"eyes": 5}))
    config = make_config(way=MUTATION)
    for seed in SEEDS:
        child = inherit(parents, [], config, random.Random(seed))
        assert child["genes"]["eyes"] in (4, 5)
        assert "eyes" not in child["mutations"]


def test_big_mutation_shifts_the_hue_far_round_the_wheel(make_blob, make_config):
    """A mutated hue is far from both parents, and is recorded."""
    parents = (make_blob(genes={"hue": 100}), make_blob(genes={"hue": 140}))
    config = make_config(way=MUTATION, mutation_jump=0.5)
    child = inherit(parents, [], config, random.Random(1))
    assert child["genes"]["hue"] == 300
    assert "hue" in child["mutations"]


def test_big_mutation_of_a_word_gene_picks_a_different_value(make_blob, make_config):
    """A mutated word gene is a value neither parent has."""
    parents = (
        make_blob(genes={"shape": "mound", "element": "classic"}),
        make_blob(genes={"shape": "mound", "element": "frost"}),
    )
    config = make_config(way=MUTATION)
    elements = set()
    for seed in SEEDS:
        child = inherit(parents, [], config, random.Random(seed))
        assert child["genes"]["shape"] == "dome"
        assert child["genes"]["element"] in table.ELEMENTS
        assert child["genes"]["element"] not in ("classic", "frost")
        assert {"shape", "element"} <= set(child["mutations"])
        elements.add(child["genes"]["element"])
    assert len(elements) > 1


def test_word_gene_with_no_other_value_cannot_mutate(make_blob, make_config):
    """When the parents hold every shape, the child copies one of them."""
    parents = (make_blob(genes={"shape": "mound"}), make_blob(genes={"shape": "dome"}))
    config = make_config(way=MUTATION)
    for seed in SEEDS:
        child = inherit(parents, [], config, random.Random(seed))
        assert child["genes"]["shape"] in ("mound", "dome")
        assert "shape" not in child["mutations"]


# Evolved stats


def test_child_has_no_evolved_stat_that_neither_parent_has(make_blob, make_config):
    """Without a big mutation, a child cannot gain a stat its parents lack."""
    parents = (make_blob(), make_blob())
    for way in (BLEND, THROWBACK):
        child = inherit(parents, [], make_config(way=way), random.Random(1))
        assert not child["evolved"]


def test_grandparents_evolved_stat_skips_a_generation_only_by_mutation(
    make_blob, make_config
):
    """A throwback cannot bring back a stat that neither parent has."""
    parents = (make_blob(), make_blob())
    grandparent = make_blob(evolved={"regen": 9})
    config = make_config(way=THROWBACK, grandparent_chance=1.0)
    child = inherit(parents, [grandparent], config, random.Random(1))
    assert not child["evolved"]


def test_big_mutation_can_give_an_evolved_stat_neither_parent_has(
    make_blob, make_config
):
    """A big mutation is the one way to be born with a new evolved stat."""
    parents = (make_blob(), make_blob())
    config = make_config(way=MUTATION, evolved_mutation_value=5)
    child = inherit(parents, [], config, random.Random(1))
    assert child["evolved"] == {key: 5 for key in table.EVOLVED_STATS}
    assert set(table.EVOLVED_STATS) <= set(child["mutations"])


def test_evolved_stat_of_one_parent_passes_on_by_chance(make_blob, make_config):
    """The chance in the breeding settings decides whether it passes on."""
    parents = (make_blob(evolved={"regen": 8}), make_blob())
    never = make_config(way=BLEND, evolved_pass_chance=0.0)
    always = make_config(way=BLEND, evolved_pass_chance=1.0)
    sometimes = make_config(way=BLEND, evolved_pass_chance=0.5)
    passed = 0
    for seed in SEEDS:
        assert not inherit(parents, [], never, random.Random(seed))["evolved"]
        child = inherit(parents, [], always, random.Random(seed))
        assert child["evolved"] == {"regen": pytest.approx(8, abs=0.4)}
        passed += (
            "regen" in inherit(parents, [], sometimes, random.Random(seed))["evolved"]
        )
    assert 0 < passed < len(SEEDS)


def test_evolved_stat_of_both_parents_always_passes_on(make_blob, make_config):
    """When both parents have the stat, the chance does not apply."""
    parents = (make_blob(evolved={"evasion": 4}), make_blob(evolved={"evasion": 8}))
    config = make_config(way=BLEND, evolved_pass_chance=0.0, blend_spread=0.0)
    child = inherit(parents, [], config, random.Random(1))
    assert child["evolved"] == {"evasion": 6}


def test_inherited_evolved_stat_can_mutate_upward(make_blob, make_config):
    """An evolved stat a parent has can also take a big jump."""
    parents = (make_blob(evolved={"regen": 8}), make_blob())
    config = make_config(way=MUTATION, evolved_pass_chance=1.0, mutation_jump=0.5)
    child = inherit(parents, [], config, random.Random(1))
    assert child["evolved"]["regen"] == 12
    assert "regen" in child["mutations"]


# Hidden stats


def test_hidden_stats_stay_inside_their_ranges(make_blob, make_config):
    """Luck, Talent and Fertility never leave the ranges in the config."""
    parents = (
        make_blob(hidden={"luck": 10, "talent": 10, "fertility": 0}),
        make_blob(hidden={"luck": 10, "talent": 9, "fertility": 0}),
    )
    for way in (BLEND, MUTATION):
        config = make_config(way=way, luck_spread=0.5, talent_rank_bonus=3.0)
        for seed in SEEDS:
            hidden = inherit(parents, [], config, random.Random(seed))["hidden"]
            assert set(hidden) == set(table.HIDDEN_STATS)
            assert all(0 <= value <= 10 for value in hidden.values())


def test_luck_has_its_own_spread(make_blob, make_config):
    """Luck comes from both parents plus chance, set apart from other stats."""
    parents = (make_blob(hidden={"luck": 4}), make_blob(hidden={"luck": 6}))
    steady = make_config(way=BLEND, luck_spread=0.0, blend_spread=0.3)
    chancy = make_config(way=BLEND, luck_spread=0.3, blend_spread=0.0)
    lucks = set()
    for seed in SEEDS:
        assert inherit(parents, [], steady, random.Random(seed))["hidden"]["luck"] == 5
        child = inherit(parents, [], chancy, random.Random(seed))
        assert child["hidden"]["talent"] == 5
        assert child["hidden"]["luck"] == pytest.approx(5, abs=3)
        lucks.add(child["hidden"]["luck"])
    assert len(lucks) > 1


def test_talent_is_higher_when_the_parents_had_higher_ranks(make_blob, make_config):
    """The same roll gives more Talent to the child of higher-ranked parents."""
    config = make_config(way=BLEND, talent_rank_bonus=0.5)
    rookies = (make_blob(rank="rookie"), make_blob(rank="rookie"))
    masters = (make_blob(rank="master"), make_blob(rank="veteran"))
    low = inherit(rookies, [], config, random.Random(1))["hidden"]["talent"]
    high = inherit(masters, [], config, random.Random(1))["hidden"]["talent"]
    assert high - low == pytest.approx(0.5 * 4.5)


def test_talent_throwback_is_an_exact_copy_whatever_the_ranks(make_blob, make_config):
    """A throwback copies a parent's Talent exactly, with no rank bonus added."""
    parents = (
        make_blob(rank="grandmaster", hidden={"talent": 3}),
        make_blob(rank="master", hidden={"talent": 6}),
    )
    config = make_config(way=THROWBACK, talent_rank_bonus=0.5)
    talents = {
        inherit(parents, [], config, random.Random(seed))["hidden"]["talent"]
        for seed in SEEDS
    }
    assert talents == {3, 6}


def test_talent_bonus_is_kept_on_a_big_mutation(make_blob, make_config):
    """A mutated Talent still gets the bonus for the parents' ranks."""
    config = make_config(way=MUTATION, mutation_jump=0.1, talent_rank_bonus=0.5)
    rookies = (make_blob(rank="rookie"), make_blob(rank="rookie"))
    masters = (make_blob(rank="master"), make_blob(rank="master"))
    low = inherit(rookies, [], config, random.Random(1))["hidden"]["talent"]
    high = inherit(masters, [], config, random.Random(1))["hidden"]["talent"]
    assert low == 6
    assert high == 8.5


# The rest of the child


def test_child_is_one_generation_above_its_higher_parent(make_blob, make_config):
    """Generation counts from the parent with the higher number."""
    parents = (make_blob(generation=2), make_blob(generation=5))
    child = inherit(parents, [], make_config(), random.Random(1))
    assert child["generation"] == 6


def test_child_names_its_parents_and_is_born_a_rookie(make_blob, make_config):
    """Rank is never inherited, whatever the parents' ranks."""
    parents = (make_blob(rank="grandmaster"), make_blob(rank="master"))
    child = inherit(parents, [], make_config(), random.Random(1))
    assert child["parents"] == [parents[0]["_id"], parents[1]["_id"]]
    assert child["rank"] == "rookie"


def test_child_has_all_its_stats(make_blob, make_config):
    """Every child has the four base stats and the three hidden stats."""
    child = inherit((make_blob(), make_blob()), [], make_config(), random.Random(1))
    assert set(child["base"]) == set(table.BASE_STATS)
    assert set(child["hidden"]) == set(table.HIDDEN_STATS)


def test_stats_gained_on_expeditions_pass_on(make_blob, make_config):
    """Inheritance works on the parents' full-grown stats, however they got them."""
    parents = (make_blob(base={"stamina": 90}), make_blob(base={"stamina": 110}))
    config = make_config(way=BLEND, blend_spread=0.0)
    child = inherit(parents, [], config, random.Random(1))
    assert child["base"]["stamina"] == 100


def test_same_seed_gives_the_same_child(make_blob, make_config):
    """A seeded generator repeats an exact child, and another seed does not."""
    parents = (
        make_blob(genes={"hue": 20, "legs": 1}, evolved={"regen": 3}),
        make_blob(genes={"hue": 250, "legs": 8}, base={"speed": 30}),
    )
    config = make_config()
    first = inherit(parents, [], config, random.Random(11))
    again = inherit(parents, [], config, random.Random(11))
    other = inherit(parents, [], config, random.Random(12))
    assert first == again
    assert first != other


def test_inheritance_does_not_change_the_parents(make_blob, make_config):
    """Working out a child leaves the parents' own values alone."""
    parents = (make_blob(), make_blob(evolved={"regen": 3}))
    before = [dict(blob["genes"]) for blob in parents]
    child = inherit(parents, [], make_config(), random.Random(1))
    child["genes"]["hue"] = -1
    assert [blob["genes"] for blob in parents] == before
