"""Expeditions on the page: the map, the stats check and the two requests."""

from datetime import datetime, timedelta, timezone

import pytest
from bson import ObjectId

from app import expedition
from app.expedition import colour, curve_value, trip_gains, trip_summary
from tests.test_world import make_world

WOODS, DESERT = "whispering_woods", "sunscorch_desert"
NOW = datetime(2026, 1, 2, 12, tzinfo=timezone.utc)
CONFIG = {
    "_id": "config",
    "time": {"speed": 2},
    "expeditions": {
        "biomes": {
            WOODS: {
                "checkpoints": [
                    {
                        "recommended": {"strength": 12, "speed": 12},
                        "travel_seconds": 60,
                    },
                    {
                        "recommended": {"strength": 14, "physical_resistance": 6},
                        "travel_seconds": 300,
                    },
                    {"recommended": {"strength": 20}, "travel_seconds": 600},
                ]
            },
            DESERT: {"checkpoints": [{"recommended": {"strength": 20}}]},
        },
        "readiness": {"low_at": 0.75},
        "fatigue": {"tired_share": 0.4},
        "travel": {
            "speed_curve": {"shape": "linear", "x0": 0, "y0": 2, "x1": 20, "y1": 1},
            "known_path_factor": 0.5,
        },
    },
}


def own_world(db, signup, **blob_fields):
    """A signed-up player's world with config, and Pip set up as the tests need."""
    signup()
    user = db.users.find_one({"username": "godzilla"})
    world_id = make_world(db, user["_id"])
    db.config.insert_one(CONFIG)
    fields = {
        "stats_now": {"strength": 12, "speed": 10, "health": 10, "stamina": 10},
        "health_now": 10,
        "fatigue": 0,
        **blob_fields,
    }
    db.blobs.update_one({"world_id": world_id, "name": "Pip"}, {"$set": fields})
    return world_id, db.blobs.find_one({"world_id": world_id, "name": "Pip"})


def running_trip(db, world_id, blob, **fields):
    """A running trip of the blob, with the secrets a browser must never get."""
    trip = {
        "world_id": world_id,
        "blob_id": blob["_id"],
        "biome": WOODS,
        "status": "running",
        "checkpoint": 1,
        "target": 1,
        "heading": None,
        "stretch_started_at": None,
        "next_change_at": None,
        "doomed_at": datetime(2031, 3, 4),
        "rolled": "breakthrough",
        "log": [],
        **fields,
    }
    trip["_id"] = db.expeditions.insert_one(trip).inserted_id
    db.blobs.update_one(
        {"_id": blob["_id"]},
        {"$set": {"location": "resting", "expedition_id": trip["_id"]}},
    )
    return trip


# Curves and colours


@pytest.mark.parametrize(
    ("curve", "x", "expected"),
    [
        ({"shape": "linear", "x0": 0, "y0": 2, "x1": 20, "y1": 1}, 10, 1.5),
        ({"shape": "linear", "x0": 0, "y0": 2, "x1": 20, "y1": 1}, -5, 2),
        ({"shape": "linear", "x0": 0, "y0": 2, "x1": 20, "y1": 1}, 99, 1),
        ({"shape": "logistic", "y0": 0, "y1": 4, "midpoint": 3, "steepness": 2}, 3, 2),
        ({"shape": "exponential", "y0": 1.3, "y1": 0.5, "rate": 0.05}, 0, 1.3),
        ({"shape": "squiggle"}, 7, 1),
    ],
)
def test_a_curve_is_read_as_the_contract_describes_it(curve, x, expected):
    """The three shapes, flat ends on a line, and 1 for a shape nobody knows."""
    assert curve_value(curve, x) == pytest.approx(expected)


def test_an_exponential_curve_closes_in_on_its_far_value():
    """Far along, the curve is at y1 and never past it."""
    curve = {"shape": "exponential", "y0": 1.3, "y1": 0.5, "rate": 0.05}
    assert curve_value(curve, 1000) == pytest.approx(0.5)
    assert 0.5 < curve_value(curve, 12) < 1.3


@pytest.mark.parametrize(
    ("has", "expected"),
    [(12, "green"), (15, "green"), (11.9, "gold"), (9, "gold"), (8.9, "red")],
)
def test_a_stat_is_coloured_by_how_it_compares(has, expected):
    """Green at the level, gold down to three quarters of it, red below."""
    assert colour(has, 12, 0.75) == expected


