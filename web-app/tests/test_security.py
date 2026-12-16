"""The login cookie's flags."""

from app import create_app


def session_cookie(response):
    """The Set-Cookie header that carries the login session."""
    return next(
        header
        for header in response.headers.getlist("Set-Cookie")
        if header.startswith("session=")
    )


def test_login_cookie_is_samesite_lax_and_not_secure_by_default(signup):
    """Over plain HTTP the cookie must not be marked secure, or login breaks."""
    cookie = session_cookie(signup())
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

