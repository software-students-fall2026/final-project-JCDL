"""Tests for deity points: earning achievements, and opening a biome with them."""

import copy
from datetime import datetime, timedelta

import pytest
from bson import ObjectId

from engine import achievements
from engine.actions import NOT_UNDERSTOOD, ActionContext, Rejected
from engine.config import DEFAULT_CONFIG
from engine.registry import REGISTRY
from genes.table import EVOLVED_STATS

NOW = datetime(2026, 12, 14, 12, 0, 0)
WOODS = "whispering_woods"
DESERT = "sunscorch_desert"


def _world(db, **fields):
    """A stored active world with only the Woods open."""
    world = {
        "_id": ObjectId(),
        "status": "active",
        "deity_points": 0,
        "open_biomes": [WOODS],
        "achievements": [],
        **fields,
    }
    db.worlds.insert_one(world)
    return world


def _ctx(db, world, now=NOW, **payload):
    """A handler's context, which award also takes."""
    action = {"_id": ObjectId(), "type": "open_biome", "payload": payload}
    return ActionContext(db, action, world, now, copy.deepcopy(DEFAULT_CONFIG))


def _news(db):
    return [(e["type"], e["detail"]) for e in db.events.find()]


# Earning


def test_an_achievement_pays_its_points_once_per_item(db):
    """The first clear of a checkpoint pays; clearing it again pays nothing."""
    world = _world(db)
    ctx = _ctx(db, world)
    paid = DEFAULT_CONFIG["deity"]["achievements"]["checkpoint_cleared"][f"{WOODS}:1"]
    assert achievements.award(ctx, "checkpoint_cleared", f"{WOODS}:1") == paid
    later = _ctx(db, world, NOW + timedelta(hours=1))
    assert achievements.award(later, "checkpoint_cleared", f"{WOODS}:1") == 0
    stored = db.worlds.find_one({"_id": world["_id"]})
    assert stored["deity_points"] == paid
    assert stored["achievements"] == [
        {
            "key": "checkpoint_cleared",
            "item": f"{WOODS}:1",
            "points": paid,
            "earned_at": NOW,
        }
    ]
    assert _news(db) == [("achievement", "checkpoint_cleared")]


def test_a_different_item_is_a_new_achievement(db):
    """Checkpoint 2 pays even after checkpoint 1, and so does a rank."""
    world = _world(db)
    ctx = _ctx(db, world)
    achievements.award(ctx, "checkpoint_cleared", f"{WOODS}:1")
    achievements.award(ctx, "checkpoint_cleared", f"{WOODS}:2")
    achievements.award(ctx, "rank_reached", "experienced")
    stored = db.worlds.find_one({"_id": world["_id"]})
    assert [entry["item"] for entry in stored["achievements"]] == [
        f"{WOODS}:1",
        f"{WOODS}:2",
        "experienced",
    ]
    assert stored["deity_points"] == 1 + 1 + 1


def test_a_list_pays_by_checkpoint_and_a_mapping_by_rank(db):
    """Deeper checkpoints and higher ranks pay more, as the config lists them."""
    world = _world(db)
    ctx = _ctx(db, world)
    assert achievements.award(ctx, "checkpoint_cleared", f"{DESERT}:3") == 4
    assert achievements.award(ctx, "checkpoint_cleared", f"{DESERT}:1") == 2
    assert achievements.award(ctx, "checkpoint_cleared", f"{WOODS}:2") == 1
    assert achievements.award(ctx, "rank_reached", "master") == 5
    assert achievements.award(ctx, "rank_reached", "professional") == 2


def test_each_rank_pays_one_more_than_the_rank_below():
    """The six ranks above Novice pay 1 to 6 deity points, in order."""
    ranks = "experienced professional hardened veteran master grandmaster".split()
    pays = DEFAULT_CONFIG["deity"]["achievements"]["rank_reached"]
    assert [pays[rank] for rank in ranks] == [1, 2, 3, 4, 5, 6]


def test_an_evolved_stat_pays_by_how_many_the_world_has_found(db):
    """The first two found pay 1, the next two 2 and the fifth 3, whichever they are."""
    world = _world(db)
    stats = ["regen", "evasion", "heat_resistance", "poison_resistance"]
    stats.append("physical_resistance")
    paid = [achievements.award(_ctx(db, world), "evolved_stat", key) for key in stats]
    assert paid == [1, 1, 2, 2, 3]
    assert achievements.award(_ctx(db, world), "evolved_stat", "regen") == 0
    # Another achievement earned in between does not move the count on.
    other = _world(db)
    achievements.award(_ctx(db, other), "meadow_full")
    assert achievements.award(_ctx(db, other), "evolved_stat", "regen") == 1


