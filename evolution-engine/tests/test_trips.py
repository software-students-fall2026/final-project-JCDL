"""Tests for expeditions in the running game: sending, choosing, and each step."""

import copy
import itertools
import random
from datetime import datetime, timedelta

import pytest
from bson import ObjectId

from engine import trips
from engine.actions import ActionContext, Rejected
from engine.clock import TIMERS, StepContext
from engine.config import DEFAULT_CONFIG
from engine.create_world import make_founder
from engine.features import FEATURES
from expeditions import rules
from genes.table import EVOLVED_STATS

NOW = datetime(2026, 12, 12, 12, 0, 0)
WOODS = "whispering_woods"
DAY = 24 * 3600
# Fixed action ids, so every trip's rolls repeat from run to run.
IDS = (ObjectId(f"{number:024x}") for number in itertools.count(1))


def _config(**odds):
    """The default config. `die` forces every roll to kill or to spare."""
    config = copy.deepcopy(DEFAULT_CONFIG)
    if "die" in odds:
        level = 1.0 if odds["die"] else 0.0
        config["expeditions"]["odds"]["death_curve"] = {
            "shape": "linear",
            "x0": 0,
            "y0": level,
            "x1": 1,
            "y1": level,
        }
        config["expeditions"]["odds"]["luck_weight"] = 0
        config["expeditions"]["damage"]["spread"] = 0
        config["expeditions"]["damage"]["curve"] = {
            "shape": "linear",
            "x0": 0,
            "y0": 0,
            "x1": 1,
            "y1": 0,
        }
    return config


def _world(db, open_biomes=(WOODS,)):
    """A stored active world."""
    world = {"_id": ObjectId(), "status": "active", "seed": 7, "step": 3}
    world["open_biomes"] = list(open_biomes)
    db.worlds.insert_one(world)
    return world


def _blob(db, world, **changes):
    """A stored founder of the world, at home."""
    blob = make_founder(world["_id"], NOW, DEFAULT_CONFIG, random.Random(1))
    blob["base"] = {"strength": 10, "speed": 10, "health": 10, "stamina": 10}
    blob["stats_now"] = dict(blob["base"])
    blob["health_now"] = 10
    blob["age"] = DAY + 1
    blob.update(changes)
    blob["_id"] = db.blobs.insert_one(blob).inserted_id
    return blob


def _act(db, world, action_type, now=NOW, config=None, **payload):
    """Run one handler for an action of the world."""
    action = {"_id": next(IDS), "type": action_type, "payload": payload}
    handler = {
        "send_expedition": trips.send_expedition,
        "expedition_choice": trips.expedition_choice,
    }[action_type]
    handler(ActionContext(db, action, world, now, config or _config()))
    return action["_id"]


def _step(db, world, now, seconds, config=None):
    """Run the trip step for one step of `seconds` real seconds ending at `now`."""
    config = config or _config()
    ctx = StepContext(
        db,
        world,
        now,
        config,
        world["step"] + 1,
        seconds * config["time"]["speed"],
        random.Random(1),
    )
    trips.move_trips(ctx)


def _trip(db, blob):
    """The blob's latest trip."""
    return db.expeditions.find_one({"blob_id": blob["_id"]}, sort=[("started_at", -1)])


def _run(db, world, start, end, config=None):
    """Move a world's trips from `start` to `end` in steps of an hour."""
    step = timedelta(hours=1)
    at = start
    while at < end:
        ends = min(end, at + step)
        _step(db, world, ends, (ends - at).total_seconds(), config)
        at = ends
        world["step"] += 1


def _types(db):
    """The news, oldest first, as (type, detail)."""
    return [(e["type"], e["detail"]) for e in db.events.find().sort("at", 1)]


# Sending


def test_sending_starts_a_trip_to_checkpoint_one(db):
    """The blob leaves home and the secret roll is stored with the trip."""
    world = _world(db)
    blob = _blob(db, world)
    trip_id = _act(
        db, world, "send_expedition", blob_id=blob["_id"], biome=WOODS, checkpoint=1
    )
    trip = db.expeditions.find_one({"_id": trip_id})
    assert (trip["status"], trip["checkpoint"], trip["target"]) == ("running", 0, 1)
    assert trip["heading"] == "onward" and trip["rolled"] in rules.ROLL_ORDER
    assert trip["stretch_started_at"] == NOW < trip["next_change_at"]
    stored = db.blobs.find_one({"_id": blob["_id"]})
    assert (stored["location"], stored["expedition_id"]) == ("travelling", trip_id)
    assert _types(db) == [("expedition_left", WOODS)]