def test_a_stat_the_blob_lacks_is_red():
    """A missing evolved stat counts as none at all."""
    assert colour(None, 6, 0.75) == "red"


# Trips on the cards


def test_a_waiting_blob_shows_only_its_latest_checkpoints_gains():
    """While it waits the card shows the checkpoint it is at, not the whole trip."""
    log = [
        {"checkpoint": 1, "result": "breakthrough", "gains": {"strength": 2}},
        {"checkpoint": 2, "result": "grew", "gains": {"strength": 0.5, "speed": 1}},
    ]
    assert trip_gains(log, waiting=True) == ({"strength": 0.5, "speed": 1}, False)
    assert trip_gains(log, waiting=False) == ({"strength": 2.5, "speed": 1}, True)
    assert trip_gains([], waiting=True) == ({}, False)
    assert trip_gains(None, waiting=False) == ({}, False)


def test_a_travelling_trip_says_how_far_along_it_is():
    """A quarter of the way through a 400 second stretch, 300 seconds are left."""
    start = NOW - timedelta(seconds=100)
    trip = {
        "biome": WOODS,
        "checkpoint": 1,
        "target": 2,
        "heading": "onward",
        "stretch_started_at": start.replace(tzinfo=None),
        "next_change_at": (start + timedelta(seconds=400)).replace(tzinfo=None),
        "log": [{"checkpoint": 1, "result": "grew", "gains": {"speed": 1}}],
    }
    summary = trip_summary(trip, NOW)
    assert summary["state"] == "exploring"
    assert summary["share"] == 0.25
    assert summary["seconds_left"] == 300
    assert summary["biome_name"] == "Whispering Woods"
    assert (summary["checkpoint"], summary["target"]) == (1, 2)
    assert summary["gains"] == {"speed": 1}


def test_a_stretch_that_is_over_never_runs_past_its_end():
    """A late engine leaves the blob at the end of the stretch, with nothing left."""
    trip = {
        "biome": WOODS,
        "heading": "home",
        "stretch_started_at": NOW - timedelta(seconds=90),
        "next_change_at": NOW - timedelta(seconds=30),
    }
    summary = trip_summary(trip, NOW)
    assert (summary["state"], summary["share"], summary["seconds_left"]) == (
        "coming_home",
        1.0,
        0,
    )


def test_a_waiting_trip_has_no_countdown():
    """Only the player's choice moves a waiting blob on."""
    summary = trip_summary({"biome": DESERT, "checkpoint": 2, "heading": None}, NOW)
    assert (summary["state"], summary["share"], summary["seconds_left"]) == (
        "waiting",
        0.0,
        None,
    )


def test_cards_carry_the_trip_but_never_its_secrets(client, db, signup):
    """An away blob's card has its trip. The roll and the doom stay on the server."""
    world_id, pip = own_world(db, signup, checkpoint_visits={WOODS: [2, 0, 0]})
    running_trip(db, world_id, pip)
    other_world = ObjectId()
    db.expeditions.insert_one(
        {"world_id": other_world, "blob_id": pip["_id"], "status": "running"}
    )
    for path in ("/meadow/state", "/"):
        body = client.get(path).get_data(as_text=True)
        for secret in ("doomed_at", "rolled", "2031", "breakthrough"):
            assert secret not in body
    cards = client.get("/meadow/state").get_json()["cards"]
    card = cards[str(pip["_id"])]
    assert card["trip"]["state"] == "waiting"
    assert card["trip"]["checkpoint"] == 1
    assert card["visits"] == {WOODS: [2, 0, 0]}
    at_home = [one for one in cards.values() if one["name"] != "Pip"]
    assert all(one["trip"] is None and one["visits"] == {} for one in at_home)


def test_a_finished_trip_is_not_on_the_card(client, db, signup):
    """Only a running trip counts."""
    world_id, pip = own_world(db, signup)
    running_trip(db, world_id, pip, status="finished")
    card = client.get("/meadow/state").get_json()["cards"][str(pip["_id"])]
    assert card["trip"] is None


# The map


