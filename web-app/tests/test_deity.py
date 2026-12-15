"""The Deity powers pop-up: points, prices, achievements and the five purchases."""

from datetime import datetime, timezone

import pytest
from bson import ObjectId

from tests.test_world import make_world

WHEN = datetime(2026, 1, 2, tzinfo=timezone.utc)


def own_world(db, signup, **fields):
    """Sign up and give the new player a world with the given fields."""
    signup()
    user = db.users.find_one({"username": "godzilla"})
    world_id = make_world(db, user["_id"])
    db.worlds.update_one({"_id": world_id}, {"$set": fields})
    return world_id


def by_key(rows):
    """Rows from GET /deity keyed by their `key`."""
    return {row["key"]: row for row in rows}


def test_shows_the_worlds_points(client, db, signup):
    """The pop-up shows the points the engine stored."""
    own_world(db, signup, deity_points=7)
    assert client.get("/deity").get_json()["points"] == 7


def test_prices_come_from_config_and_step_up(client, db, signup):
    """Stepped costs rise by their step for each raise or expansion already bought."""
    own_world(db, signup, meadow_expansions=2, love_cap_raises=3)
    db.config.insert_one(
        {
            "_id": "config",
            "deity": {
                "costs": {
                    "open_biome": 9,
                    "matchmake": 4,
                    "make_beloved": 6,
                    "raise_love_cap": {"first": 2, "step": 1},
                    "expand_meadow": {"first": 3, "step": 2},
                }
            },
        }
    )
    rows = by_key(client.get("/deity").get_json()["purchases"])
    assert rows["open_biome"]["price"] == 9
    assert rows["matchmake"]["price"] == 4
    assert rows["make_beloved"]["price"] == 6
    assert rows["raise_love_cap"]["price"] == 2 + 3 * 1
    assert rows["expand_meadow"]["price"] == 3 + 2 * 2


def test_defaults_match_the_engine_before_it_stores_config(client, db, signup):
    """With no config yet, a new world sees the engine's default prices."""
    own_world(db, signup)
    rows = by_key(client.get("/deity").get_json()["purchases"])
    assert [row["price"] for row in rows.values()] == [6, 2, 2, 2, 5]
    assert rows["make_beloved"]["state"] == "on_blob"


def test_room_and_love_words_use_the_world_and_config(client, db, signup):
    """The rows say how much room and love the next purchase adds."""
    own_world(db, signup, capacity=10, meadow_expansions=1, love_cap=150)
    db.config.insert_one(
        {
            "_id": "config",
            "meadow": {"first_room": 2, "room_step": 1},
            "love": {"cap_raise": 50},
        }
    )
    rows = by_key(client.get("/deity").get_json()["purchases"])
    assert "10 blobs now, and 3 more" in rows["expand_meadow"]["blurb"]
    assert "150 love now, 50 more" in rows["raise_love_cap"]["blurb"]


def test_desert_is_offered_until_it_is_open(client, db, signup):
    """The desert is for sale while closed, and shown as open after."""
    world_id = own_world(db, signup, open_biomes=["whispering_woods"])
    row = by_key(client.get("/deity").get_json()["purchases"])["open_biome"]
    assert row["state"] == "buy" and row["biome"] == "sunscorch_desert"
    assert row["title"] == "Open the Sunscorch Desert"

    db.worlds.update_one(
        {"_id": world_id},
        {"$set": {"open_biomes": ["whispering_woods", "sunscorch_desert"]}},
    )
    row = by_key(client.get("/deity").get_json()["purchases"])["open_biome"]
    assert row["state"] == "owned" and row["biome"] is None


def tracks(client):
    """The achievements tree from GET /deity: track title to label to node."""
    tree = client.get("/deity").get_json()["tree"]
    return {
        track["title"]: {node["label"]: node for node in track["nodes"]}
        for track in tree
    }


