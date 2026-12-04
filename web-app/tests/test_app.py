"""Tests for the web app routes."""

from datetime import datetime, timedelta, timezone

from bson import ObjectId


def make_blob(loves, alive=True, hue=200):
    """Build a blob document that follows the data contract."""
    return {
        "generation": 1,
        "genes": {"hue": hue, "size": 50, "eyes": 2, "legs": 4, "spikes": 0},
        "parents": [],
        "loves": loves,
        "alive": alive,
    }


def add_blob(app, loves=0, alive=True, hue=200):
    """Save one blob in the fake database and return its id as text."""
    result = app.db.blobs.insert_one(make_blob(loves, alive, hue))
    return str(result.inserted_id)


def start_generation(app, number, seconds_ago=0):
    """Save a generations document that started the given number of seconds ago."""
    started_at = datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)
    app.db.generations.insert_one({"number": number, "started_at": started_at})


def test_home_without_blobs(client):
    """With an empty database, the home page says there are no blobs."""
    response = client.get("/")
    assert response.status_code == 200
    assert b"No blobs yet." in response.data


def test_home_shows_only_living_blobs(client, app):
    """The home page lists living blobs and leaves out dead ones."""
    add_blob(app, 1, hue=111)
    add_blob(app, 5, hue=222)
    add_blob(app, 9, alive=False, hue=333)

    page = client.get("/").data.decode()

    assert "Living blobs: 2" in page
    assert "hue 111" in page
    assert "hue 222" in page
    assert "hue 333" not in page


def test_home_puts_most_loved_first(client, app):
    """The blob with the most loves comes first on the home page."""
    add_blob(app, 1, hue=111)
    add_blob(app, 5, hue=222)

    page = client.get("/").data.decode()

    assert page.index("hue 222") < page.index("hue 111")


def test_home_shows_generation_and_countdown(client, app):
    """The home page shows the generation number and the time left in it."""
    add_blob(app)
    start_generation(app, 7, seconds_ago=3000)

    page = client.get("/").data.decode()

    assert "Generation 7." in page
    assert "about 600 seconds" in page or "about 599 seconds" in page


def test_home_countdown_never_goes_below_zero(client, app):
    """When a generation is overdue, the countdown shows zero, not a negative number."""
    add_blob(app)
    start_generation(app, 7, seconds_ago=99999)

    page = client.get("/").data.decode()

    assert "Next generation in about 0 seconds." in page


def test_love_adds_one(client, app):
    """Loving a blob returns the new count and saves it."""
    blob_id = add_blob(app, loves=4)
    start_generation(app, 1)

    response = client.post(f"/api/love/{blob_id}")

    assert response.status_code == 200
    assert response.get_json() == {"loves": 5}
    assert app.db.blobs.find_one({"_id": ObjectId(blob_id)})["loves"] == 5


def test_love_twice_is_refused(client, app):
    """The same visitor cannot love the same blob twice in one generation."""
    blob_id = add_blob(app, loves=4)
    start_generation(app, 1)
    client.post(f"/api/love/{blob_id}")

    response = client.post(f"/api/love/{blob_id}")

    assert response.status_code == 409
    assert "already" in response.get_json()["error"]
    assert app.db.blobs.find_one({"_id": ObjectId(blob_id)})["loves"] == 5


def test_love_two_different_blobs(client, app):
    """A visitor can love several different blobs in the same generation."""
    first_id = add_blob(app)
    second_id = add_blob(app)
    start_generation(app, 1)

    assert client.post(f"/api/love/{first_id}").status_code == 200
    assert client.post(f"/api/love/{second_id}").status_code == 200


def test_love_again_in_a_new_generation(client, app):
    """When a new generation starts, the visitor can love the same blob again."""
    blob_id = add_blob(app)
    start_generation(app, 1)
    client.post(f"/api/love/{blob_id}")
    start_generation(app, 2)

    response = client.post(f"/api/love/{blob_id}")

    assert response.status_code == 200
    assert response.get_json() == {"loves": 2}


def test_love_unknown_blob(client, app):
    """A well-formed id that matches no blob gives 404."""
    start_generation(app, 1)

    response = client.post(f"/api/love/{ObjectId()}")

    assert response.status_code == 404
    assert "error" in response.get_json()


def test_love_malformed_id(client, app):
    """Text that is not a valid id gives 404, not a crash."""
    start_generation(app, 1)

    response = client.post("/api/love/not-an-id")

    assert response.status_code == 404
    assert "error" in response.get_json()


def test_love_dead_blob(client, app):
    """A dead blob cannot be loved."""
    blob_id = add_blob(app, alive=False)
    start_generation(app, 1)

    response = client.post(f"/api/love/{blob_id}")

    assert response.status_code == 404
    assert app.db.blobs.find_one({"_id": ObjectId(blob_id)})["loves"] == 0