def test_the_map_lists_each_biome_and_what_has_been_reached(client, db, signup):
    """The Woods are open, the Desert locked, and a cleared checkpoint is marked."""
    world_id, _ = own_world(db, signup)
    db.worlds.update_one(
        {"_id": world_id},
        {
            "$set": {
                "open_biomes": [WOODS],
                "achievements": [
                    {"key": "checkpoint_cleared", "item": f"{WOODS}:2"},
                    {"key": "rank_reached", "item": f"{WOODS}:1"},
                    "not an entry",
                ],
            }
        },
    )
    biomes = client.get("/expeditions/map").get_json()["biomes"]
    assert [(b["key"], b["name"], b["open"]) for b in biomes] == [
        (WOODS, "Whispering Woods", True),
        (DESERT, "Sunscorch Desert", False),
    ]
    assert biomes[0]["checkpoints"] == [
        {"number": 1, "reached": False},
        {"number": 2, "reached": True},
        {"number": 3, "reached": False},
    ]
    assert len(biomes[1]["checkpoints"]) == 1


def test_the_map_works_before_the_engine_stores_its_config(client, db, signup):
    """With no config the biomes still show, with no checkpoints yet."""
    signup()
    make_world(db, db.users.find_one()["_id"])
    biomes = client.get("/expeditions/map").get_json()["biomes"]
    assert [b["open"] for b in biomes] == [True, False]
    assert all(b["checkpoints"] == [] for b in biomes)


# The stats check


def test_the_plan_shows_each_destination_with_its_own_stats_check(client, db, signup):
    """Checkpoint 2 needs checkpoint 1 reached first, and times add up."""
    _, pip = own_world(db, signup, checkpoint_visits={WOODS: [1, 0, 0]})
    plan = client.get(f"/expeditions/plan/{pip['_id']}?biome={WOODS}").get_json()
    assert plan["name"] == "Pip"
    assert (plan["tired"], plan["hurt"]) == (False, False)
    first, second, third = plan["destinations"]
    assert [d["allowed"] for d in (first, second, third)] == [True, True, False]
    assert [d["visits"] for d in (first, second, third)] == [1, 0, 0]
    # Speed 10 on the line from 2 to 1 is 1.5. The known first stretch is halved,
    # and the world runs at speed 2.
    assert first["about_seconds"] == round(60 * 1.5 * 0.5 / 2)
    assert second["about_seconds"] == round((60 * 1.5 * 0.5 + 300 * 1.5) / 2)
    assert first["check"] == [
        {"key": "strength", "recommended": 12, "has": 12, "colour": "green"},
        {"key": "speed", "recommended": 12, "has": 10, "colour": "gold"},
    ]
    assert second["check"] == [
        {"key": "strength", "recommended": 14, "has": 12, "colour": "gold"},
        {"key": "physical_resistance", "recommended": 6, "has": None, "colour": "red"},
    ]


def test_the_plan_warns_about_a_tired_or_hurt_blob(client, db, signup):
    """Past the tired share, or under the hurt share of its Health."""
    _, pip = own_world(db, signup, fatigue=4.1, health_now=5.9)
    plan = client.get(f"/expeditions/plan/{pip['_id']}?biome={WOODS}").get_json()
    assert (plan["tired"], plan["hurt"]) == (True, True)
    db.blobs.update_one({"_id": pip["_id"]}, {"$set": {"fatigue": 4, "health_now": 6}})
    plan = client.get(f"/expeditions/plan/{pip['_id']}?biome={WOODS}").get_json()
    assert (plan["tired"], plan["hurt"]) == (False, False)


def test_a_stopped_clock_gives_no_time(client, db, signup):
    """At speed 0 nothing arrives, so the page shows no estimate."""
    _, pip = own_world(db, signup)
    db.config.update_one({"_id": "config"}, {"$set": {"time.speed": 0}})
    plan = client.get(f"/expeditions/plan/{pip['_id']}?biome={WOODS}").get_json()
    assert plan["destinations"][0]["about_seconds"] is None


def test_a_waiting_blob_gets_its_two_choices(client, db, signup):
    """Keep going shows the next checkpoint's check. Home is the known way back."""
    world_id, pip = own_world(db, signup, checkpoint_visits={WOODS: [1, 0, 0]})
    running_trip(db, world_id, pip, checkpoint=1)
    plan = client.get(f"/expeditions/plan/{pip['_id']}").get_json()
    assert "destinations" not in plan
    onward = plan["onward"]
    assert (onward["biome"], onward["checkpoint"]) == (WOODS, 1)
    assert onward["home_seconds"] == round(60 * 1.5 * 0.5 / 2)
    assert onward["next"]["checkpoint"] == 2
    assert onward["next"]["about_seconds"] == round(300 * 1.5 / 2)
    assert [row["key"] for row in onward["next"]["check"]] == [
        "strength",
        "physical_resistance",
    ]