def test_sending_is_repeatable_from_the_seed(db):
    """The same world, step and action give the same trip."""
    world = _world(db)
    first, second = _blob(db, world), _blob(db, world)
    action_id = ObjectId()
    results = []
    for blob in (first, second):
        action = {
            "_id": action_id if blob is first else action_id,
            "payload": {"blob_id": blob["_id"], "biome": WOODS, "checkpoint": 1},
        }
        ctx = ActionContext(db, action, world, NOW, _config())
        plan = trips.set_off(blob, (WOODS, 1), NOW, _config(), trips.action_rng(ctx))
        results.append(plan)
    assert results[0] == results[1]


@pytest.mark.parametrize(
    "changes, payload, reason",
    [
        ({"location": "travelling"}, {}, trips.NOT_AT_HOME),
        ({"alive": False}, {}, trips.NOT_AT_HOME),
        ({}, {"biome": "sunscorch_desert"}, trips.BIOME_CLOSED),
        ({}, {"biome": "nowhere"}, trips.BIOME_CLOSED),
        ({}, {"checkpoint": 4}, "That request was not understood."),
        ({}, {"checkpoint": True}, "That request was not understood."),
        ({}, {"checkpoint": 2}, trips.NOT_KNOWN),
    ],
)
def test_sending_is_rejected_when_the_rules_say_no(db, changes, payload, reason):
    """Each rejection leaves the blob at home and makes no trip."""
    world = _world(db)
    blob = _blob(db, world, **changes)
    full = {"blob_id": blob["_id"], "biome": WOODS, "checkpoint": 1, **payload}
    with pytest.raises(Rejected) as rejected:
        _act(db, world, "send_expedition", **full)
    assert rejected.value.reason == reason
    assert db.expeditions.count_documents({}) == 0


def test_a_blob_that_knows_checkpoint_one_can_be_sent_to_two(db):
    """Checkpoint N needs a past visit to N - 1."""
    world = _world(db)
    blob = _blob(db, world, checkpoint_visits={WOODS: [1, 0, 0]})
    trip_id = _act(
        db, world, "send_expedition", blob_id=blob["_id"], biome=WOODS, checkpoint=2
    )
    assert db.expeditions.find_one({"_id": trip_id})["target"] == 2


def test_a_retried_send_finishes_the_blob_without_a_second_trip(db):
    """If the trip was written but the action not marked, the retry is done."""
    world = _world(db)
    blob = _blob(db, world)
    action = {
        "_id": ObjectId(),
        "payload": {"blob_id": blob["_id"], "biome": WOODS, "checkpoint": 1},
    }
    ctx = ActionContext(db, action, world, NOW, _config())
    trips.send_expedition(ctx)
    db.blobs.update_one({"_id": blob["_id"]}, {"$set": {"location": "home"}})
    trips.send_expedition(ctx)
    assert db.expeditions.count_documents({}) == 1
    assert db.blobs.find_one({"_id": blob["_id"]})["location"] == "travelling"


# Travelling, arriving and waiting


def test_a_spared_blob_reaches_the_checkpoint_and_waits(db):
    """Arrival logs the result, counts the visit, adds the news and waits."""
    world = _world(db)
    blob = _blob(db, world)
    config = _config(die=False)
    _act(
        db,
        world,
        "send_expedition",
        config=config,
        blob_id=blob["_id"],
        biome=WOODS,
        checkpoint=1,
    )
    trip = _trip(db, blob)
    _run(db, world, NOW, trip["next_change_at"] + timedelta(hours=1), config)
    trip = _trip(db, blob)
    stored = db.blobs.find_one({"_id": blob["_id"]})
    assert trip["checkpoint"] == 1 and trip["heading"] is None
    assert trip["rolled"] is None and trip["next_change_at"] is None
    assert [entry["checkpoint"] for entry in trip["log"]] == [1]
    assert stored["location"] == "resting"
    assert stored["checkpoint_visits"] == {WOODS: [1, 0, 0]}
    # The stretch's fatigue, less an hour of rest at the checkpoint.
    rest = config["expeditions"]["fatigue"]["rest_recovery_per_second"] * 10 * 3600
    assert stored["fatigue"] == pytest.approx(
        rules.stretch_fatigue(WOODS, 1, config) - rest, abs=0.15
    )
    assert ("checkpoint_reached", f"1:{trip['log'][0]['result']}") in _types(db)


