"""users.last_seen_at moves on every request from a logged-in player."""

from datetime import datetime, timezone

import pytest
from flask import g

OLD = datetime(2020, 1, 1, tzinfo=timezone.utc)


def last_seen(db):
    """The stored last_seen_at, as an aware time."""
    return db.users.find_one()["last_seen_at"].replace(tzinfo=timezone.utc)


@pytest.fixture(name="seen_long_ago")
def fixture_seen_long_ago(db, signup):
    """A logged-in player whose last_seen_at is set back to 2020."""
    signup()
    db.users.update_one({}, {"$set": {"last_seen_at": OLD}})


@pytest.mark.usefixtures("seen_long_ago")
@pytest.mark.parametrize("path", ["/", "/news", "/family", "/deity", "/meadow/state"])
def test_any_page_or_json_request_updates_last_seen(client, db, path):
    """Pages other than home, and the JSON the pages ask for, count as seen."""
    client.get(path)
    assert last_seen(db) > OLD


@pytest.mark.usefixtures("seen_long_ago")
def test_a_post_updates_last_seen(client, db):
    """A click that posts, such as opening the news, counts as seen."""
    client.post("/news/seen", json={})
    assert last_seen(db) > OLD


@pytest.mark.usefixtures("seen_long_ago")
def test_static_files_do_not_update_last_seen(client, db):
    """Images and scripts load with every page, so they are left out."""
    client.get("/static/style.css")
    assert last_seen(db) == OLD


def test_logged_out_visitor_writes_nothing(client, db, signup):
    """A visitor without a login session never touches users."""
    signup()
    client.post("/logout")
    db.users.update_one({}, {"$set": {"last_seen_at": OLD}})
    client.get("/login")
    assert last_seen(db) == OLD


def test_g_user_keeps_the_earlier_last_seen(app, db):
    """Code later in the request can still read when the player was last seen."""
    own = app.test_client()
    own.post("/signup", data={"username": "godzilla", "password": "password123"})
    db.users.update_one({}, {"$set": {"last_seen_at": OLD}})
    with own:
        own.get("/news")
        assert g.user["last_seen_at"].replace(tzinfo=timezone.utc) == OLD
    assert last_seen(db) > OLD
