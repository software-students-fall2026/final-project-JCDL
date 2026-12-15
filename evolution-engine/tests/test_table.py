"""Tests for the gene table: its contents, and that it drives inheritance."""

import random

from genes import table
from genes.inheritance import KINDS, inherit


def test_table_lists_the_agreed_look_genes():
    """The look genes are the eight in docs/data-contract.md."""
    assert set(table.GENES) == {
        "hue",
        "eyes",
        "legs",
        "spikes",
        "shape",
        "element",
        "pattern",
        "sheen",
    }


def test_word_values_match_the_data_contract():
    """Shape and Element hold exactly the enum values of the contract."""
    assert set(table.SHAPES) == {"mound", "dome"}
    elements = (
        "classic blossom moon forest frost light galaxy shadow drippy storm cake"
        " bubble chick frog pumpkin lemon ember toadstool watermelon axolotl"
        " teacup sushi owl crystal ghost firefly dragon pirate robot witch"
        " butterfly rainbow unicorn royal astronaut"
    )
    assert table.ELEMENTS == tuple(elements.split())
    assert len(table.ELEMENTS) == 35
    assert table.GENES["shape"].choices == table.SHAPES
    assert table.GENES["element"].choices == table.ELEMENTS


def test_every_gene_has_a_kind_that_can_be_inherited():
    """Each row names a kind with a function, and each word gene has words."""
    for gene in table.GENES.values():
        assert gene.kind in KINDS
        assert bool(gene.choices) == (gene.kind == table.WORD)


def test_stat_keys_and_ranks_match_the_data_contract():
    """The stat keys and the order of the ranks are the contract's."""
    assert table.BASE_STATS == ("strength", "speed", "health", "stamina")
    evolved = "evasion heat_resistance poison_resistance physical_resistance regen"
    assert set(table.EVOLVED_STATS) == set(evolved.split())
    assert len(table.EVOLVED_STATS) == 5
    assert table.HIDDEN_STATS == ("luck", "talent", "fertility")
    assert table.RANKS[0] == "rookie"
    assert table.RANKS[-1] == "grandmaster"
    assert len(table.RANKS) == 7


def test_child_has_every_gene_in_the_table(make_blob, make_config):
    """A child gets one value for each row of the table, and nothing else."""
    child = inherit((make_blob(), make_blob()), [], make_config(), random.Random(1))
    assert set(child["genes"]) == set(table.GENES)


def test_adding_a_row_adds_the_gene_to_children(make_blob, make_config, monkeypatch):
    """A new gene needs one new row and no change to any function."""
    monkeypatch.setitem(table.GENES, "tails", table.Gene(table.WHOLE))
    monkeypatch.setitem(table.GENES, "mood", table.Gene(table.WORD, ("calm", "wild")))
    parents = (
        make_blob(genes={"tails": 2, "mood": "calm"}),
        make_blob(genes={"tails": 2, "mood": "calm"}),
    )
    child = inherit(parents, [], make_config(way="blend"), random.Random(1))
    assert child["genes"]["tails"] in (1, 2, 3)
    assert isinstance(child["genes"]["tails"], int)
    assert child["genes"]["mood"] == "calm"


def test_removing_a_row_removes_the_gene_from_children(
    make_blob, make_config, monkeypatch
):
    """A gene taken out of the table is no longer passed on."""
    monkeypatch.delitem(table.GENES, "sheen")
    monkeypatch.delitem(table.GENES, "pattern")
    child = inherit((make_blob(), make_blob()), [], make_config(), random.Random(1))
    assert "sheen" not in child["genes"]
    assert "pattern" not in child["genes"]
    assert set(child["genes"]) == set(table.GENES)
