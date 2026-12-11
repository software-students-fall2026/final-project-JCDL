"""Sign up, log in and log out."""

import pytest

from app import create_app


def test_signup_stores_hash_and_logs_in(client, db, signup):
    """Signup stores hash and logs in."""
    response = signup()
    assert response.status_code == 302
    assert response.headers["Location"] == "/"
    user = db.users.find_one({"username": "godzilla"})
    assert user["password_hash"] != "password123"
    assert user["created_at"] == user["last_seen_at"]
    assert client.get("/").status_code == 200


def test_signup_rejects_taken_username(client, db, signup):
    """Signup rejects taken username."""
    signup()
    client.post("/logout")
    response = signup(password="different123")
    assert b"That username is taken." in response.data
    assert db.users.count_documents({}) == 1


@pytest.mark.parametrize(
    "username,password,message",
    [
        ("ab", "password123", b"3 to 20 letters"),
        ("a" * 21, "password123", b"3 to 20 letters"),
        ("bad name!", "password123", b"3 to 20 letters"),
        ("godzilla", "short", b"at least 8 characters"),
    ],
)
def test_signup_rejects_bad_input(db, signup, username, password, message):
    """Signup rejects bad input."""
    response = signup(username, password)
    assert message in response.data
    assert db.users.count_documents({}) == 0
    assert db.actions.count_documents({}) == 0


def test_login_with_right_password(client, signup):
    """Login with right password."""
    signup()
    client.post("/logout")
    response = client.post(
        "/login", data={"username": "godzilla", "password": "password123"}
    )
    assert response.headers["Location"] == "/"
    assert client.get("/").status_code == 200


@pytest.mark.parametrize("username", ["godzilla", "nobody"])
def test_login_with_wrong_details(client, signup, username):
    """Login with wrong details."""
    signup()
    client.post("/logout")
    response = client.post(
        "/login", data={"username": username, "password": "wrongpass1"}
    )
    assert b"Wrong username or password." in response.data
    assert client.get("/").status_code == 302


def test_logout_ends_session(client, signup):
    """Logout ends session."""
    signup()
    response = client.post("/logout")
    assert response.headers["Location"] == "/login"
    assert client.get("/").headers["Location"] == "/login"


def test_pages_render(client):
    """Pages render."""
    assert b"Log in" in client.get("/login").data
    assert b"Sign up" in client.get("/signup").data


def test_deleted_user_session_is_cleared(client, db, signup):
    """Deleted user session is cleared."""
    signup()
    db.users.delete_many({})
    assert client.get("/").headers["Location"] == "/login"


def test_secret_key_required(db, monkeypatch):
    """Secret key required."""
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.setattr("app.load_dotenv", lambda: None)
    with pytest.raises(RuntimeError):
        create_app({"DB": db})


def test_connects_to_mongo_from_environment(monkeypatch):
    """Connects to mongo from environment."""
    monkeypatch.setattr(
        "app.MongoClient", lambda uri: __import__("mongomock").MongoClient()
    )
    flask_app = create_app({"SECRET_KEY": "test"})
    assert flask_app.extensions["db"].name == flask_app.config["MONGO_DBNAME"]


def test_design_assets_are_served(client):
    """The stylesheet, logo and painted meadow from web-app/static are served."""
    for name in ["style.css", "blob-god-logo.svg", "meadow.jpg", "blob.js"]:
        assert client.get(f"/static/{name}").status_code == 200


@pytest.mark.parametrize("path", ["/login", "/signup"])
def test_login_pages_get_decorative_blobs(client, path):
    """With no player yet, login and signup load blob.js and ask it for random blobs."""
    page = client.get(path).data
    assert b"/static/blob.js" in page
    assert b"const real = null;" in page
