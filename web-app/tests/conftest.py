"""Shared fixtures: an app backed by mongomock, never a real database."""

import mongomock
import pytest

from app import create_app


@pytest.fixture(name="db")
def fixture_db():
    """A fresh in-memory database for each test."""
    return mongomock.MongoClient()["blob_god_test"]


@pytest.fixture(name="app")
def fixture_app(db):
    """The app, wired to the in-memory database."""
    return create_app({"TESTING": True, "SECRET_KEY": "test", "DB": db})


@pytest.fixture(name="signup")
def fixture_signup(client):
    """Sign up through the real form and return the response."""

    def do_signup(username="godzilla", password="password123"):
        return client.post("/signup", data={"username": username, "password": password})

    return do_signup
