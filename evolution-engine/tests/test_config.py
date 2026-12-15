"""Tests for the default config: stored once, never overwritten, merged on read."""

import random
from datetime import datetime

from engine import config as config_module
from engine.breeding import can_breed, count_children, pair_can_breed
from engine.config import DEFAULT_CONFIG, ensure_config, load_config, merge
from genes.inheritance import inherit

# The groups docs/data-contract.md lists for `config`.
CONTRACT_GROUPS = (
    "time",
    "blobs",
    "life",
    "love",
    "mishaps",
    "friends",
    "breeding",
    "meadow",
    "deity",
    "expeditions",
)

# The keys Leo's breeding and inheritance functions read.
BREEDING_KEYS = (
    "max_times_bred",
    "rest_seconds",
    "max_children",
    "child_chance",
    "fertility_bonus",
    "odds",
    "blend_spread",
    "luck_spread",
    "grandparent_chance",
    "mutation_jump",
    "evolved_pass_chance",
    "evolved_mutation_value",
    "talent_rank_bonus",
)


def test_the_defaults_have_every_group_the_contract_lists():
    """Every group in the contract is in the defaults."""
    assert set(CONTRACT_GROUPS) <= set(DEFAULT_CONFIG)


def test_the_breeding_group_has_every_key_the_breeding_code_reads():
    """Leo's functions find every key they read."""
    assert set(BREEDING_KEYS) <= set(DEFAULT_CONFIG["breeding"])


def test_the_agreed_starting_values_are_the_defaults():
    """The values in ai/decisions.md are the ones stored."""
    day = 24 * 60 * 60
    assert DEFAULT_CONFIG["time"]["speed"] == 1
    assert DEFAULT_CONFIG["time"]["away_cap_seconds"] == 2 * day
    assert [
        DEFAULT_CONFIG["life"][key]
        for key in ("child_seconds", "adult_seconds", "elder_seconds")
    ] == [day, 5 * day, day]
    breeding = DEFAULT_CONFIG["breeding"]
    assert (breeding["max_times_bred"], breeding["rest_seconds"]) == (3, 12 * 60 * 60)
    assert (breeding["max_children"], breeding["child_chance"]) == (3, 0.5)
    assert DEFAULT_CONFIG["meadow"]["start_capacity"] == 8


def test_config_is_stored_when_missing(db):
    """The first read stores the defaults."""
    assert ensure_config(db) is True
    stored = db.config.find_one({"_id": "config"})
    assert stored["life"] == DEFAULT_CONFIG["life"]


def test_a_stored_config_is_never_overwritten(db):
    """A config someone stored stays exactly as it is."""
    db.config.insert_one({"_id": "config", "time": {"speed": 300}})
    assert ensure_config(db) is False
    load_config(db)
    assert db.config.find_one({"_id": "config"}) == {
        "_id": "config",
        "time": {"speed": 300},
    }


def test_loading_lays_the_stored_values_over_the_defaults(db):
    """Stored values win, and keys the stored config lacks come from the defaults."""
    db.config.insert_one({"_id": "config", "time": {"speed": 300}})
    config = load_config(db)
    assert config["time"]["speed"] == 300
    assert (
        config["time"]["away_cap_seconds"] == DEFAULT_CONFIG["time"]["away_cap_seconds"]
    )
    assert config["breeding"] == DEFAULT_CONFIG["breeding"]


def test_merge_changes_neither_input():
    """Merging copies, so a caller can never edit the defaults by accident."""
    defaults = {"a": {"b": 1, "c": [1]}}
    stored = {"a": {"b": 2}, "d": 3}
    merged = merge(defaults, stored)
    merged["a"]["c"].append(2)
    assert merged == {"a": {"b": 2, "c": [1, 2]}, "d": 3}
    assert defaults == {"a": {"b": 1, "c": [1]}}
    assert stored == {"a": {"b": 2}, "d": 3}


def test_two_engines_storing_at_once_do_not_crash(db, monkeypatch):
    """If another engine stores the config first, this one carries on."""
    real_find = db.config.find_one
    calls = []

    def find_nothing_first(*args, **kwargs):
        calls.append(args)
        return None if len(calls) == 1 else real_find(*args, **kwargs)

    db.config.insert_one({"_id": "config"})
    monkeypatch.setattr(db.config, "find_one", find_nothing_first)
    assert ensure_config(db) is False


def test_custom_defaults_can_be_passed(db):
    """Tests and the sandbox can store their own defaults."""
    config = load_config(db, {"time": {"speed": 5}})
    assert config == {"time": {"speed": 5}}
    assert db.config.find_one()["_id"] == config_module.CONFIG_ID


def test_leos_breeding_code_runs_on_the_defaults(make_blob):
    """The breeding and inheritance functions find every key, with a usable type."""
    pair = (make_blob(), make_blob())
    now = datetime(2026, 12, 12)
    rng = random.Random(1)
    assert can_breed(pair[0], now, DEFAULT_CONFIG)
    assert pair_can_breed(pair, 4, now, DEFAULT_CONFIG)
    assert 0 <= count_children(pair, 4, DEFAULT_CONFIG, rng) <= 3
    child = inherit(pair, [], DEFAULT_CONFIG, rng)
    assert child["generation"] == 1


def test_a_config_deleted_while_loading_does_not_crash(db, monkeypatch):
    """If the stored config vanishes between the two reads, the defaults are used."""
    monkeypatch.setattr(config_module, "ensure_config", lambda *args: False)
    assert load_config(db) == DEFAULT_CONFIG