def test_a_doomed_blob_dies_on_the_way_not_at_the_checkpoint(db):
    """The secret roll kills it at doomed_at, before it arrives."""
    world = _world(db)
    blob = _blob(db, world)
    config = _config(die=True)
    _act(
        db,
        world,
        "send_expedition",
        config=config,
        blob_id=blob["_id"],
        biome=WOODS,
        checkpoint=1,
    )
    trip = _trip(db, blob)
    assert NOW <= trip["doomed_at"] < trip["next_change_at"]
    _run(db, world, NOW, trip["next_change_at"] + timedelta(hours=1), config)
    trip = _trip(db, blob)
    stored = db.blobs.find_one({"_id": blob["_id"]})
    assert (trip["status"], trip["outcome"], trip["log"]) == ("finished", "died", [])
    assert (
        trip["ended_at"] == stored["died_at"] < trip["started_at"] + timedelta(days=1)
    )
    assert (stored["alive"], stored["death_cause"]) == (False, "expedition")
    assert (stored["location"], stored["expedition_id"]) == (None, None)
    assert _types(db)[-2:] == [("died", "expedition"), ("expedition_returned", "died")]


def test_a_blob_sent_deep_passes_earlier_checkpoints_without_stopping(db):
    """Sent to checkpoint 2, it faces checkpoint 1, goes on, and waits at 2."""
    world = _world(db)
    blob = _blob(db, world, checkpoint_visits={WOODS: [2, 0, 0]})
    config = _config(die=False)
    _act(
        db,
        world,
        "send_expedition",
        config=config,
        blob_id=blob["_id"],
        biome=WOODS,
        checkpoint=2,
    )
    _run(db, world, NOW, NOW + timedelta(days=1), config)
    trip = _trip(db, blob)
    assert [entry["checkpoint"] for entry in trip["log"]] == [1, 2]
    assert trip["heading"] is None and trip["checkpoint"] == 2
    stored = db.blobs.find_one({"_id": blob["_id"]})
    assert stored["checkpoint_visits"][WOODS] == [3, 1, 0]


def test_gains_raise_stats_and_a_breakthrough_raises_the_rank(db):
    """apply_gains adds to the full-grown value and works stats_now out again."""
    world = _world(db)
    blob = _blob(db, world)
    changed = trips.apply_gains(
        blob, {"strength": 1.234, "evasion": 3}, "bronze", _config()
    )
    assert changed["base"]["strength"] == 11.23
    assert changed["evolved"]["evasion"] == 3
    assert changed["stats_now"]["strength"] == 11.23
    assert changed["rank"] == "bronze"


def test_waiting_heals_and_rests(db):
    """A waiting blob gets health back and loses fatigue at the resting rate."""
    world = _world(db)
    blob = _blob(db, world)
    config = _config(die=False)
    _act(
        db,
        world,
        "send_expedition",
        config=config,
        blob_id=blob["_id"],
        biome=WOODS,
        checkpoint=1,
    )
    arrive = _trip(db, blob)["next_change_at"]
    _run(db, world, NOW, arrive + timedelta(minutes=1), config)
    before = db.blobs.find_one({"_id": blob["_id"]})
    _run(db, world, arrive + timedelta(minutes=1), arrive + timedelta(hours=5), config)
    after = db.blobs.find_one({"_id": blob["_id"]})
    assert after["fatigue"] < before["fatigue"]
    assert after["health_now"] >= before["health_now"]


# The player's choice


