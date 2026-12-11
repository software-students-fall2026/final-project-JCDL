"""What a child inherits from its parents: its look genes and its stats.

Each look gene and each stat is decided on its own, in one of three ways
(docs/game-spec.md, section 9): blend, throwback or big mutation.

Nothing here reads the clock or the database. Every roll comes from the random
generator the caller passes in, so the same seed always gives the same child.

Every tuning number is read from the config document:

- config["breeding"]: odds (with blend, throwback and mutation), blend_spread,
  luck_spread, grandparent_chance, mutation_jump, evolved_pass_chance,
  evolved_mutation_value and talent_rank_bonus.
- config["blobs"]: gene_ranges and hidden_ranges. Each maps a key to its
  lowest and highest value.
"""

import math
import random
from typing import NamedTuple

from genes import table

BLEND = "blend"
THROWBACK = "throwback"
MUTATION = "mutation"
WAYS = (BLEND, THROWBACK, MUTATION)


class Family(NamedTuple):
    """The two parents and the known grandparents, or one value from each."""

    parents: list
    grandparents: list


class Bounds(NamedTuple):
    """What a value may be: a lowest and highest number, or a set of words."""

    low: float = 0
    high: float | None = None
    choices: tuple = ()


class Roll(NamedTuple):
    """The breeding settings and the random generator, kept together."""

    settings: dict
    rng: random.Random


def pick_way(odds, rng):
    """Pick blend, throwback or mutation, weighted by the odds."""
    return rng.choices(WAYS, weights=[odds[way] for way in WAYS])[0]


def _values(family, group, key):
    """Collect one gene or stat from every family member that has it."""
    return Family(
        [blob[group][key] for blob in family.parents if key in blob[group]],
        [blob[group][key] for blob in family.grandparents if key in blob[group]],
    )


def _clamp(value, bounds):
    """Keep a number inside its bounds."""
    value = max(bounds.low, value)
    if bounds.high is not None:
        value = min(bounds.high, value)
    return value


def _span(bounds, value):
    """The size a spread or a jump is measured against.

    This is the width of the range when there is one. A stat has no range, so
    there it is the value itself.
    """
    if bounds.high is None:
        return value
    return bounds.high - bounds.low


def _throwback(values, roll):
    """Copy one ancestor's value: usually a parent's, sometimes a grandparent's."""
    chance = roll.settings["grandparent_chance"]
    if values.grandparents and roll.rng.random() < chance:
        return roll.rng.choice(values.grandparents)
    return roll.rng.choice(values.parents)


def _number(values, way, bounds, roll, spread=None):
    """Decide a plain number. Returns the value, and whether it mutated."""
    if way == THROWBACK:
        return _throwback(values, roll), False
    top = max(values.parents)
    if way == MUTATION:
        jump = roll.settings["mutation_jump"] * _span(bounds, top)
        jumped = _clamp(top + jump, bounds)
        if jumped > top:
            return jumped, True
    average = sum(values.parents) / len(values.parents)
    if spread is None:
        spread = roll.settings["blend_spread"]
    noise = roll.rng.uniform(-spread, spread) * _span(bounds, average)
    return _clamp(average + noise, bounds), False


def _whole(values, way, bounds, roll):
    """Decide a whole number. Returns the value, and whether it mutated."""
    value, mutated = _number(values, way, bounds, roll)
    if way == THROWBACK:
        return value, False
    if mutated:
        return math.ceil(value), True
    # Round up or down at random, so 2 and 3 eyes give either, not always 2.
    return _clamp(math.floor(value + roll.rng.random()), bounds), False


def _wheel(values, way, _bounds, roll):
    """Decide an angle on the colour wheel. Returns it, and whether it mutated.

    The blend goes halfway round the shorter side of the wheel, so two reds
    either side of 0 degrees give red, and colours never mix into brown.
    """
    if way == THROWBACK:
        return _throwback(values, roll), False
    first, second = values.parents[0], values.parents[-1]
    gap = (second - first) % table.WHEEL_SIZE
    half = table.WHEEL_SIZE / 2
    if gap > half or (gap == half and roll.rng.random() < 0.5):
        gap -= table.WHEEL_SIZE
    middle = first + gap / 2
    if way == MUTATION:
        shift = roll.settings["mutation_jump"] * table.WHEEL_SIZE
        if shift % table.WHEEL_SIZE:
            return (middle + shift) % table.WHEEL_SIZE, True
    spread = roll.settings["blend_spread"]
    noise = roll.rng.uniform(-spread, spread) * table.WHEEL_SIZE
    return (middle + noise) % table.WHEEL_SIZE, False


