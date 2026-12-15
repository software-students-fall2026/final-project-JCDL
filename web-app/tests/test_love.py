"""Giving love from the Meadow, and the stats card each blob opens."""

import json
import re

from bson import ObjectId

from app.world import LOVE_PER_TAP, blob_cards, spendable
from tests.test_world import make_world


def own_world(db, signup):
    """Sign up and give the new player a world. Returns the world and one blob."""
    signup()
    user = db.users.find_one({"username": "godzilla"})
    world_id = make_world(db, user["_id"])
    db.worlds.update_one(
        {"_id": world_id}, {"$set": {"love_pool": 40, "love_cap": 100}}
    )
    return world_id, db.blobs.find_one({"world_id": world_id, "name": "Pip"})


def meadow_data(page):
    """The JSON the Meadow page hands to its scripts."""
    found = re.search(
        rb'<script type="application/json" id="meadow-data">(.*?)</script>', page, re.S
    )
    return json.loads(found.group(1))


def test_tap_adds_a_well_formed_give_love_action(client, db, signup):
    """Tap adds a well formed give love action."""
    world_id, blob = own_world(db, signup)
    response = client.post(f"/blobs/{blob['_id']}/love")
    assert response.status_code == 202
    action = db.actions.find_one({"type": "give_love"})
    assert response.get_json() == {"action_id": str(action["_id"])}
    assert action["user_id"] == db.users.find_one()["_id"]
    assert action["world_id"] == world_id
    assert action["payload"] == {"blob_id": blob["_id"], "amount": LOVE_PER_TAP}
    assert action["status"] == "pending"
    assert action["reason"] is None and action["handled_at"] is None


def test_web_app_leaves_love_to_the_engine(client, db, signup):
    """The page asks; it never changes the pool or the blob itself."""
    world_id, blob = own_world(db, signup)
    client.post(f"/blobs/{blob['_id']}/love")
    assert db.worlds.find_one({"_id": world_id})["love_pool"] == 40
    assert "love" not in db.blobs.find_one({"_id": blob["_id"]})


def test_cannot_love_another_players_blob(client, db, signup):
    """Cannot love another players blob."""
    own_world(db, signup)
    other_world = make_world(db, ObjectId())
    theirs = db.blobs.find_one({"world_id": other_world})
    assert client.post(f"/blobs/{theirs['_id']}/love").status_code == 404
    assert db.actions.count_documents({"type": "give_love"}) == 0


def test_cannot_love_a_dead_blob_or_a_bad_id(client, db, signup):
    """Cannot love a dead blob or a bad id."""
    _, blob = own_world(db, signup)
    db.blobs.update_one({"_id": blob["_id"]}, {"$set": {"alive": False}})
    assert client.post(f"/blobs/{blob['_id']}/love").status_code == 404
    assert client.post("/blobs/not-an-id/love").status_code == 404
    assert client.post(f"/blobs/{ObjectId()}/love").status_code == 404


def test_love_needs_a_world_and_a_login(client, signup):
    """Love needs a world and a login."""
    blob_id = ObjectId()
    assert client.post(f"/blobs/{blob_id}/love").status_code == 302
    signup()
    assert client.post(f"/blobs/{blob_id}/love").status_code == 404


def test_status_while_pending_then_done(client, db, signup):
    """Status while pending then done."""
    world_id, blob = own_world(db, signup)
    action_id = client.post(f"/blobs/{blob['_id']}/love").get_json()["action_id"]
    assert client.get(f"/actions/{action_id}").get_json() == {
        "status": "pending",
        "reason": None,
    }

    db.actions.update_one({"_id": ObjectId(action_id)}, {"$set": {"status": "done"}})
    db.worlds.update_one({"_id": world_id}, {"$set": {"love_pool": 35.4}})
    db.blobs.update_one(
        {"_id": blob["_id"]}, {"$set": {"love": 25, "love_level": "liked"}}
    )
    answer = client.get(f"/actions/{action_id}").get_json()
    assert answer["status"] == "done"
    assert answer["love_pool"] == 35 and answer["love_cap"] == 100
    assert answer["love"] == 25 and answer["love_level"] == "liked"


def test_status_shows_the_engines_reason(client, db, signup):
    """Status shows the engines reason."""
    _, blob = own_world(db, signup)
    action_id = client.post(f"/blobs/{blob['_id']}/love").get_json()["action_id"]
    db.actions.update_one(
        {"_id": ObjectId(action_id)},
        {"$set": {"status": "rejected", "reason": "Not enough love in the pool"}},
    )
    answer = client.get(f"/actions/{action_id}").get_json()
    assert answer == {"status": "rejected", "reason": "Not enough love in the pool"}


def test_status_only_for_your_own_actions(client, db, signup):
    """Status only for your own actions."""
    signup()
    theirs = db.actions.insert_one(
        {"user_id": ObjectId(), "status": "pending"}
    ).inserted_id
    assert client.get(f"/actions/{theirs}").status_code == 404
    assert client.get("/actions/nope").status_code == 404


