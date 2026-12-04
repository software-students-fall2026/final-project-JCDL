"""Tests for the evolution engine."""

from datetime import datetime, timedelta, timezone

from engine import (
    create_first_generation,
    death_chance,
    evolve_once,
    latest_generation,
    litter_size,
    tick,
)

START = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def fake_rolls(monkeypatch, rolls):
    """Make the engine's random rolls come out as the given numbers, in order."""
    remaining = list(rolls)
    monkeypatch.setattr("engine.random.random", lambda: remaining.pop(0))


def no_luck(monkeypatch, deaths, litter):
    """Take the luck out of a round.

    deaths is "bottom half", "all" or "none". litter is the number of children
    every pairing has.
    """
    chances = {
        "bottom half": lambda rank, count: 1.0 if rank >= count // 2 else 0.0,
        "all": lambda rank, count: 1.0,
        "none": lambda rank, count: 0.0,
    }
    monkeypatch.setattr("engine.death_chance", chances[deaths])
    monkeypatch.setattr("engine.litter_size", lambda: litter)


def give_loves(db, loved_count):
    """Give 10 loves to the first blobs and 0 to the rest. Return the loved ids."""
    loved_ids = []
    for position, blob in enumerate(db.blobs.find()):
        loves = 10 if position < loved_count else 0
        db.blobs.update_one({"_id": blob["_id"]}, {"$set": {"loves": loves}})
        if position < loved_count:
            loved_ids.append(blob["_id"])
    return loved_ids


def test_litter_of_none(monkeypatch):
    """A first roll under 0.1 means the pair has no children."""
    fake_rolls(monkeypatch, [0.05])
    assert litter_size() == 0


def test_litter_of_one(monkeypatch):
    """A first roll between 0.1 and 0.8 means one child."""
    fake_rolls(monkeypatch, [0.5])
    assert litter_size() == 1


def test_litter_of_two(monkeypatch):
    """A first roll of 0.8 or more means at least two. A high second roll stops there."""
    fake_rolls(monkeypatch, [0.9, 0.7])
    assert litter_size() == 2


def test_litter_of_four(monkeypatch):
    """Every later roll under 0.5 adds one more child."""
    fake_rolls(monkeypatch, [0.9, 0.2, 0.2, 0.7])
    assert litter_size() == 4


def test_death_chance_of_most_and_least_loved():
    """The most loved blob has a 10% chance of dying and the least loved 90%."""
    assert death_chance(0, 20) == 0.1
    assert round(death_chance(19, 20), 2) == 0.9


def test_death_chance_rises_with_every_rank():
    """Each rank further from the top has a higher chance of dying."""
    chances = [death_chance(rank, 16) for rank in range(16)]
    assert chances == sorted(chances)
    assert len(set(chances)) == 16


def test_death_chance_of_a_single_blob():
    """A blob that is alone has an even chance."""
    assert death_chance(0, 1) == 0.5


def test_first_generation(db):
    """Generation 1 has the asked number of living blobs with no parents."""
    create_first_generation(db, 16, START)

    assert db.blobs.count_documents({"alive": True, "generation": 1}) == 16
    assert db.blobs.count_documents({"parents": []}) == 16
    generation = latest_generation(db)
    assert generation["number"] == 1
    assert len(generation["blob_ids"]) == 16
    assert set(generation["average_genes"]) == {"hue", "size", "eyes", "legs", "spikes"}


def test_loved_blobs_are_ranked_first(db, monkeypatch):
    """When the bottom half is sure to die, the 8 loved blobs are the survivors."""
    no_luck(monkeypatch, deaths="bottom half", litter=1)
    create_first_generation(db, 16, START)
    loved_ids = give_loves(db, 8)

    evolve_once(db, 8, START)

    assert db.blobs.count_documents({"_id": {"$in": loved_ids}, "alive": True}) == 8
    assert db.blobs.count_documents({"generation": 1, "alive": False}) == 8


def test_population_is_survivors_plus_children(db, monkeypatch):
    """With 8 survivors and 8 pairings of 3 children each, 32 blobs are alive."""
    no_luck(monkeypatch, deaths="bottom half", litter=3)
    create_first_generation(db, 16, START)

    number = evolve_once(db, 8, START)

    assert number == 2
    assert db.blobs.count_documents({"generation": 2, "alive": True}) == 24
    assert db.blobs.count_documents({"alive": True}) == 32


