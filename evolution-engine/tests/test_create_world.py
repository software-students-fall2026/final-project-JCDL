"""Tests for starting a world with four founders."""

import random
from datetime import datetime

import mongomock
import pytest
from bson import ObjectId

from engine import create_world as module
from engine.actions import ActionContext, Rejected, handle_pending
from engine.config import DEFAULT_CONFIG
from engine.registry import Registry
from genes import table

NOW = datetime(2026, 12, 12, 12, 0, 0)
USER = ObjectId()

# Every field docs/data-contract.md lists for `worlds` and `blobs`, apart from _id.
WORLD_FIELDS = {
    "user_id",
    "status",
    "created_at",
    "ended_at",
    "last_tick_at",
    "seed",
    "step",
    "generation",
    "speed",
    "love_pool",
    "love_cap",
    "love_cap_raises",
    "deity_points",
    "open_biomes",
    "achievements",
    "capacity",
    "meadow_expansions",
}
BLOB_FIELDS = {
    "stats_history",
    "world_id", "name", "named_by_player", "origin", "parents", "found_by",
    "generation", "born_at", "genes", "mutations", "life", "base", "evolved",
    "stats_now",
    "hidden", "age", "life_stage", "health_now", "fatigue", "love", "love_level",
    "rank", "location", "expedition_id", "friends", "times_bred", "last_bred_at",
    "alive", "died_at", "death_cause",
}  # fmt: skip


def _context(db, seed=7):
    """An action context for a create_world request from USER."""
    action = {"_id": ObjectId(), "user_id": USER, "type": "create_world"}
    return ActionContext(db, action, None, NOW, DEFAULT_CONFIG), seed


def test_a_new_world_has_every_contract_field(db):
    """The world document has exactly the fields the contract lists."""
    ctx, seed = _context(db)
    world_id = module.create_world(ctx, seed=seed)
    world = db.worlds.find_one({"_id": world_id})
    assert set(world) - {"_id"} == WORLD_FIELDS
    assert (world["status"], world["step"], world["seed"]) == ("active", 0, 7)
    assert world["open_biomes"] == ["whispering_woods"]
    assert world["capacity"] == DEFAULT_CONFIG["meadow"]["start_capacity"]
    assert world["last_tick_at"] == NOW


def test_a_new_world_has_four_adult_founders_at_home(db):
    """Four founders, every contract field, adults at home with no parents."""
    ctx, seed = _context(db)
    world_id = module.create_world(ctx, seed=seed)
    founders = list(db.blobs.find({"world_id": world_id}))
    assert len(founders) == 4
    for blob in founders:
        assert set(blob) - {"_id"} == BLOB_FIELDS
        assert (blob["origin"], blob["generation"], blob["parents"]) == (
            "founder",
            0,
            [],
        )
        assert (blob["life_stage"], blob["location"], blob["alive"]) == (
            "adult",
            "home",
            True,
        )
        assert blob["evolved"] == {}
        assert blob["stats_history"] == []
        assert blob["stats_now"] == blob["base"]
        assert blob["health_now"] == blob["base"]["health"]


def test_founders_genes_and_stats_come_from_the_config_ranges():
    """Every number is inside its range, and every word is an allowed word."""
    config = DEFAULT_CONFIG
    for seed in range(50):
        blob = module.make_founder("w", NOW, config, random.Random(seed))
        for key, gene in table.GENES.items():
            value = blob["genes"][key]
            if gene.kind == table.WORD:
                assert value in gene.choices
            else:
                low, high = config["blobs"]["gene_ranges"][key]
                assert low <= value <= high
        for key, value in blob["base"].items():
            low, high = config["blobs"]["founder_base_ranges"][key]
            assert low <= value <= high
        for key, value in blob["hidden"].items():
            low, high = config["blobs"]["hidden_ranges"][key]
            assert low <= value <= high
        assert isinstance(blob["genes"]["eyes"], int)