def test_the_tree_shows_what_each_achievement_pays_and_what_is_earned(
    client, db, signup
):
    """Each node shows its pay from the config and whether the world earned it."""
    own_world(
        db,
        signup,
        achievements=[
            {"key": "new_generation", "item": 1, "points": 1, "earned_at": WHEN},
            {"key": "new_generation", "item": 2, "points": 1, "earned_at": WHEN},
            {"key": "meadow_full", "item": None, "points": 1, "earned_at": WHEN},
            {"key": "evolved_stat", "item": "regen", "points": 1, "earned_at": WHEN},
            {"key": "rank_reached", "item": "hardened", "points": 2, "earned_at": WHEN},
            {
                "key": "checkpoint_cleared",
                "item": "whispering_woods:2",
                "points": 2,
                "earned_at": WHEN,
            },
            {
                "key": "biome_cleared",
                "item": "sunscorch_desert",
                "points": 2,
                "earned_at": WHEN,
            },
            "not an entry",
        ],
    )
    db.config.insert_one(
        {
            "_id": "config",
            "deity": {
                "achievements": {
                    "new_generation": 1,
                    "new_generation_fifth": 5,
                    "checkpoint_cleared": [1, 2, 3],
                    "rank_reached": {"experienced": 1, "hardened": 2},
                    "evolved_stat": [1, 4],
                    "biome_cleared": 2,
                    "meadow_full": 1,
                }
            },
        }
    )
    tree = tracks(client)
    generations = tree["New generations"]
    assert list(generations) == [f"Generation {number}" for number in range(1, 6)]
    assert generations["Generation 2"] == {
        "label": "Generation 2",
        "pays": 1,
        "earned": True,
    }
    assert generations["Generation 3"]["earned"] is False
    assert generations["Generation 5"]["pays"] == 5
    stats = tree["Evolved stats"]
    assert [node["earned"] for node in stats.values()] == [True] + [False] * 4
    assert [node["pays"] for node in stats.values()] == [1, 4, 4, 4, 4]
    assert tree["Ranks"]["Hardened"] == {"label": "Hardened", "pays": 2, "earned": True}
    assert tree["Ranks"]["Experienced"]["earned"] is False
    assert tree["Ranks"]["Master"]["pays"] is None
    woods, desert = tree["Whispering Woods"], tree["Sunscorch Desert"]
    assert [node["earned"] for node in woods.values()] == [False, True, False, False]
    assert [node["pays"] for node in woods.values()] == [1, 2, 3, 2]
    assert desert["All three"]["earned"] is True
    assert desert["Checkpoint 2"]["earned"] is False
    firsts = tree["Firsts"]
    assert firsts["The Meadow is full"]["earned"] is True
    assert firsts["First Beloved"] == {
        "label": "First Beloved",
        "pays": None,
        "earned": False,
    }
    assert not any("wild" in label.lower() for label in firsts)


def test_the_generation_row_moves_on_after_every_fifth(client, db, signup):
    """Once generation 5 is born the tree shows 6 to 10."""
    own_world(
        db,
        signup,
        achievements=[
            {"key": "new_generation", "item": number, "points": 1, "earned_at": WHEN}
            for number in range(1, 6)
        ],
    )
    generations = tracks(client)["New generations"]
    assert list(generations) == [f"Generation {number}" for number in range(6, 11)]
    assert not any(node["earned"] for node in generations.values())


def test_an_empty_payment_list_pays_nothing_known(client, db, signup):
    """A list with no entries shows no pay instead of breaking the tree."""
    own_world(db, signup)
    db.config.insert_one(
        {"_id": "config", "deity": {"achievements": {"checkpoint_cleared": []}}}
    )
    assert tracks(client)["Whispering Woods"]["Checkpoint 1"]["pays"] is None


