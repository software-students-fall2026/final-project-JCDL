"""Each player asks for their own world and sees only that world."""

from datetime import datetime, timezone

from bson import ObjectId

from app.world import stage_blobs


def make_world(db, user_id):
    """A world as the engine would store it, with the fields that must stay private."""
    world_id = db.worlds.insert_one(
        {
            "user_id": user_id,
            "status": "active",
            "created_at": datetime(2026, 1, 1, tzinfo=timezone.utc),
            "seed": 987654321,
            "step": 4242,
        }
    ).inserted_id
    for name in ["Pip", "Mo", "Bea", "Zed"]:
        db.blobs.insert_one(
            {
                "world_id": world_id,
                "name": name,
                "alive": True,
                "life_stage": "adult",
                "location": "home",
                "born_at": datetime(2026, 1, 1, tzinfo=timezone.utc),
                "hidden": {"luck": 31337},
            }
        )
    return world_id


def test_signup_requests_a_world(db, signup):
    """Signup requests a world."""
    signup()
    user = db.users.find_one({"username": "godzilla"})
    action = db.actions.find_one()
    assert db.actions.count_documents({}) == 1
    assert action["user_id"] == user["_id"]
    assert action["world_id"] is None
    assert action["type"] == "create_world"
    assert action["payload"] == {}
    assert action["status"] == "pending"
    assert action["reason"] is None
    assert action["handled_at"] is None
    assert action["created_at"] is not None


def test_web_app_never_writes_worlds(db, signup):
    """Web app never writes worlds."""
    signup()
    assert db.worlds.count_documents({}) == 0


def test_waiting_page_while_pending(client, signup):
    """Waiting page while pending."""
    signup()
    assert b"Your world is being made" in client.get("/").data


def test_start_world_does_not_duplicate_pending(client, db, signup):
    """Start world does not duplicate pending."""
    signup()
    client.post("/world/new")
    assert db.actions.count_documents({"type": "create_world"}) == 1


def test_start_world_after_rejection(client, db, signup):
    """Start world after rejection."""
    signup()
    db.actions.update_many({}, {"$set": {"status": "rejected"}})
    assert b"Start a world" in client.get("/").data
    response = client.post("/world/new")
    assert response.headers["Location"] == "/"
    assert db.actions.count_documents({"status": "pending"}) == 1


def test_no_request_when_world_active(client, db, signup):
    """No request when world active."""
    signup()
    user = db.users.find_one()
    db.actions.update_many({}, {"$set": {"status": "done"}})
    make_world(db, user["_id"])
    client.post("/world/new")
    assert db.actions.count_documents({"status": "pending"}) == 0


def test_shows_own_world_only(client, db, signup):
    """Shows own world only."""
    make_world(db, ObjectId())  # someone else's world
    db.blobs.update_many({}, {"$set": {"name": "Stranger"}})
    signup()
    user = db.users.find_one()
    make_world(db, user["_id"])
    page = client.get("/").data
    assert b"Your Meadow" in page
    for name in [b"Pip", b"Mo", b"Bea", b"Zed"]:
        assert name in page
    assert b"Stranger" not in page


def test_private_fields_never_reach_page(client, db, signup):
    """Private fields never reach page."""
    signup()
    user = db.users.find_one()
    make_world(db, user["_id"])
    page = client.get("/").data
    for secret in [user["password_hash"].encode(), b"987654321", b"4242", b"31337"]:
        assert secret not in page


def test_loading_world_updates_last_seen(client, db, signup):
    """Loading world updates last seen."""
    signup()
    user = db.users.find_one()
    old = datetime(2020, 1, 1, tzinfo=timezone.utc)
    db.users.update_one({"_id": user["_id"]}, {"$set": {"last_seen_at": old}})
    make_world(db, user["_id"])
    client.get("/")
    seen = db.users.find_one()["last_seen_at"]
    assert seen.replace(tzinfo=timezone.utc) > old


def test_stage_shows_real_genes_of_blobs_at_home(client, db, signup):
    """The stage draws the player's own blobs at home from their stored genes."""
    signup()
    user = db.users.find_one()
    make_world(db, user["_id"])
    genes = {
        "hue": 271,
        "eyes": 3,
        "legs": 4,
        "spikes": 7,
        "shape": "dome",
        "element": "frost",
    }
    db.blobs.update_one({"name": "Pip"}, {"$set": {"genes": genes}})
    db.blobs.update_one({"name": "Zed"}, {"$set": {"location": "quest"}})
    page = client.get("/").data.decode()
    assert '"hue": 271' in page and '"element": "frost"' in page
    assert "const real = null;" not in page
    real = page.split("const real = ")[1].split(";")[0]
    assert '"Pip"' in real and '"Zed"' not in real


def test_stage_blobs_sends_only_what_drawing_needs():
    """Only name, genes and life stage reach the stage, never hidden stats."""
    blobs = [
        {
            "name": "Pip",
            "genes": {"hue": 5},
            "life_stage": "child",
            "location": "home",
            "hidden": {"luck": 1},
            "stats_now": {"strength": 3},
        },
        {"name": "Mo", "life_stage": "adult", "location": "home"},
        {"name": "Bea", "genes": {}, "life_stage": "elder", "location": "quest"},
    ]
    assert stage_blobs(blobs) == [
        {"name": "Pip", "genes": {"hue": 5}, "life_stage": "child"},
        {"name": "Mo", "genes": {}, "life_stage": "adult"},
    ]


def test_no_world_means_no_stage_blobs(client, signup):
    """Before a world exists the home stage stays empty, without random blobs."""
    signup()
    assert "const real = [];" in client.get("/").data.decode()