def test_a_list_never_pays_from_before_its_start_or_past_its_end():
    """A number under 1 pays the first entry, and one past the end the last."""
    config = {"deity": {"achievements": {"evolved_stat": [1, 2], "cp": [4, 5]}}}
    assert achievements.payment(config, "evolved_stat", "regen", earned=7) == 2
    assert achievements.payment(config, "cp", "woods:0") == 4
    assert achievements.payment(config, "cp", "woods:9") == 5


def test_a_stored_config_from_before_the_lists_still_pays():
    """A number for every generation, and the older key for every fifth."""
    old = {"deity": {"achievements": {"new_generation": 1, "new_generation_fifth": 4}}}
    assert [achievements.generation_payment(old, g) for g in (4, 5, 6)] == [1, 4, 1]
    plain = {"deity": {"achievements": {"new_generation": 2}}}
    assert achievements.generation_payment(plain, 5) == 2


def test_payment_reads_numbers_lists_and_mappings():
    """A number pays every item, a list stops at its last entry, a mapping pays 0 if unlisted."""
    config = {
        "deity": {
            "achievements": {
                "flat": 2,
                "by_depth": [1, 4],
                "by_rank": {"veteran": 5},
            }
        }
    }
    assert achievements.payment(config, "flat", "anything") == 2
    assert achievements.payment(config, "by_depth", "woods:1") == 1
    assert achievements.payment(config, "by_depth", "woods:2") == 4
    assert achievements.payment(config, "by_depth", "woods:7") == 4
    assert achievements.payment(config, "by_rank", "veteran") == 5
    assert achievements.payment(config, "by_rank", "rookie") == 0


def test_an_achievement_with_no_item_is_earned_once(db):
    """A once-per-world achievement keeps item null."""
    world = _world(db)
    ctx = _ctx(db, world)
    assert achievements.award(ctx, "first_old_age_death") == 1
    assert achievements.award(ctx, "first_old_age_death") == 0
    stored = db.worlds.find_one({"_id": world["_id"]})
    assert stored["achievements"][0]["item"] is None


def test_points_can_be_overridden_and_are_kept_on_the_entry(db):
    """Every fifth generation pays more; the entry keeps what it paid."""
    world = _world(db)
    achievements.award(_ctx(db, world), "new_generation", 5, points=5)
    stored = db.worlds.find_one({"_id": world["_id"]})
    assert stored["deity_points"] == 5
    assert stored["achievements"][0]["points"] == 5


def test_award_keeps_the_context_world_up_to_date(db):
    """A later step in the same wake-up sees the new points."""
    world = _world(db, deity_points=4)
    achievements.award(_ctx(db, world), "checkpoint_cleared", f"{WOODS}:3")
    assert world["deity_points"] == 7
    assert world["achievements"][0]["key"] == "checkpoint_cleared"


def test_an_achievement_in_another_world_does_not_count(db):
    """Each world earns its own achievements."""
    first, second = _world(db), _world(db)
    achievements.award(_ctx(db, first), "rank_reached", "experienced")
    assert achievements.award(_ctx(db, second), "rank_reached", "experienced") == 1


# Births


EVERY_EVOLVED = {key: 1 for key in EVOLVED_STATS}


def _child(db, world, generation=1, **fields):
    """A stored living child of the world, as the births code leaves it."""
    child = {
        "world_id": world["_id"],
        "alive": True,
        "generation": generation,
        "mutations": [],
        "evolved": {},
        **fields,
    }
    child["_id"] = db.blobs.insert_one(child).inserted_id
    return child


def _earned(db, world):
    stored = db.worlds.find_one({"_id": world["_id"]})
    return {(e["key"], e["item"]): e["points"] for e in stored["achievements"]}


def test_the_first_child_of_a_generation_earns_it_once(db):
    """Two children of generation 1 earn one achievement, and later ones none."""
    world = _world(db, capacity=8)
    twins = [_child(db, world), _child(db, world)]
    assert achievements.award_for_births(_ctx(db, world), twins) == 1
    assert achievements.award_for_births(_ctx(db, world), [_child(db, world)]) == 0
    assert _earned(db, world) == {("new_generation", 1): 1}


def test_every_fifth_generation_pays_more(db):
    """In each five, generations pay 1, 1, 2, 2 and then 3."""
    world = _world(db, capacity=99)
    for generation in range(1, 12):
        child = _child(db, world, generation)
        achievements.award_for_births(_ctx(db, world), [child])
    paid = _earned(db, world)
    assert [paid[("new_generation", g)] for g in range(1, 12)] == [
        *[1, 1, 2, 2, 3],
        *[1, 1, 2, 2, 3],
        1,
    ]


