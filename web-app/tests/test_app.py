"""Tests for the web app routes."""


def make_blob(loves, alive=True, hue=200):
    """Build a blob document that follows the data contract."""
    return {
        "generation": 1,
        "genes": {"hue": hue, "size": 50, "eyes": 2, "legs": 4, "spikes": 0},
        "parents": [],
        "loves": loves,
        "alive": alive,
    }


def test_home_without_blobs(client):
    """With an empty database, the home page says there are no blobs."""
    response = client.get("/")
    assert response.status_code == 200
    assert b"No blobs yet." in response.data


def test_home_shows_only_living_blobs(client, app):
    """The home page lists living blobs and leaves out dead ones."""
    app.db.blobs.insert_many(
        [make_blob(1, hue=111), make_blob(5, hue=222), make_blob(9, False, hue=333)]
    )

    page = client.get("/").data.decode()

    assert "Living blobs: 2" in page
    assert "hue 111" in page
    assert "hue 222" in page
    assert "hue 333" not in page


def test_home_puts_most_loved_first(client, app):
    """The blob with the most loves comes first on the home page."""
    app.db.blobs.insert_many([make_blob(1, hue=111), make_blob(5, hue=222)])

    page = client.get("/").data.decode()

    assert page.index("hue 222") < page.index("hue 111")