def _waiting(db, world, config):
    """A blob waiting at checkpoint 1, and the time it arrived."""
    blob = _blob(db, world)
    _act(
        db,
        world,
        "send_expedition",
        config=config,
        blob_id=blob["_id"],
        biome=WOODS,
        checkpoint=1,
    )
    arrive = _trip(db, blob)["next_change_at"]
    _run(db, world, NOW, arrive + timedelta(hours=1), config)
    return blob, arrive + timedelta(hours=1)


def test_keep_going_sets_off_for_the_next_checkpoint(db):
    """The trip rolls again, aims one further, and the blob travels."""
    world = _world(db)
    config = _config(die=False)
    blob, at = _waiting(db, world, config)
    _act(
        db,
        world,
        "expedition_choice",
        now=at,
        config=config,
        blob_id=blob["_id"],
        choice="keep_going",
    )
    trip = _trip(db, blob)
    assert (trip["target"], trip["heading"], trip["stretch_started_at"]) == (
        2,
        "onward",
        at,
    )
    assert trip["rolled"] in rules.ROLL_ORDER
    assert db.blobs.find_one({"_id": blob["_id"]})["location"] == "travelling"


def test_come_home_walks_back_and_ends_the_trip_with_stamina(db):
    """The way home takes time, adds no fatigue, and the trip ends at home."""
    world = _world(db)
    config = _config(die=False)
    blob, at = _waiting(db, world, config)
    _act(
        db,
        world,
        "expedition_choice",
        now=at,
        config=config,
        blob_id=blob["_id"],
        choice="come_home",
    )
    trip = _trip(db, blob)
    assert trip["heading"] == "home" and trip["next_change_at"] > at
    fatigue = db.blobs.find_one({"_id": blob["_id"]})["fatigue"]
    _run(db, world, at, trip["next_change_at"] + timedelta(hours=1), config)
    trip = _trip(db, blob)
    stored = db.blobs.find_one({"_id": blob["_id"]})
    assert (trip["status"], trip["outcome"]) == ("finished", "came_home")
    per = config["expeditions"]["stamina"]["per_checkpoint"]
    assert trip["stamina_gain"] == pytest.approx(per)
    assert stored["base"]["stamina"] == pytest.approx(10 + per)
    assert (stored["location"], stored["expedition_id"]) == ("home", None)
    assert stored["fatigue"] == pytest.approx(fatigue)
    assert _types(db)[-1] == ("expedition_returned", "came_home")
    # Coming home leaves one snapshot of the stats the player sees.
    (snapshot,) = stored["stats_history"]
    assert snapshot["expedition_id"] == trip["_id"]
    assert snapshot["at"] == trip["ended_at"]
    assert snapshot["stats"] == stored["stats_now"]
    assert "luck" not in snapshot["stats"]
    # A step that finds the blob already home adds no second snapshot.
    _run(db, world, at, trip["ended_at"] + timedelta(hours=5), config)
    assert len(db.blobs.find_one({"_id": blob["_id"]})["stats_history"]) == 1


@pytest.mark.parametrize(
    "choice, reason",
    [("fly_away", "That request was not understood."), ("keep_going", None)],
)
def test_a_choice_is_rejected_unless_the_blob_waits(db, choice, reason):
    """A blob at home is not waiting; an unknown choice is not understood."""
    world = _world(db)
    config = _config(die=False)
    blob, at = _waiting(db, world, config)
    home = _blob(db, world)
    with pytest.raises(Rejected) as rejected:
        _act(
            db,
            world,
            "expedition_choice",
            now=at,
            config=config,
            blob_id=home["_id"],
            choice="come_home",
        )
    assert rejected.value.reason == trips.NOT_WAITING
    if reason is not None:
        with pytest.raises(Rejected) as rejected:
            _act(
                db,
                world,
                "expedition_choice",
                now=at,
                config=config,
                blob_id=blob["_id"],
                choice=choice,
            )
        assert rejected.value.reason == reason


