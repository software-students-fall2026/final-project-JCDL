"""The family tree shows every blob in the player's own world, living and dead."""

from datetime import datetime, timedelta, timezone

from bson import ObjectId

from app.family import tree_blob

START = datetime(2026, 1, 1, tzinfo=timezone.utc)


def add_blob(db, world_id, name, **fields):
    """A blob as the engine stores it, born one day after the one before."""
    born = START + timedelta(days=db.blobs.count_documents({}))
    blob = {
        "world_id": world_id,
        "name": name,
        "alive": True,
        "origin": "founder",
        "generation": 0,
        "parents": [],
        "life_stage": "adult",
        "location": "home",
        "genes": {"hue": 120, "eyes": 2},
        "born_at": born,
        "hidden": {"luck": 31337},
        "stats_now": {"strength": 4242},
        "love": 77,
    }
    blob.update(fields)
    return db.blobs.insert_one(blob).inserted_id


def family_world(db, user_id):
    """Four founders, one of them dead, and a child of two of them."""
    world_id = db.worlds.insert_one(
        {"user_id": user_id, "status": "active", "seed": 987654321, "step": 1}
    ).inserted_id
    pip = add_blob(db, world_id, "Pip")
    fern = add_blob(
        db,
        world_id,
        "Fern",
        alive=False,
        location=None,
        died_at=START,
        life_stage="elder",
    )
    add_blob(db, world_id, "Dew")
    add_blob(db, world_id, "Thistle", location="travelling")
    add_blob(
        db,
        world_id,
        "Moss",
        origin="born",
        generation=1,
        parents=[pip, fern],
        life_stage="child",
    )
    return world_id


def signed_in_with_world(db, signup):
    """Sign up and give the new player a family."""
    signup()
    user = db.users.find_one()
    family_world(db, user["_id"])
    return user


def test_tree_lists_every_blob_living_and_dead_oldest_first(client, db, signup):
    """The dead founder is in the tree, and blobs come in the order they arrived."""
    signed_in_with_world(db, signup)
    blobs = client.get("/family").get_json()["blobs"]
    assert [blob["name"] for blob in blobs] == ["Pip", "Fern", "Dew", "Thistle", "Moss"]
    fern = blobs[1]
    assert fern["alive"] is False
    assert all(blob["alive"] for blob in blobs if blob["name"] != "Fern")


def test_child_points_at_both_parents_by_id(client, db, signup):
    """A child carries its parents' ids, so the page can draw the lines."""
    signed_in_with_world(db, signup)
    blobs = {blob["name"]: blob for blob in client.get("/family").get_json()["blobs"]}
    moss = blobs["Moss"]
    assert moss["generation"] == 1
    assert moss["parents"] == [blobs["Pip"]["id"], blobs["Fern"]["id"]]
    assert blobs["Pip"]["parents"] == []
    assert blobs["Pip"]["generation"] == 0


def test_tree_shows_where_a_blob_is(client, db, signup):
    """Away blobs say so, and a dead blob has no location."""
    signed_in_with_world(db, signup)
    blobs = {blob["name"]: blob for blob in client.get("/family").get_json()["blobs"]}
    assert blobs["Thistle"]["location"] == "travelling"
    assert blobs["Pip"]["location"] == "home"
    assert blobs["Fern"]["location"] is None


def test_tree_shows_only_the_players_own_world(client, db, signup):
    """Another player's blobs never appear."""
    other_world = db.worlds.insert_one(
        {"user_id": ObjectId(), "status": "active"}
    ).inserted_id
    add_blob(db, other_world, "Stranger")
    signed_in_with_world(db, signup)
    names = [blob["name"] for blob in client.get("/family").get_json()["blobs"]]
    assert "Stranger" not in names
    assert len(names) == 5


def test_tree_sends_nothing_private(client, db, signup):
    """Hidden stats, stats, love, the seed and the step stay on the server."""
    signed_in_with_world(db, signup)
    body = client.get("/family").get_data(as_text=True)
    for secret in ["31337", "4242", "987654321", "hidden", "stats_now", "love"]:
        assert secret not in body
    keys = set(client.get("/family").get_json()["blobs"][0])
    assert keys == {
        "id",
        "name",
        "genes",
        "life_stage",
        "generation",
        "parents",
        "origin",
        "alive",
        "location",
    }