def test_matchmake_offers_only_adults_at_home_that_can_still_breed(client, db, signup):
    """Children, blobs away, the dead and blobs with no breedings left are left out."""
    world_id = own_world(db, signup)
    db.config.insert_one({"_id": "config", "breeding": {"max_times_bred": 2}})
    db.blobs.update_one({"name": "Mo"}, {"$set": {"location": "travelling"}})
    db.blobs.update_one({"name": "Bea"}, {"$set": {"life_stage": "child"}})
    db.blobs.update_one({"name": "Zed"}, {"$set": {"alive": False}})
    db.blobs.update_one({"name": "Pip"}, {"$set": {"times_bred": 1}})
    spent = {
        "world_id": world_id,
        "name": "Old",
        "alive": True,
        "life_stage": "adult",
        "location": "home",
        "times_bred": 2,
        "born_at": WHEN,
    }
    db.blobs.insert_one(spent)
    db.blobs.insert_one({**spent, "_id": ObjectId(), "world_id": ObjectId()})
    adults = client.get("/deity").get_json()["adults"]
    pip = db.blobs.find_one({"world_id": world_id, "name": "Pip"})
    assert adults == [{"id": str(pip["_id"]), "name": "Pip", "genes": {}, "left": 1}]


def test_matchmake_uses_the_engines_default_before_it_stores_config(client, db, signup):
    """With no config, a blob that has bred three times is left out."""
    own_world(db, signup)
    db.blobs.update_one({"name": "Pip"}, {"$set": {"times_bred": 3}})
    db.blobs.update_one({"name": "Mo"}, {"$set": {"times_bred": 2}})
    names = {blob["name"] for blob in client.get("/deity").get_json()["adults"]}
    assert names == {"Mo", "Bea", "Zed"}


def test_growing_purchases_say_how_much_they_add(client, db, signup):
    """A bigger love pool and a bigger Meadow show what the next one adds."""
    own_world(db, signup, meadow_expansions=2)
    db.config.insert_one(
        {
            "_id": "config",
            "love": {"cap_raise": 7},
            "meadow": {"first_room": 2, "room_step": 3},
        }
    )
    rows = by_key(client.get("/deity").get_json()["purchases"])
    assert rows["raise_love_cap"]["adds"] == 7
    assert rows["expand_meadow"]["adds"] == 2 + 2 * 3


def test_pop_up_needs_a_world_and_a_login(client, signup):
    """No world is not found, and no login goes to the login page."""
    assert client.get("/deity").status_code == 302
    signup()
    assert client.get("/deity").status_code == 404
    assert client.post("/deity/expand_meadow").status_code == 404


@pytest.mark.parametrize("purchase", ["expand_meadow", "raise_love_cap"])
def test_purchases_without_payload_add_their_action(client, db, signup, purchase):
    """Expanding and raising the cap need nothing but the world."""
    world_id = own_world(db, signup, deity_points=0)
    response = client.post(f"/deity/{purchase}")
    assert response.status_code == 202
    action = db.actions.find_one({"type": purchase})
    assert response.get_json() == {"action_id": str(action["_id"])}
    assert action["world_id"] == world_id
    assert action["user_id"] == db.users.find_one()["_id"]
    assert action["payload"] == {}
    assert action["status"] == "pending"
    assert action["reason"] is None and action["handled_at"] is None


def test_points_are_left_for_the_engine_to_judge(client, db, signup):
    """With no points at all, the action still goes to the engine, which decides."""
    world_id = own_world(db, signup, deity_points=0)
    assert client.post("/deity/expand_meadow").status_code == 202
    assert db.worlds.find_one({"_id": world_id})["deity_points"] == 0


def test_open_biome_sends_a_known_biome(client, db, signup):
    """open_biome carries the biome, and an unknown biome is turned away."""
    own_world(db, signup)
    assert client.post("/deity/open_biome", json={"biome": "moon"}).status_code == 400
    assert client.post("/deity/open_biome").status_code == 400
    response = client.post("/deity/open_biome", json={"biome": "sunscorch_desert"})
    assert response.status_code == 202
    action = db.actions.find_one({"type": "open_biome"})
    assert action["payload"] == {"biome": "sunscorch_desert"}


def test_matchmake_sends_two_own_blobs(client, db, signup):
    """Matchmake names two different living blobs of the player's own world."""
    world_id = own_world(db, signup)
    pip = db.blobs.find_one({"world_id": world_id, "name": "Pip"})["_id"]
    mo = db.blobs.find_one({"world_id": world_id, "name": "Mo"})["_id"]
    response = client.post(
        "/deity/matchmake", json={"blob_a": str(pip), "blob_b": str(mo)}
    )
    assert response.status_code == 202
    assert db.actions.find_one({"type": "matchmake"})["payload"] == {
        "blob_a": pip,
        "blob_b": mo,
    }