def test_a_big_mutation_is_earned_once(db):
    """Only a child with a mutation earns it, and only the first one."""
    world = _world(db, capacity=99)
    plain = _child(db, world)
    achievements.award_for_births(_ctx(db, world), [plain])
    assert ("first_big_mutation", None) not in _earned(db, world)
    for _ in range(2):
        changed = _child(db, world, mutations=["hue"])
        achievements.award_for_births(_ctx(db, world), [plain, changed])
    earned = _earned(db, world)
    assert earned[("first_big_mutation", None)] == (
        DEFAULT_CONFIG["deity"]["achievements"]["first_big_mutation"]
    )
    assert len(earned) == 2


def test_a_child_born_with_every_evolved_stat_earns_it(db):
    """One stat short earns nothing; all of them earn the achievement."""
    world = _world(db, capacity=99)
    most = dict(list(EVERY_EVOLVED.items())[1:])
    achievements.award_for_births(_ctx(db, world), [_child(db, world, evolved=most)])
    assert ("all_evolved_stats", None) not in _earned(db, world)
    whole = _child(db, world, evolved=EVERY_EVOLVED)
    achievements.award_for_births(_ctx(db, world), [whole])
    assert ("all_evolved_stats", None) in _earned(db, world)


def test_the_meadow_is_full_when_living_blobs_fill_it(db):
    """Dead blobs leave room, and blobs of another world do not count."""
    world, other = _world(db, capacity=3), _world(db, capacity=3)
    for _ in range(3):
        _child(db, other)
    _child(db, world, alive=False)
    _child(db, world, location="travelling")
    second = _child(db, world)
    achievements.award_for_births(_ctx(db, world), [second])
    assert ("meadow_full", None) not in _earned(db, world)
    third = _child(db, world)
    achievements.award_for_births(_ctx(db, world), [third])
    assert ("meadow_full", None) in _earned(db, world)


def test_no_children_earn_nothing(db):
    """A breeding with no children earns nothing, even in a full Meadow."""
    world = _world(db, capacity=1)
    _child(db, world)
    assert achievements.award_for_births(_ctx(db, world), []) == 0
    assert _earned(db, world) == {}


def test_holding_every_evolved_stat_needs_all_of_them():
    """The check takes a blob's evolved stats, or just their keys."""
    assert achievements.holds_every_evolved_stat(EVERY_EVOLVED)
    assert achievements.holds_every_evolved_stat(list(EVOLVED_STATS))
    assert not achievements.holds_every_evolved_stat(EVOLVED_STATS[:-1])
    assert not achievements.holds_every_evolved_stat({})


# Opening a biome


def test_opening_the_desert_spends_points(db):
    """With enough points the Desert opens and its cost is taken."""
    world = _world(db, deity_points=7)
    achievements.open_biome(_ctx(db, world, biome=DESERT))
    stored = db.worlds.find_one({"_id": world["_id"]})
    assert stored["open_biomes"] == [WOODS, DESERT]
    assert stored["deity_points"] == 7 - DEFAULT_CONFIG["deity"]["costs"]["open_biome"]


@pytest.mark.parametrize(
    ("points", "biome", "reason"),
    [
        (4, DESERT, achievements.TOO_FEW_POINTS),
        (10, WOODS, achievements.ALREADY_OPEN),
        (10, "the_moon", NOT_UNDERSTOOD),
        (10, None, NOT_UNDERSTOOD),
    ],
)
def test_opening_a_biome_is_refused_without_changing_anything(
    db, points, biome, reason
):
    """Too few points, already open, or no such biome: nothing changes."""
    world = _world(db, deity_points=points)
    with pytest.raises(Rejected) as refused:
        achievements.open_biome(_ctx(db, world, biome=biome))
    assert refused.value.reason == reason
    stored = db.worlds.find_one({"_id": world["_id"]})
    assert (stored["deity_points"], stored["open_biomes"]) == (points, [WOODS])


def test_open_biome_is_registered():
    """The loop finds the handler by its action type."""
    assert REGISTRY.handlers["open_biome"] is achievements.open_biome


def test_the_last_checkpoint_carries_the_biome_s_reward(db):
    """Clearing all three checkpoints earns no achievement for the whole biome."""
    world = _world(db)
    ctx = _ctx(db, world)
    assert achievements.award(ctx, "checkpoint_cleared", f"{WOODS}:3") == 3
    assert "biome_cleared" not in DEFAULT_CONFIG["deity"]["achievements"]
    assert db.worlds.find_one({"_id": world["_id"]})["deity_points"] == 3