def test_the_number_of_founders_comes_from_the_config():
    """A config can ask for another number of founders."""
    config = {**DEFAULT_CONFIG, "blobs": {**DEFAULT_CONFIG["blobs"], "founders": 2}}
    assert len(module.make_founders("w", NOW, config, random.Random(1))) == 2


def test_the_same_seed_gives_the_same_founders():
    """Two worlds with one seed have identical founders."""
    first = module.make_founders("w", NOW, DEFAULT_CONFIG, random.Random(3))
    second = module.make_founders("w", NOW, DEFAULT_CONFIG, random.Random(3))
    assert first == second


def test_a_second_world_is_rejected_while_one_is_active(db):
    """A player with an active world cannot start another."""
    ctx, seed = _context(db)
    module.create_world(ctx, seed=seed)
    second, _ = _context(db)
    with pytest.raises(Rejected) as rejection:
        module.create_world(second, seed=seed)
    assert rejection.value.reason == module.HAS_WORLD
    assert db.worlds.count_documents({}) == 1


def test_a_new_world_is_allowed_after_the_old_one_ended(db):
    """When the world has ended, the player starts again."""
    db.worlds.insert_one({"user_id": USER, "status": "ended"})
    ctx, seed = _context(db)
    module.create_world(ctx, seed=seed)
    assert db.worlds.count_documents({"status": "active"}) == 1


def test_the_create_world_action_goes_through_the_queue(db):
    """A pending create_world action is handled, marked done and makes a world."""
    registry = Registry()
    registry.action_handler("create_world")(module.create_world)
    db.actions.insert_one(
        {
            "user_id": USER,
            "world_id": None,
            "type": "create_world",
            "payload": {},
            "created_at": NOW,
            "status": "pending",
        }
    )
    handle_pending(db, NOW, DEFAULT_CONFIG, registry)
    assert db.actions.find_one()["status"] == "done"
    assert db.blobs.count_documents({}) == 4


def test_a_new_seed_is_a_whole_number_in_range():
    """Fresh seeds fit the seed limit."""
    seed = module.new_seed()
    assert 0 <= seed < 2**31


def test_founders_follow_changed_ranges():
    """Changing a range in the config changes the founders, so nothing is hard-coded."""
    blobs = {
        **DEFAULT_CONFIG["blobs"],
        "gene_ranges": {**DEFAULT_CONFIG["blobs"]["gene_ranges"], "eyes": [3, 3]},
    }
    config = {**DEFAULT_CONFIG, "blobs": blobs}
    founders = module.make_founders("w", NOW, config, random.Random(2))
    assert {blob["genes"]["eyes"] for blob in founders} == {3}


def test_reversed_or_fractional_bounds_still_work():
    """A hand-typed range in the wrong order, or with fractions, does not crash."""
    rng = random.Random(4)
    assert 1 <= module.pick_number([5.5, 1], rng, True) <= 5
    assert 1 <= module.pick_number([5, 1], rng, False) <= 5


def test_one_seed_gives_the_same_world_in_two_databases():
    """create_world with the same seed stores the same founders anywhere."""
    results = []
    for _ in range(2):
        database = mongomock.MongoClient().blob_evolution
        ctx, seed = _context(database)
        module.create_world(ctx, seed=seed)
        results.append(
            [
                {k: v for k, v in blob.items() if k not in ("_id", "world_id")}
                for blob in database.blobs.find()
            ]
        )
    assert results[0] == results[1]


