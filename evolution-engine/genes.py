"""Gene logic for blobs: random genes, breeding and mutation."""

import random

GENE_RANGES = {
    "hue": (0, 359),
    "size": (30, 100),
    "eyes": (1, 5),
    "legs": (0, 8),
    "spikes": (0, 12),
}
MUTATION_CHANCE = 0.1


def random_genes():
    """Return genes with a random value for every gene."""
    genes = {}
    for gene, (low, high) in GENE_RANGES.items():
        genes[gene] = random.randint(low, high)
    return genes


def breed(parent_a, parent_b):
    """Return a child's genes, taking each gene from one of the two parents."""
    child = {}
    for gene in GENE_RANGES:
        child[gene] = random.choice([parent_a[gene], parent_b[gene]])
    return child


def mutate(genes):
    """Return a copy of the genes in which each gene had a small chance to change."""
    mutated = {}
    for gene, (low, high) in GENE_RANGES.items():
        value = genes[gene]
        if random.random() < MUTATION_CHANCE:
            biggest_step = max(1, (high - low) // 10)
            value = value + random.randint(-biggest_step, biggest_step)
            if gene == "hue":
                value = value % 360
            else:
                value = max(low, min(high, value))
        mutated[gene] = value
    return mutated


def average_genes(genes_list):
    """Return the average value of every gene across a list of genes."""
    averages = {}
    for gene in GENE_RANGES:
        total = sum(genes[gene] for genes in genes_list)
        averages[gene] = total / len(genes_list)
    return averages