def test_tree_is_not_found_without_a_world(client, signup):
    """A player whose world is not made yet has no tree."""
    signup()
    assert client.get("/family").status_code == 404


def test_tree_needs_a_login(client):
    """Signed-out visitors are sent to log in."""
    response = client.get("/family")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_half_written_blob_still_has_a_place():
    """Missing fields fall back to a living founder-row blob with no parents."""
    blob_id = ObjectId()
    assert tree_blob({"_id": blob_id}) == {
        "id": str(blob_id),
        "name": None,
        "genes": {},
        "life_stage": None,
        "generation": 0,
        "parents": [],
        "origin": None,
        "alive": True,
        "location": None,
    }


def test_meadow_family_button_opens_the_tree(client, db, signup):
    """The Family corner button is live and the page loads the tree module."""
    signed_in_with_world(db, signup)
    page = client.get("/").get_data(as_text=True)
    assert "data-family-tree" in page
    assert "family-tree.js" in page


def test_a_blobs_stats_history_is_numbers_the_player_may_see(client, db, signup):
    """Oldest first, numbered by trip, with no hidden stat and no stray value."""
    signup()
    user = db.users.find_one({"username": "godzilla"})
    world_id = family_world(db, user["_id"])
    history = [
        {
            "at": START,
            "expedition_id": ObjectId(),
            "stats": {"strength": 10, "luck": 31337},
        },
        "not an entry",
        {"stats": None},
        {"stats": {"strength": 11.5, "regen": 2, "speed": "fast", "health": True}},
    ]
    pip = add_blob(db, world_id, "Pipkin", stats_history=history)
    answer = client.get(f"/blobs/{pip}/stats-history")
    assert answer.get_json() == {
        "history": [
            {"trip": 1, "stats": {"strength": 10}},
            {"trip": 2, "stats": {"strength": 11.5, "regen": 2}},
        ]
    }
    assert "31337" not in answer.get_data(as_text=True)


def test_a_long_history_keeps_the_newest_trips_and_their_numbers(client, db, signup):
    """Fifty trips home show as trips 11 to 50."""
    signup()
    user = db.users.find_one({"username": "godzilla"})
    world_id = family_world(db, user["_id"])
    history = [{"stats": {"strength": number}} for number in range(50)]
    pip = add_blob(db, world_id, "Pipkin", stats_history=history)
    shown = client.get(f"/blobs/{pip}/stats-history").get_json()["history"]
    assert [entry["trip"] for entry in shown] == list(range(11, 51))
    assert shown[0]["stats"] == {"strength": 10}


def test_a_blob_with_no_trips_has_an_empty_history(client, db, signup):
    """A blob that never came home, or was stored before the field, has none."""
    signup()
    user = db.users.find_one({"username": "godzilla"})
    world_id = family_world(db, user["_id"])
    pip = add_blob(db, world_id, "Pipkin")
    assert client.get(f"/blobs/{pip}/stats-history").get_json() == {"history": []}


def test_stats_history_is_only_for_the_players_own_blobs(client, db, signup):
    """Another world's blob, a bad id and a signed-out visitor all get nothing."""
    signup()
    user = db.users.find_one({"username": "godzilla"})
    family_world(db, user["_id"])
    other = db.worlds.insert_one({"user_id": ObjectId(), "status": "active"})
    theirs = add_blob(
        db, other.inserted_id, "Theirs", stats_history=[{"stats": {"strength": 9}}]
    )
    assert client.get(f"/blobs/{theirs}/stats-history").status_code == 404
    assert client.get("/blobs/not-an-id/stats-history").status_code == 404
    assert client.get(f"/blobs/{ObjectId()}/stats-history").status_code == 404
    client.post("/logout")
    assert client.get(f"/blobs/{theirs}/stats-history").status_code == 302


def test_stats_history_needs_a_world(client, signup):
    """A player with no world yet has no blobs to graph."""
    signup()
    assert client.get(f"/blobs/{ObjectId()}/stats-history").status_code == 404