def _word(values, way, bounds, roll):
    """Decide a word. Returns the value, and whether it mutated."""
    if way == THROWBACK:
        return _throwback(values, roll), False
    if way == MUTATION:
        others = [word for word in bounds.choices if word not in values.parents]
        if others:
            return roll.rng.choice(others), True
    return roll.rng.choice(values.parents), False


# The function that decides each kind of look gene.
KINDS = {
    table.NUMBER: _number,
    table.WHOLE: _whole,
    table.WHEEL: _wheel,
    table.WORD: _word,
}


def _way(roll):
    """Pick the way for one gene or stat."""
    return pick_way(roll.settings["odds"], roll.rng)


def _inherit_genes(family, ranges, roll):
    """Decide every look gene in the table."""
    genes, mutations = {}, []
    for key, gene in table.GENES.items():
        bounds = Bounds(*ranges.get(key, ()))._replace(choices=gene.choices)
        decide = KINDS[gene.kind]
        genes[key], mutated = decide(
            _values(family, "genes", key), _way(roll), bounds, roll
        )
        if mutated:
            mutations.append(key)
    return genes, mutations


def _inherit_base(family, roll):
    """Decide the four base stats."""
    base, mutations = {}, []
    for key in table.BASE_STATS:
        values = _values(family, "base", key)
        base[key], mutated = _number(values, _way(roll), Bounds(), roll)
        if mutated:
            mutations.append(key)
    return base, mutations


def _inherit_evolved(family, roll):
    """Decide which evolved stats the child has, and their values.

    A child can inherit an evolved stat only from a parent that has it. A big
    mutation is the one way to be born with a stat neither parent has.
    """
    evolved, mutations = {}, []
    for key in table.EVOLVED_STATS:
        values = _values(family, "evolved", key)
        way = _way(roll)
        if not values.parents:
            if way == MUTATION:
                evolved[key] = roll.settings["evolved_mutation_value"]
                mutations.append(key)
            continue
        one_parent = len(values.parents) == 1
        if one_parent and roll.rng.random() >= roll.settings["evolved_pass_chance"]:
            continue
        evolved[key], mutated = _number(values, way, Bounds(), roll)
        if mutated:
            mutations.append(key)
    return evolved, mutations


def _inherit_hidden(family, ranges, roll):
    """Decide the three hidden stats, each kept inside its range.

    Luck has more chance in it, so its blend has its own, wider spread. Talent
    is higher when the parents had higher ranks, except on a throwback, which
    is an exact copy of an ancestor's value.
    """
    ranks = [table.RANKS.index(blob["rank"]) for blob in family.parents]
    rank_bonus = roll.settings["talent_rank_bonus"] * sum(ranks) / len(ranks)
    hidden, mutations = {}, []
    for key in table.HIDDEN_STATS:
        bounds = Bounds(*ranges[key])
        spread = roll.settings["luck_spread"] if key == "luck" else None
        way = _way(roll)
        values = _values(family, "hidden", key)
        value, mutated = _number(values, way, bounds, roll, spread)
        if key == "talent" and way != THROWBACK:
            value = _clamp(value + rank_bonus, bounds)
        hidden[key] = value
        if mutated:
            mutations.append(key)
    return hidden, mutations


def inherit(parents, grandparents, config, rng):
    """Work out what one child inherits from its two parents.

    parents is the two parent blobs and grandparents is the parents' own
    parents, as far as they are known. It is empty for the children of
    founders and wild blobs.

    Returns the child's genes, base, evolved, hidden, mutations, generation,
    parents and rank, as docs/data-contract.md stores them on a blob.
    """
    family = Family(list(parents), list(grandparents))
    roll = Roll(config["breeding"], rng)
    genes, mutations = _inherit_genes(family, config["blobs"]["gene_ranges"], roll)
    base, mutated = _inherit_base(family, roll)
    mutations += mutated
    evolved, mutated = _inherit_evolved(family, roll)
    mutations += mutated
    hidden, mutated = _inherit_hidden(family, config["blobs"]["hidden_ranges"], roll)
    mutations += mutated
    return {
        "genes": genes,
        "base": base,
        "evolved": evolved,
        "hidden": hidden,
        "mutations": mutations,
        "generation": max(blob["generation"] for blob in family.parents) + 1,
        "parents": [blob["_id"] for blob in family.parents],
        "rank": table.RANKS[0],
    }