def test_a_failure_while_storing_founders_leaves_no_world(db, monkeypatch):
    """If the founders cannot be stored, the half-made world is removed."""

    def fail(*_args, **_kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr(db.blobs, "insert_many", fail)
    ctx, seed = _context(db)
    with pytest.raises(RuntimeError):
        module.create_world(ctx, seed=seed)
    assert db.worlds.count_documents({}) == 0


def test_a_second_create_world_in_the_queue_is_rejected_with_the_reason(db):
    """Two create_world requests: the first is done, the second rejected."""
    registry = Registry()
    registry.action_handler("create_world")(module.create_world)
    for minute in (1, 2):
        db.actions.insert_one(
            {
                "user_id": USER,
                "world_id": None,
                "type": "create_world",
                "payload": {},
                "created_at": NOW.replace(minute=minute),
                "status": "pending",
            }
        )
    handle_pending(db, NOW, DEFAULT_CONFIG, registry)
    first, second = db.actions.find().sort("created_at", 1)
    assert first["status"] == "done"
    assert (second["status"], second["reason"]) == ("rejected", module.HAS_WORLD)


def test_the_world_takes_the_actions_id(db):
    """The world's id is the action's, so a retry can find what it made."""
    ctx, seed = _context(db)
    assert module.create_world(ctx, seed=seed) == ctx.action["_id"]


def test_a_retried_create_world_is_done_not_rejected(db):
    """If the world was written but the action was not marked, the retry passes."""
    ctx, seed = _context(db)
    module.create_world(ctx, seed=seed)
    founders = list(db.blobs.find({}, {"_id": 0}))
    assert module.create_world(ctx, seed=seed) == ctx.action["_id"]
    assert db.worlds.count_documents({}) == 1
    assert list(db.blobs.find({}, {"_id": 0})) == founders


def test_a_retry_adds_founders_a_failed_cleanup_left_out(db):
    """A world left without founders gets the same founders on the retry."""
    ctx, seed = _context(db)
    module.create_world(ctx, seed=seed)
    founders = list(db.blobs.find({}, {"_id": 0}))
    db.blobs.delete_many({})
    module.create_world(ctx, seed=seed)
    assert list(db.blobs.find({}, {"_id": 0})) == founders


def test_a_queue_retry_after_a_failed_mark_ends_done(db, monkeypatch):
    """The action stays pending when marking it fails, then ends done."""
    registry = Registry()
    registry.action_handler("create_world")(module.create_world)
    db.actions.insert_one(
        {
            "user_id": USER,
            "world_id": None,
            "type": "create_world",
            "payload": {},
            "created_at": NOW,
            "status": "pending",
        }
    )
    real = db.actions.update_one

    def fail(*_args, **_kwargs):
        raise mongomock.OperationFailure("connection lost")

    monkeypatch.setattr(db.actions, "update_one", fail)
    with pytest.raises(mongomock.OperationFailure):
        handle_pending(db, NOW, DEFAULT_CONFIG, registry)
    monkeypatch.setattr(db.actions, "update_one", real)
    handle_pending(db, NOW, DEFAULT_CONFIG, registry)
    assert db.actions.find_one()["status"] == "done"
    assert db.worlds.count_documents({}) == 1


def test_each_founder_draws_its_own_life_from_the_worlds_seed(db):
    """Founders get a `life` from a generator of their own, and keep their other rolls."""
    ctx, _ = _context(db)
    world_id = module.create_world(ctx, 5)
    founders = list(db.blobs.find({"world_id": world_id}).sort("_id", 1))
    lives = [founder["life"] for founder in founders]
    assert len({tuple(life.values()) for life in lives}) == len(lives)
    for founder in founders:
        life = founder["life"]
        assert life["child_seconds"] <= founder["age"]
        assert founder["age"] <= life["child_seconds"] + life["adult_seconds"] / 5
    world = db.worlds.find_one({"_id": world_id})
    plain = module.make_founders(
        world_id, world["created_at"], ctx.config, module.rng_for(5, 0, "founders")
    )
    for founder, usual in zip(founders, plain):
        for key in ("name", "genes", "base", "hidden"):
            assert founder[key] == usual[key]


def test_a_founder_made_without_a_life_generator_has_the_usual_life():
    """Tests and the sandbox can still make a founder with the config's life."""
    founder = module.make_founder("w", NOW, DEFAULT_CONFIG, random.Random(1))
    life = DEFAULT_CONFIG["life"]
    assert founder["life"] == {
        key: life[key] for key in ("child_seconds", "adult_seconds", "elder_seconds")
    }