def test_meadow_hands_cards_to_the_page(client, db, signup):
    """Meadow hands cards to the page."""
    _, blob = own_world(db, signup)
    db.blobs.update_one(
        {"_id": blob["_id"]},
        {
            "$set": {
                "love": 30,
                "love_level": "liked",
                "rank": "rookie",
                "stats_now": {"strength": 7},
            }
        },
    )
    page = client.get("/").data
    data = meadow_data(page)
    card = data["cards"][str(blob["_id"])]
    assert (
        card["name"] == "Pip"
        and card["love_level"] == "liked"
        and card["rank"] == "rookie"
    )
    assert card["love_max"] == 50  # the engine's default until it stores its config
    assert data["per_tap"] == LOVE_PER_TAP and data["love_pool"] == 40
    assert b"blob-card.js" in page and b"meadow.js" in page
    assert b"Right-click it to see its stats" in page
    assert b"31337" not in page  # hidden stats never reach the page


def test_card_uses_the_engines_love_limit(client, db, signup):
    """Card uses the engines love limit."""
    _, blob = own_world(db, signup)
    db.config.insert_one({"_id": "config", "love": {"most_per_blob": 60}})
    card = meadow_data(client.get("/").data)["cards"][str(blob["_id"])]
    assert card["love_max"] == 60


def test_love_bar_is_full_where_loved_starts(client, db, signup):
    """The card's love bar fills at Loved, which is when Beloved is offered."""
    _, blob = own_world(db, signup)
    card = meadow_data(client.get("/").data)["cards"][str(blob["_id"])]
    assert card["love_full"] == 40  # the engine's default start of Loved
    db.config.insert_one(
        {"_id": "config", "love": {"most_per_blob": 60, "level_starts": {"loved": 45}}}
    )
    card = meadow_data(client.get("/").data)["cards"][str(blob["_id"])]
    assert card["love_full"] == 45 and card["love_max"] == 60


def test_cards_hide_secret_stats_and_name_parents():
    """Cards hide secret stats and name parents."""
    mum, dad = ObjectId(), ObjectId()
    blobs = [
        {"_id": mum, "name": "Mum", "parents": []},
        {"_id": dad, "name": "Dad"},
        {
            "_id": ObjectId(),
            "name": "Kid",
            "parents": [mum, dad],
            "mutations": ["speed", "luck", "talent", "hue"],
            "hidden": {"luck": 9},
            "stats_now": {"speed": 4},
        },
    ]
    cards = blob_cards(blobs, 100)
    kid = cards[str(blobs[2]["_id"])]
    assert kid["parents"] == ["Mum", "Dad"]
    assert kid["mutations"] == ["speed", "hue"]
    assert "hidden" not in kid and "luck" not in json.dumps(kid)
    assert (
        cards[str(mum)]["parents"] == [] and cards[str(mum)]["love_level"] == "stranger"
    )


def test_cards_look_up_parents_who_are_not_at_home(client, db, signup):
    """A parent away or dead is still named on the card."""
    world_id, blob = own_world(db, signup)
    gone = db.blobs.insert_one(
        {"world_id": world_id, "name": "Old Fern", "alive": False}
    ).inserted_id
    db.blobs.update_one({"_id": blob["_id"]}, {"$set": {"parents": [gone, ObjectId()]}})
    card = meadow_data(client.get("/").data)["cards"][str(blob["_id"])]
    assert card["parents"] == ["Old Fern", "Unknown"]


def test_cards_carry_friendship_tiers_without_strength():
    """Cards carry friendship tiers without strength."""
    pal, old, ghost = ObjectId(), ObjectId(), ObjectId()
    blob = {
        "_id": ObjectId(),
        "friends": [
            {"blob_id": pal, "strength": 42.5, "tier": "close_friends"},
            {"blob_id": ghost, "strength": 3, "tier": "not_a_tier"},
            {"strength": 1, "tier": "friends"},
            old,  # not the contract's shape, so skipped
        ],
    }
    card = blob_cards([blob], 100)[str(blob["_id"])]
    assert card["friends"] == {str(pal): "close_friends"}
    assert "42.5" not in json.dumps(card)


def test_meadow_page_sends_friends_and_the_relationships_button(client, db, signup):
    """The page hands each card its friends, and loads the card that shows them."""
    world_id, pip = own_world(db, signup)
    mo = db.blobs.find_one({"world_id": world_id, "name": "Mo"})
    db.blobs.update_one(
        {"_id": pip["_id"]},
        {
            "$set": {
                "friends": [{"blob_id": mo["_id"], "strength": 9, "tier": "friends"}]
            }
        },
    )
    cards = meadow_data(client.get("/").data)["cards"]
    assert cards[str(pip["_id"])]["friends"] == {str(mo["_id"]): "friends"}
    assert cards[str(mo["_id"])]["friends"] == {}


def test_pool_shows_only_love_that_can_be_spent(client, db, signup):
    """A pool of 4.6 shows as 4 everywhere, so the page never offers a tap the engine refuses."""
    world_id, blob = own_world(db, signup)
    db.worlds.update_one({"_id": world_id}, {"$set": {"love_pool": 4.6}})
    assert meadow_data(client.get("/").data)["love_pool"] == 4
    assert client.get("/meadow/state").get_json()["world"]["love_pool"] == 4

    action_id = client.post(f"/blobs/{blob['_id']}/love").get_json()["action_id"]
    db.actions.update_one({"_id": ObjectId(action_id)}, {"$set": {"status": "done"}})
    db.worlds.update_one({"_id": world_id}, {"$set": {"love_pool": 39.9}})
    assert client.get(f"/actions/{action_id}").get_json()["love_pool"] == 39


def test_spendable_rounds_down_and_treats_missing_as_zero():
    """Whole numbers stay, fractions round down, and a missing pool is empty."""
    assert spendable(5) == 5
    assert spendable(4.999) == 4
    assert spendable(None) == 0