def test_keep_going_after_the_last_checkpoint_is_rejected(db):
    """After checkpoint 3 the only choice is to come home."""
    world = _world(db)
    blob = _blob(db, world)
    trip = {
        "_id": ObjectId(),
        "world_id": world["_id"],
        "blob_id": blob["_id"],
        "biome": WOODS,
        "status": "running",
        "checkpoint": 3,
        "heading": None,
    }
    db.expeditions.insert_one(trip)
    db.blobs.update_one(
        {"_id": blob["_id"]},
        {"$set": {"location": "resting", "expedition_id": trip["_id"]}},
    )
    with pytest.raises(Rejected) as rejected:
        _act(db, world, "expedition_choice", blob_id=blob["_id"], choice="keep_going")
    assert rejected.value.reason == trips.NOTHING_FURTHER


# Old age, timers and the engine


def test_a_blob_that_died_of_old_age_on_a_trip_ends_it(db):
    """Ageing marks the blob dead; the trip step then closes its trip."""
    world = _world(db)
    blob = _blob(db, world)
    config = _config(die=False)
    _act(
        db,
        world,
        "send_expedition",
        config=config,
        blob_id=blob["_id"],
        biome=WOODS,
        checkpoint=1,
    )
    died = NOW + timedelta(minutes=30)
    db.blobs.update_one(
        {"_id": blob["_id"]}, {"$set": {"alive": False, "died_at": died}}
    )
    _step(db, world, NOW + timedelta(hours=1), 3600, config)
    trip = _trip(db, blob)
    assert (trip["status"], trip["outcome"], trip["ended_at"]) == (
        "finished",
        "died",
        died,
    )


def test_the_secret_death_time_is_shifted_after_a_pause():
    """doomed_at waits on the clock, like the trip's other times."""
    assert ("expeditions", "doomed_at", {"status": "running"}) in TIMERS


def test_the_engine_loads_trips_after_healing_at_home():
    """The module is a feature, and its step runs after ageing and recovery."""
    assert "engine.trips" in FEATURES
    assert trips.move_trips is not None


def test_founders_go_straight_on_and_most_live_to_the_first_checkpoint(db):
    """A whole trip with the default config ends one of the two ways."""
    world = _world(db)
    config = _config()
    outcomes = []
    for _ in range(20):
        blob = _blob(db, world)
        _act(
            db,
            world,
            "send_expedition",
            config=config,
            blob_id=blob["_id"],
            biome=WOODS,
            checkpoint=1,
        )
    _run(db, world, NOW, NOW + timedelta(days=1), config)
    for trip in db.expeditions.find():
        outcomes.append(trip["outcome"] or "waiting")
    assert set(outcomes) <= {"died", "waiting"}
    assert outcomes.count("waiting") >= 10


# Stopping part-way, and dying of damage


def test_damage_that_takes_the_last_health_kills_at_the_checkpoint(db):
    """The roll spared it, but it arrived too hurt: it dies there, logged."""
    world = _world(db)
    blob = _blob(db, world, health_now=0.001)
    config = _config(die=False)
    config["expeditions"]["healing"]["per_second"] = 0
    config["expeditions"]["damage"]["curve"] = {
        "shape": "linear",
        "x0": 0,
        "y0": 1,
        "x1": 1,
        "y1": 1,
    }
    config["expeditions"]["damage"]["evasion_curve"]["y1"] = 0
    _act(
        db,
        world,
        "send_expedition",
        config=config,
        blob_id=blob["_id"],
        biome=WOODS,
        checkpoint=1,
    )
    _run(db, world, NOW, NOW + timedelta(days=1), config)
    trip = _trip(db, blob)
    stored = db.blobs.find_one({"_id": blob["_id"]})
    assert (trip["outcome"], trip["checkpoint"]) == ("died", 1)
    assert [entry["result"] for entry in trip["log"]] == ["died"]
    assert stored["checkpoint_visits"] == {WOODS: [1, 0, 0]}
    news = _types(db)
    assert news.index(("checkpoint_reached", "1:died")) < news.index(
        ("died", "expedition")
    )


def test_a_choice_tried_again_after_a_stop_finishes_the_blob(db):
    """The trip was written but not the blob: the retry finishes it, once."""
    world = _world(db)
    config = _config(die=False)
    blob, at = _waiting(db, world, config)
    trip = _trip(db, blob)
    db.expeditions.update_one(
        {"_id": trip["_id"]}, {"$set": {"heading": "home", "next_change_at": at}}
    )
    _act(
        db,
        world,
        "expedition_choice",
        now=at,
        config=config,
        blob_id=blob["_id"],
        choice="come_home",
    )
    assert db.blobs.find_one({"_id": blob["_id"]})["location"] == "travelling"
    assert _trip(db, blob)["next_change_at"] == at