def test_at_the_last_checkpoint_there_is_nowhere_further(client, db, signup):
    """After checkpoint 3 the only choice is to come home."""
    world_id, pip = own_world(db, signup)
    running_trip(db, world_id, pip, checkpoint=3)
    onward = client.get(f"/expeditions/plan/{pip['_id']}").get_json()["onward"]
    assert onward["next"] is None
    assert onward["home_seconds"] == round((60 + 300 + 600) * 1.5 * 0.5 / 2)


def test_a_waiting_blob_whose_trip_is_gone_has_no_choices(client, db, signup):
    """A blob marked resting with no running trip gets nothing to choose."""
    _, pip = own_world(db, signup, location="resting", expedition_id=ObjectId())
    assert client.get(f"/expeditions/plan/{pip['_id']}").get_json()["onward"] is None


def test_the_plan_is_only_for_your_own_living_blobs(client, db, signup):
    """A bad id, another world's blob, a dead blob or no biome is refused."""
    world_id, pip = own_world(db, signup)
    stranger = db.blobs.insert_one({"world_id": ObjectId(), "alive": True})
    assert client.get("/expeditions/plan/nonsense").status_code == 404
    assert (
        client.get(
            f"/expeditions/plan/{stranger.inserted_id}?biome={WOODS}"
        ).status_code
        == 404
    )
    assert client.get(f"/expeditions/plan/{pip['_id']}").status_code == 400
    assert client.get(f"/expeditions/plan/{pip['_id']}?biome=moon").status_code == 400
    db.blobs.update_one({"_id": pip["_id"]}, {"$set": {"alive": False}})
    assert (
        client.get(f"/expeditions/plan/{pip['_id']}?biome={WOODS}").status_code == 404
    )
    assert db.worlds.count_documents({"_id": world_id}) == 1


# Sending and choosing


def test_sending_adds_one_action_for_the_engine(client, db, signup):
    """The request becomes a pending send_expedition action and changes no blob."""
    world_id, pip = own_world(db, signup)
    db.actions.delete_many({})
    body = {"blob_id": str(pip["_id"]), "biome": WOODS, "checkpoint": 2}
    response = client.post("/expeditions/send", json=body)
    assert response.status_code == 202
    action = db.actions.find_one()
    assert str(action["_id"]) == response.get_json()["action_id"]
    assert (action["type"], action["status"]) == ("send_expedition", "pending")
    assert action["world_id"] == world_id
    assert action["payload"] == {"blob_id": pip["_id"], "biome": WOODS, "checkpoint": 2}
    assert db.blobs.find_one({"_id": pip["_id"]})["location"] == "home"


@pytest.mark.parametrize(
    "change",
    [
        {"biome": "moon"},
        {"checkpoint": 0},
        {"checkpoint": 4},
        {"checkpoint": "2"},
        {"checkpoint": True},
        {"checkpoint": 1.5},
        {"blob_id": "nonsense"},
        {"blob_id": None},
        {"blob_id": str(ObjectId())},
    ],
)
def test_a_badly_formed_send_adds_no_action(client, db, signup, change):
    """A wrong biome, checkpoint or blob is refused before the engine sees it."""
    _, pip = own_world(db, signup)
    db.actions.delete_many({})
    body = {"blob_id": str(pip["_id"]), "biome": WOODS, "checkpoint": 1, **change}
    assert client.post("/expeditions/send", json=body).status_code == 400
    assert db.actions.count_documents({}) == 0


@pytest.mark.parametrize("choice", ["keep_going", "come_home"])
def test_choosing_adds_one_action_for_the_engine(client, db, signup, choice):
    """Either choice becomes a pending expedition_choice action."""
    _, pip = own_world(db, signup)
    db.actions.delete_many({})
    body = {"blob_id": str(pip["_id"]), "choice": choice}
    assert client.post("/expeditions/choice", json=body).status_code == 202
    action = db.actions.find_one()
    assert (action["type"], action["status"]) == ("expedition_choice", "pending")
    assert action["payload"] == {"blob_id": pip["_id"], "choice": choice}


def test_a_badly_formed_choice_adds_no_action(client, db, signup):
    """An unknown choice, another world's blob or no body is refused."""
    _, pip = own_world(db, signup)
    stranger = db.blobs.insert_one({"world_id": ObjectId(), "alive": True})
    db.actions.delete_many({})
    bad = [
        {"blob_id": str(pip["_id"]), "choice": "run"},
        {"blob_id": str(stranger.inserted_id), "choice": "come_home"},
        ["come_home"],
    ]
    for body in bad:
        assert client.post("/expeditions/choice", json=body).status_code == 400
    assert client.post("/expeditions/send", json=["x"]).status_code == 400
    assert db.actions.count_documents({}) == 0


