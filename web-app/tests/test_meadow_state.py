"""The Meadow asks for its numbers again every few seconds, so they keep up with the engine."""

from bson import ObjectId

from tests.test_love import meadow_data, own_world
from tests.test_world import make_world


def test_state_shows_the_pool_as_the_engine_left_it(client, db, signup):
    """A pool the engine refilled after the page loaded comes back fresh."""
    world_id, _ = own_world(db, signup)
    assert meadow_data(client.get("/").data)["love_pool"] == 40
    db.worlds.update_one({"_id": world_id}, {"$set": {"love_pool": 42}})
    state = client.get("/meadow/state").get_json()
    assert state["world"]["love_pool"] == 42
    assert state["world"]["love_cap"] == 100
    assert state["world"]["living"] == 4


def test_state_cards_follow_the_blobs_love(client, db, signup):
    """A blob's love and love level changed by the engine reach its card."""
    _, pip = own_world(db, signup)
    db.blobs.update_one(
        {"_id": pip["_id"]}, {"$set": {"love": 30, "love_level": "liked"}}
    )
    card = client.get("/meadow/state").get_json()["cards"][str(pip["_id"])]
    assert card["love"] == 30
    assert card["love_level"] == "liked"


def test_state_lists_who_is_home_and_leaves_out_the_dead(client, db, signup):
    """Away blobs keep their card but leave home; dead blobs have neither."""
    world_id, pip = own_world(db, signup)
    db.blobs.update_one({"_id": pip["_id"]}, {"$set": {"location": "travelling"}})
    db.blobs.update_one(
        {"world_id": world_id, "name": "Mo"}, {"$set": {"alive": False}}
    )
    state = client.get("/meadow/state").get_json()
    names = {card["name"] for card in state["cards"].values()}
    assert names == {"Pip", "Bea", "Zed"}
    assert str(pip["_id"]) not in state["home"]
    assert len(state["home"]) == 2


def test_page_starts_with_the_same_home_list(client, db, signup):
    """The page and the state agree on who is home, so nothing reloads for no reason."""
    own_world(db, signup)
    page_home = meadow_data(client.get("/").data)["home"]
    assert sorted(page_home) == sorted(client.get("/meadow/state").get_json()["home"])


def test_state_sends_nothing_secret(client, db, signup):
    """Hidden stats, the seed and the step stay on the server."""
    own_world(db, signup)
    body = client.get("/meadow/state").get_data(as_text=True)
    for secret in ["31337", "987654321", "4242", "hidden", "seed"]:
        assert secret not in body


def test_state_is_only_for_your_own_world(client, db, signup):
    """Another player's world never shows, and no world means not found."""
    make_world(db, ObjectId())
    signup()
    assert client.get("/meadow/state").status_code == 404


def test_state_needs_a_login(client):
    """Signed-out visitors are sent to log in."""
    response = client.get("/meadow/state")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_meadow_page_has_hooks_for_the_live_numbers(client, db, signup):
    """The room and deity chips can be found and updated by the page's script."""
    own_world(db, signup)
    page = client.get("/").get_data(as_text=True)
    for hook in ["data-room-chip", "data-deity-chip", "data-deity-text"]:
        assert hook in page
