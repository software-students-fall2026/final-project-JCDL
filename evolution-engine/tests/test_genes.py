"""Tests for the gene logic."""

from genes import GENE_RANGES, average_genes, breed, mutate, random_genes


def assert_in_range(genes):
    """Check that the genes are complete and every value is inside its range."""
    assert set(genes) == set(GENE_RANGES)
    for gene, (low, high) in GENE_RANGES.items():
        assert low <= genes[gene] <= high


def test_random_genes_are_in_range():
    """Random genes have every gene, each inside its range."""
    for _ in range(200):
        assert_in_range(random_genes())


def test_breed_takes_each_gene_from_a_parent():
    """Every gene of a child equals that gene in one of its two parents."""
    parent_a = {"hue": 10, "size": 30, "eyes": 1, "legs": 0, "spikes": 0}
    parent_b = {"hue": 300, "size": 100, "eyes": 5, "legs": 8, "spikes": 12}

    for _ in range(50):
        child = breed(parent_a, parent_b)
        for gene in GENE_RANGES:
            assert child[gene] in (parent_a[gene], parent_b[gene])


def test_mutate_without_luck_changes_nothing(monkeypatch):
    """When the random roll is above the mutation chance, the genes stay the same."""
    monkeypatch.setattr("genes.random.random", lambda: 0.99)
    genes = {"hue": 200, "size": 50, "eyes": 3, "legs": 4, "spikes": 6}

    assert mutate(genes) == genes


def test_mutate_stays_in_range(monkeypatch):
    """Even when every gene mutates, every value stays inside its range."""
    monkeypatch.setattr("genes.random.random", lambda: 0.0)
    lowest = {"hue": 0, "size": 30, "eyes": 1, "legs": 0, "spikes": 0}
    highest = {"hue": 359, "size": 100, "eyes": 5, "legs": 8, "spikes": 12}

    for _ in range(200):
        assert_in_range(mutate(lowest))
        assert_in_range(mutate(highest))


def test_mutate_does_not_change_the_original(monkeypatch):
    """Mutating returns new genes and leaves the genes it was given untouched."""
    monkeypatch.setattr("genes.random.random", lambda: 0.0)
    genes = {"hue": 200, "size": 50, "eyes": 3, "legs": 4, "spikes": 6}

    mutate(genes)

    assert genes == {"hue": 200, "size": 50, "eyes": 3, "legs": 4, "spikes": 6}


def test_average_genes():
    """The average is computed separately for every gene."""
    first = {"hue": 100, "size": 40, "eyes": 1, "legs": 2, "spikes": 0}
    second = {"hue": 200, "size": 60, "eyes": 4, "legs": 4, "spikes": 3}

    assert average_genes([first, second]) == {
        "hue": 150,
        "size": 50,
        "eyes": 2.5,
        "legs": 3,
        "spikes": 1.5,
    }