def test_expeditions_need_a_login_and_a_world(client, signup):
    """A visitor goes to the login page. A player with no world gets not found."""
    assert client.get("/expeditions/map").status_code == 302
    assert client.post("/expeditions/send", json={}).status_code == 302
    signup()
    assert client.get("/expeditions/map").status_code == 404
    assert client.get(f"/expeditions/plan/{ObjectId()}").status_code == 404
    assert client.post("/expeditions/send", json={}).status_code == 404
    assert client.post("/expeditions/choice", json={}).status_code == 404


def test_visits_are_padded_to_three_checkpoints():
    """A missing biome, or a short list, counts as never reached."""
    assert expedition.visits_of({}, WOODS) == [0, 0, 0]
    assert expedition.visits_of({"checkpoint_visits": {WOODS: [2]}}, WOODS) == [2, 0, 0]


def test_a_travelling_blob_has_no_plan(client, db, signup):
    """A blob on the road can be neither sent nor asked to choose."""
    _, pip = own_world(db, signup, location="travelling")
    url = f"/expeditions/plan/{pip['_id']}?biome={WOODS}"
    assert client.get(url).status_code == 400


def test_the_plan_shows_what_new_ground_pays(client, db, signup):
    """Only checkpoints no blob of the world has cleared pay, and each pays once."""
    world_id, pip = own_world(db, signup, checkpoint_visits={WOODS: [1, 1, 0]})
    db.config.update_one(
        {"_id": "config"},
        {
            "$set": {
                "deity.achievements": {
                    "checkpoint_cleared": [1, 2, 3],
                    "biome_cleared": 2,
                }
            }
        },
    )
    url = f"/expeditions/plan/{pip['_id']}?biome={WOODS}"
    plan = client.get(url).get_json()
    # Nothing is cleared: the trip pays for every checkpoint on the way, and
    # the last one also pays for the whole biome.
    assert [d["earns"] for d in plan["destinations"]] == [1, 3, 8]
    db.worlds.update_one(
        {"_id": world_id},
        {
            "$set": {
                "achievements": [
                    {"key": "checkpoint_cleared", "item": f"{WOODS}:1"},
                    {"key": "checkpoint_cleared", "item": f"{WOODS}:3"},
                    {"key": "biome_cleared", "item": WOODS},
                    "not an entry",
                ]
            }
        },
    )
    plan = client.get(url).get_json()
    assert [d["earns"] for d in plan["destinations"]] == [0, 2, 2]


def test_a_waiting_blob_sees_what_the_next_checkpoint_pays(client, db, signup):
    """Keep going shows the points for the next checkpoint alone."""
    world_id, pip = own_world(db, signup)
    db.config.update_one(
        {"_id": "config"},
        {"$set": {"deity.achievements": {"checkpoint_cleared": [1, 2, 3]}}},
    )
    running_trip(db, world_id, pip, checkpoint=1)
    onward = client.get(f"/expeditions/plan/{pip['_id']}").get_json()["onward"]
    assert onward["next"]["earns"] == 2
    # With no payment in the config it pays nothing known.
    db.config.update_one({"_id": "config"}, {"$unset": {"deity": ""}})
    onward = client.get(f"/expeditions/plan/{pip['_id']}").get_json()["onward"]
    assert onward["next"]["earns"] == 0


def test_new_ground_can_pay_by_biome(client, db, signup):
    """A mapping in the config pays by the biome and the checkpoint."""
    _, pip = own_world(db, signup)
    pays = {f"{WOODS}:1": 1, f"{WOODS}:2": 1, f"{WOODS}:3": 3, f"{DESERT}:1": 2}
    db.config.update_one(
        {"_id": "config"},
        {"$set": {"deity.achievements": {"checkpoint_cleared": pays}}},
    )
    plan = client.get(f"/expeditions/plan/{pip['_id']}?biome={WOODS}").get_json()
    assert [d["earns"] for d in plan["destinations"]] == [1, 2, 5]
    plan = client.get(f"/expeditions/plan/{pip['_id']}?biome={DESERT}").get_json()
    assert [d["earns"] for d in plan["destinations"]] == [2]