def test_nobody_dies_when_every_roll_is_lucky(db, monkeypatch):
    """If no blob dies, the population grows by the number of children."""
    no_luck(monkeypatch, deaths="none", litter=1)
    create_first_generation(db, 16, START)

    evolve_once(db, 8, START)

    assert db.blobs.count_documents({"alive": True}) == 24
    assert db.blobs.count_documents({"alive": False}) == 0


def test_two_most_loved_are_spared_if_everyone_would_die(db, monkeypatch):
    """Two blobs are needed to breed, so the two most loved always make it."""
    no_luck(monkeypatch, deaths="all", litter=1)
    create_first_generation(db, 16, START)
    loved_ids = give_loves(db, 2)

    evolve_once(db, 8, START)

    assert db.blobs.count_documents({"_id": {"$in": loved_ids}, "alive": True}) == 2
    assert db.blobs.count_documents({"generation": 1, "alive": True}) == 2
    assert db.blobs.count_documents({"generation": 2, "alive": True}) == 8


def test_round_without_children(db, monkeypatch):
    """If every pairing has no children, only the survivors are alive."""
    no_luck(monkeypatch, deaths="bottom half", litter=0)
    create_first_generation(db, 16, START)

    evolve_once(db, 8, START)

    assert db.blobs.count_documents({"alive": True}) == 8
    assert db.blobs.count_documents({"generation": 2}) == 0


def test_children_have_two_surviving_parents(db, monkeypatch):
    """Every child has two different parents, both survivors of the last generation."""
    no_luck(monkeypatch, deaths="bottom half", litter=2)
    create_first_generation(db, 16, START)

    evolve_once(db, 8, START)

    survivor_ids = [
        blob["_id"] for blob in db.blobs.find({"generation": 1, "alive": True})
    ]
    assert db.blobs.count_documents({"generation": 2}) == 16
    for child in db.blobs.find({"generation": 2}):
        assert len(child["parents"]) == 2
        assert child["parents"][0] != child["parents"][1]
        assert child["parents"][0] in survivor_ids
        assert child["parents"][1] in survivor_ids


def test_evolve_resets_loves(db):
    """After one step, every living blob has zero loves."""
    create_first_generation(db, 16, START)
    db.blobs.update_many({}, {"$set": {"loves": 7}})

    evolve_once(db, 8, START)

    assert db.blobs.count_documents({"alive": True, "loves": {"$gt": 0}}) == 0


def test_evolve_saves_the_new_generation(db):
    """The new generations document lists exactly the blobs that are alive."""
    create_first_generation(db, 16, START)
    later = START + timedelta(hours=1)

    evolve_once(db, 8, later)

    generation = latest_generation(db)
    living_ids = [blob["_id"] for blob in db.blobs.find({"alive": True})]
    assert generation["number"] == 2
    assert sorted(generation["blob_ids"]) == sorted(living_ids)
    assert db.generations.count_documents({}) == 2


def test_tick_creates_generation_one_in_an_empty_database(db):
    """The first tick on an empty database creates generation 1."""
    assert tick(db, 16, 3600, START) == "Created generation 1"
    assert latest_generation(db)["number"] == 1


def test_tick_waits_until_the_interval_has_passed(db):
    """Before the interval is over, a tick changes nothing."""
    tick(db, 16, 3600, START)

    result = tick(db, 16, 3600, START + timedelta(minutes=59))

    assert result == "Waiting"
    assert latest_generation(db)["number"] == 1


def test_tick_evolves_when_the_interval_has_passed(db):
    """Once the interval is over, a tick runs one evolution step."""
    tick(db, 16, 3600, START)

    result = tick(db, 16, 3600, START + timedelta(minutes=60))

    assert result == "Evolved to generation 2"
    assert latest_generation(db)["number"] == 2


def test_tick_makes_half_as_many_pairings_as_the_starting_population(db, monkeypatch):
    """A starting population of 16 means 8 pairings in every round."""
    no_luck(monkeypatch, deaths="none", litter=1)
    tick(db, 16, 3600, START)

    tick(db, 16, 3600, START + timedelta(minutes=60))

    assert db.blobs.count_documents({"generation": 2}) == 8