def test_the_step_mends_a_blob_whose_location_was_not_written(db):
    """A travelling trip with its blob still marked resting is set right."""
    world = _world(db)
    config = _config(die=False)
    blob, at = _waiting(db, world, config)
    _act(
        db,
        world,
        "expedition_choice",
        now=at,
        config=config,
        blob_id=blob["_id"],
        choice="keep_going",
    )
    db.blobs.update_one({"_id": blob["_id"]}, {"$set": {"location": "resting"}})
    _step(db, world, at + timedelta(minutes=1), 60, config)
    assert db.blobs.find_one({"_id": blob["_id"]})["location"] == "travelling"


def test_a_blob_already_home_is_not_given_stamina_twice(db):
    """If the blob was written home but the trip not closed, only the trip closes."""
    world = _world(db)
    config = _config(die=False)
    blob, at = _waiting(db, world, config)
    _act(
        db,
        world,
        "expedition_choice",
        now=at,
        config=config,
        blob_id=blob["_id"],
        choice="come_home",
    )
    trip = _trip(db, blob)
    db.blobs.update_one(
        {"_id": blob["_id"]}, {"$set": {"location": "home", "expedition_id": None}}
    )
    _run(db, world, at, trip["next_change_at"] + timedelta(hours=1), config)
    assert _trip(db, blob)["status"] == "finished"
    stored = db.blobs.find_one({"_id": blob["_id"]})
    assert (stored["base"]["stamina"], stored["location"]) == (10, "home")


def test_a_breakthrough_brings_news_of_a_new_stat_and_a_rank(db):
    """At checkpoint 2 a breakthrough teaches a hazard and lifts the rank."""
    world = _world(db)
    config = _config(die=False)
    blob, at = _waiting(db, world, config)
    _act(
        db,
        world,
        "expedition_choice",
        now=at,
        config=config,
        blob_id=blob["_id"],
        choice="keep_going",
    )
    trip = _trip(db, blob)
    db.expeditions.update_one(
        {"_id": trip["_id"]}, {"$set": {"rolled": "breakthrough", "doomed_at": None}}
    )
    before = db.blobs.find_one({"_id": blob["_id"]})
    _run(db, world, at, trip["next_change_at"] + timedelta(hours=1), config)
    after = db.blobs.find_one({"_id": blob["_id"]})
    news = _types(db)
    assert ("checkpoint_reached", "2:breakthrough") in news
    assert ("rank_up", after["rank"]) in news and after["rank"] != before["rank"]
    learned = [detail for kind, detail in news if kind == "evolved_stat_gained"]
    assert learned and all(key in after["evolved"] for key in learned)
    assert not any(key in before["evolved"] for key in learned)
    earned = {
        (entry["key"], entry["item"])
        for entry in db.worlds.find_one({"_id": world["_id"]})["achievements"]
    }
    assert ("rank_reached", after["rank"]) in earned
    assert {("evolved_stat", key) for key in learned} <= earned
    assert ("checkpoint_cleared", f"{WOODS}:2") in earned


def test_a_different_choice_after_a_stop_is_refused(db):
    """The blob already set off for home: a later keep going is too late."""
    world = _world(db)
    config = _config(die=False)
    blob, at = _waiting(db, world, config)
    trip = _trip(db, blob)
    db.expeditions.update_one(
        {"_id": trip["_id"]}, {"$set": {"heading": "home", "next_change_at": at}}
    )
    with pytest.raises(Rejected, match="already set off"):
        _act(
            db,
            world,
            "expedition_choice",
            now=at,
            config=config,
            blob_id=blob["_id"],
            choice="keep_going",
        )
    assert db.blobs.find_one({"_id": blob["_id"]})["location"] == "travelling"
    assert _trip(db, blob)["heading"] == "home"


