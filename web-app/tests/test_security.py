"""The login cookie's flags, and posts sent from another site."""

import pytest

from app import create_app


def session_cookie(response):
    """The Set-Cookie header that carries the login session."""
    return next(
        header
        for header in response.headers.getlist("Set-Cookie")
        if header.startswith("session=")
    )


def test_login_cookie_is_samesite_lax_and_not_secure_by_default(db, monkeypatch):
    """Over plain HTTP the cookie must not be marked secure, or login breaks."""
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DB": db})
    cookie = session_cookie(
        app.test_client().post(
            "/signup", data={"username": "godzilla", "password": "password123"}
        )
    )
    assert "SameSite=Lax" in cookie
    assert "Secure" not in cookie


def test_login_cookie_is_secure_when_turned_on(db, monkeypatch):
    """SESSION_COOKIE_SECURE=true marks the cookie for HTTPS only."""
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "true")
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DB": db})
    response = app.test_client().post(
        "/signup", data={"username": "godzilla", "password": "password123"}
    )
    assert "Secure" in session_cookie(response)


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "http://evil.example"},
        {"Origin": "null"},
        {"Referer": "http://evil.example/page"},
        {"Origin": "http://evil.example", "Referer": "http://localhost/"},
    ],
)
def test_post_from_another_site_is_refused(client, db, signup, headers):
    """A forged delete-account post is refused and the account stays."""
    signup()
    response = client.post("/account/delete", headers=headers)
    assert response.status_code == 403
    assert db.users.count_documents({}) == 1
    assert client.get("/").status_code == 200


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "http://localhost"},
        {"Referer": "http://localhost/"},
        {"Origin": "https://localhost"},
        {},
    ],
)
def test_post_from_this_site_still_works(client, signup, headers):
    """Same-site posts, and posts with no source header, go through."""
    signup()
    response = client.post("/logout", headers=headers)
    assert response.status_code == 302
    assert client.get("/").headers["Location"] == "/login"


def test_get_from_another_site_is_allowed(client, signup):
    """Following a link from another site still opens the page."""
    signup()
    response = client.get("/", headers={"Referer": "http://evil.example/"})
    assert response.status_code == 200


def test_signup_and_login_from_this_site_still_work(client):
    """The login forms post with this site's Origin and must still work."""
    same = {"Origin": "http://localhost"}
    form = {"username": "godzilla", "password": "password123"}
    assert client.post("/signup", data=form, headers=same).status_code == 302
    client.post("/logout", headers=same)
    assert client.post("/login", data=form, headers=same).status_code == 302
