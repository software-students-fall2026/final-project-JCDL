"""Deleting an account from the Profile pop-up."""

from tests.test_world import make_world


def _ready(db, signup):
    """A logged-in player with an active world and no pending actions."""
    signup()
    user = db.users.find_one()
    db.actions.update_many({}, {"$set": {"status": "done"}})
    make_world(db, user["_id"])
    return user


def test_profile_offers_delete(client, db, signup):
    """The Profile pop-up has Delete my account, with a second step."""
    _ready(db, signup)
    page = client.get("/").data
    assert b"Delete my account" in page
    assert b'action="/account/delete"' in page


def test_delete_account_logs_out_and_asks_the_engine(client, db, signup):
    """The user goes at once, and the engine is asked to delete the rest."""
    user = _ready(db, signup)
    response = client.post("/account/delete")
    assert response.headers["Location"] == "/login"
    assert db.users.count_documents({}) == 0
    action = db.actions.find_one({"type": "delete_account"})
    assert action["user_id"] == user["_id"]
    assert action["world_id"] is None
    assert action["status"] == "pending"
    # Logged out: the Meadow sends the visitor to log in.
    assert client.get("/").headers["Location"] == "/login"


def test_deleted_username_is_free_again(client, db, signup):
    """A new player can take the name straight away."""
    _ready(db, signup)
    client.post("/account/delete")
    response = signup()
    assert response.headers["Location"] == "/"
    assert db.users.count_documents({}) == 1


def test_delete_needs_a_login(client, db):
    """A visitor who is not logged in cannot delete anything."""
    response = client.post("/account/delete")
    assert response.headers["Location"] == "/login"
    assert db.actions.count_documents({}) == 0