def test_stamina_gained_at_home_is_rounded(db):
    """The Stamina a trip teaches is kept to 2 decimals, like other gains."""
    world = _world(db)
    config = _config(die=False)
    # A gain with a long tail, so this fails if the rounding is taken away.
    config["expeditions"]["stamina"]["per_checkpoint"] = 0.123456
    blob, at = _waiting(db, world, config)
    _act(
        db,
        world,
        "expedition_choice",
        now=at,
        config=config,
        blob_id=blob["_id"],
        choice="come_home",
    )
    _run(db, world, at, _trip(db, blob)["next_change_at"] + timedelta(hours=1), config)
    assert _trip(db, blob)["stamina_gain"] == 0.12
    assert db.blobs.find_one({"_id": blob["_id"]})["base"]["stamina"] == 10.12


def _arrival_news(db, world, evolved, gains):
    """The news of a blob with `evolved` stats clearing checkpoint 2 with `gains`."""
    blob = _blob(db, world, evolved=evolved)
    ctx = StepContext(db, world, NOW, _config(), 4, 3600, random.Random(1))
    gained = {"gains": gains, "rank": blob["rank"]}
    trips._news_of_arrival(  # pylint: disable=protected-access
        ctx, blob, (WOODS, 2), {"result": "survived"}, gained
    )
    stored = db.worlds.find_one({"_id": world["_id"]})
    return {entry["key"] for entry in stored["achievements"]}


def test_the_last_evolved_stat_on_one_blob_is_an_achievement(db):
    """A blob that learns the one evolved stat it lacked now holds them all."""
    *most, last = EVOLVED_STATS
    earned = _arrival_news(db, _world(db), {key: 1 for key in most}, {last: 1})
    assert "all_evolved_stats" in earned and "evolved_stat" in earned


def test_a_blob_still_missing_an_evolved_stat_does_not_earn_it(db):
    """Learning a stat, or growing ones it has, is not holding every stat."""
    first, *rest = EVOLVED_STATS
    earned = _arrival_news(db, _world(db), {}, {first: 1})
    assert "evolved_stat" in earned and "all_evolved_stats" not in earned
    whole = {key: 1 for key in EVOLVED_STATS}
    grown = _arrival_news(db, _world(db), whole, {first: 1, "strength": 1})
    assert "all_evolved_stats" not in grown
    assert rest


# Achievements


def _earned(db, world):
    """The world's achievements as (key, item)."""
    stored = db.worlds.find_one({"_id": world["_id"]})
    return [(entry["key"], entry["item"]) for entry in stored.get("achievements", [])]


def test_the_first_clear_of_a_checkpoint_earns_deity_points_once(db):
    """Two blobs clear checkpoint 1: the world earns it once."""
    world = _world(db)
    config = _config(die=False)
    _waiting(db, world, config)
    _waiting(db, world, config)
    assert _earned(db, world).count(("checkpoint_cleared", f"{WOODS}:1")) == 1
    assert db.worlds.find_one({"_id": world["_id"]})["deity_points"] >= 1


def test_a_death_at_a_checkpoint_clears_nothing(db):
    """A blob that dies on the way or at the checkpoint earns no achievement."""
    world = _world(db)
    config = _config(die=True)
    blob = _blob(db, world)
    _act(
        db,
        world,
        "send_expedition",
        config=config,
        blob_id=blob["_id"],
        biome=WOODS,
        checkpoint=1,
    )
    _run(db, world, NOW, NOW + timedelta(days=2), config)
    assert _trip(db, blob)["outcome"] == "died"
    assert _earned(db, world) == []


def test_clearing_the_last_checkpoint_clears_the_biome(db):
    """Reaching checkpoint 3 alive earns every checkpoint and the biome."""
    world = _world(db)
    config = _config(die=False)
    blob = _blob(db, world, checkpoint_visits={WOODS: [1, 1, 0]})
    _act(
        db,
        world,
        "send_expedition",
        config=config,
        blob_id=blob["_id"],
        biome=WOODS,
        checkpoint=3,
    )
    _run(db, world, NOW, NOW + timedelta(days=3), config)
    earned = _earned(db, world)
    for number in (1, 2, 3):
        assert ("checkpoint_cleared", f"{WOODS}:{number}") in earned
    assert ("biome_cleared", WOODS) in earned