def test_matchmake_turns_away_bad_pairs(client, db, signup):
    """The same blob twice, a missing one, a bad id or another player's blob is a 400."""
    world_id = own_world(db, signup)
    pip = str(db.blobs.find_one({"world_id": world_id, "name": "Pip"})["_id"])
    theirs = db.blobs.find_one({"world_id": make_world(db, ObjectId())})["_id"]
    for body in (
        {"blob_a": pip, "blob_b": pip},
        {"blob_a": pip},
        {"blob_a": pip, "blob_b": "not-an-id"},
        {"blob_a": pip, "blob_b": 12},
        {"blob_a": pip, "blob_b": str(theirs)},
    ):
        assert client.post("/deity/matchmake", json=body).status_code == 400
    assert db.actions.count_documents({"type": "matchmake"}) == 0


def test_make_beloved_needs_an_own_living_blob(client, db, signup):
    """make_beloved names one living blob of the player's world."""
    world_id = own_world(db, signup)
    pip = db.blobs.find_one({"world_id": world_id, "name": "Pip"})["_id"]
    db.blobs.update_one({"name": "Zed"}, {"$set": {"alive": False}})
    zed = db.blobs.find_one({"world_id": world_id, "name": "Zed"})["_id"]
    assert (
        client.post("/deity/make_beloved", json={"blob_id": str(zed)}).status_code
        == 400
    )
    response = client.post("/deity/make_beloved", json={"blob_id": str(pip)})
    assert response.status_code == 202
    assert db.actions.find_one({"type": "make_beloved"})["payload"] == {"blob_id": pip}


def test_unknown_purchase_is_not_found(client, db, signup):
    """Only the five purchases exist; nothing else becomes an action."""
    own_world(db, signup)
    assert client.post("/deity/give_love").status_code == 404
    assert client.post("/deity/delete_account").status_code == 404
    assert db.actions.count_documents({"world_id": {"$ne": None}}) == 0


def test_engine_answer_reaches_the_page(client, db, signup):
    """The page reads the engine's "can't be done yet" through /actions/<id>."""
    own_world(db, signup)
    action_id = client.post("/deity/raise_love_cap").get_json()["action_id"]
    db.actions.update_one(
        {"_id": ObjectId(action_id)},
        {
            "$set": {
                "status": "rejected",
                "reason": "That can't be done yet.",
                "handled_at": WHEN,
            }
        },
    )
    answer = client.get(f"/actions/{action_id}").get_json()
    assert answer == {"status": "rejected", "reason": "That can't be done yet."}


def test_deity_chip_opens_the_pop_up(client, db, signup):
    """The Meadow's deity chip is a button and the page loads the pop-up's script."""
    own_world(db, signup, deity_points=3)
    page = client.get("/").data
    assert b"data-deity-chip" in page
    assert b"3 deity points. See how to earn and spend them" in page
    assert b"deity.js" in page


def test_generations_pay_by_their_place_in_each_five(client, db, signup):
    """A list of payments is read as the engine reads it: 1, 1, 2, 2, then 3."""
    own_world(
        db,
        signup,
        achievements=[
            {"key": "new_generation", "item": number, "points": 1, "earned_at": WHEN}
            for number in range(1, 6)
        ],
    )
    db.config.insert_one(
        {
            "_id": "config",
            "deity": {"achievements": {"new_generation": [1, 1, 2, 2, 3]}},
        }
    )
    generations = tracks(client)["New generations"]
    assert [node["pays"] for node in generations.values()] == [1, 1, 2, 2, 3]
    assert list(generations)[0] == "Generation 6"
    db.config.update_one(
        {"_id": "config"}, {"$set": {"deity.achievements.new_generation": []}}
    )
    assert tracks(client)["New generations"]["Generation 6"]["pays"] is None
    db.config.update_one(
        {"_id": "config"}, {"$set": {"deity.achievements.new_generation": 2}}
    )
    assert tracks(client)["New generations"]["Generation 10"]["pays"] == 2
