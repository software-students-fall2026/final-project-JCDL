"""Naming a child: the request the page sends, and what the page is told."""

from bson import ObjectId

from tests.test_love import meadow_data, own_world
from tests.test_news import MOSS, event, news_world


def test_naming_adds_a_well_formed_name_blob_action(client, db, signup):
    """The name goes to the engine as an action, tidied, and nothing is renamed here."""
    world_id, pip = own_world(db, signup)
    db.actions.delete_many({})
    answer = client.post(f"/blobs/{pip['_id']}/name", json={"name": "  Sir   Pip "})
    assert answer.status_code == 202
    action = db.actions.find_one()
    assert answer.get_json() == {"action_id": str(action["_id"])}
    assert action["type"] == "name_blob"
    assert action["world_id"] == world_id
    assert action["payload"] == {"blob_id": pip["_id"], "name": "Sir Pip"}
    assert action["status"] == "pending"
    assert db.blobs.find_one({"_id": pip["_id"]})["name"] == "Pip"


def test_a_name_must_be_some_text_that_fits(client, db, signup):
    """No name, an empty one, one that is not text and one too long are bad requests."""
    _, pip = own_world(db, signup)
    db.actions.delete_many({})
    url = f"/blobs/{pip['_id']}/name"
    for body in [{}, {"name": "   "}, {"name": 7}, {"name": "a" * 15}, ["Pip"]]:
        assert client.post(url, json=body).status_code == 400
    assert client.post(url, data="not json").status_code == 400
    assert client.post(url, json={"name": "a" * 14}).status_code == 202
    assert db.actions.count_documents({}) == 1


def test_only_your_own_living_blob_can_be_named(client, db, signup):
    """Another player's blob, a dead one and a bad id are not found."""
    world_id, pip = own_world(db, signup)
    db.actions.delete_many({})
    other = db.blobs.insert_one({"world_id": ObjectId(), "alive": True}).inserted_id
    dead = db.blobs.insert_one({"world_id": world_id, "alive": False}).inserted_id
    for blob_id in [other, dead, "nonsense"]:
        assert (
            client.post(f"/blobs/{blob_id}/name", json={"name": "Zed"}).status_code
            == 404
        )
    client.post("/logout")
    assert (
        client.post(f"/blobs/{pip['_id']}/name", json={"name": "Zed"}).status_code
        == 302
    )
    assert db.actions.count_documents({}) == 0


def test_a_card_says_whether_the_player_named_the_blob(client, db, signup):
    """The page asks for a name only for a blob that still has its automatic one."""
    _, pip = own_world(db, signup)
    cards = meadow_data(client.get("/").data)["cards"]
    assert cards[str(pip["_id"])]["named"] is False
    db.blobs.update_one({"_id": pip["_id"]}, {"$set": {"named_by_player": True}})
    cards = meadow_data(client.get("/").data)["cards"]
    assert cards[str(pip["_id"])]["named"] is True


def test_a_birth_in_the_news_offers_naming_only_while_it_can_be_done(
    client, db, signup
):
    """A living child with its automatic name can be named from its birth's line."""
    _, world_id = news_world(db, signup)
    db.blobs.insert_one(
        {
            "_id": MOSS,
            "world_id": world_id,
            "name": "Moss",
            "alive": True,
            "life_stage": "child",
        }
    )
    db.events.insert_one(event("born", [MOSS], minutes=5, world_id=world_id))

    def offered():
        fresh = client.get("/news").get_json()["fresh"]
        assert fresh[0]["text"] == "Moss was born."
        assert all(item["name_id"] is None for item in fresh[1:])
        return fresh[0]["name_id"]

    assert offered() == str(MOSS)
    for change in [
        {"named_by_player": True},
        {"life_stage": "adult"},
        {"alive": False},
    ]:
        db.blobs.update_one({"_id": MOSS}, {"$set": change})
        assert offered() is None
        db.blobs.update_one(
            {"_id": MOSS},
            {"$set": {"named_by_player": False, "life_stage": "child", "alive": True}},
        )
    db.blobs.delete_one({"_id": MOSS})
    assert client.get("/news").get_json()["fresh"][0]["name_id"] is None
