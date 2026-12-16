"""Sign up, log in and log out. Login sessions live in signed cookies."""

import functools
import re
from urllib.parse import urlsplit

from bson import ObjectId
from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from pymongo.errors import DuplicateKeyError
from werkzeug.security import check_password_hash, generate_password_hash

from app.db import get_db, now, request_action, request_world

bp = Blueprint("auth", __name__)

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,20}$")
MIN_PASSWORD_LENGTH = 8


def validate(username, password):
    """The first problem with a signup form, in words the player can read, or None."""
    if not USERNAME_PATTERN.match(username):
        return "Usernames are 3 to 20 letters, digits or underscores."
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"Passwords need at least {MIN_PASSWORD_LENGTH} characters."
    return None


SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


@bp.before_app_request
def refuse_cross_site_post():
    """Refuse a form post or click that another site sent as this player.

    Browsers name the page a post came from in `Origin`, or else `Referer`.
    Only the host is compared, so a proxy in front that adds HTTPS still
    matches. A post that names neither header (not a browser) is let through;
    the SameSite cookie covers older browsers.
    """
    if request.method in SAFE_METHODS:
        return
    source = request.headers.get("Origin") or request.headers.get("Referer")
    if source and urlsplit(source).netloc != request.host:
        abort(403)


@bp.before_app_request
def load_user():
    """Put the logged-in user, without the password hash, on g.user.

    Every request from a logged-in player, apart from static files, also
    updates `users.last_seen_at`. g.user keeps the earlier value.
    """
    g.user = None
    user_id = session.get("user_id")
    if user_id and ObjectId.is_valid(user_id):
        users = get_db().users
        g.user = users.find_one({"_id": ObjectId(user_id)}, {"password_hash": 0})
        if g.user is None:
            session.clear()
        elif request.endpoint != "static":
            users.update_one({"_id": g.user["_id"]}, {"$set": {"last_seen_at": now()}})


def login_required(view):
    """Send a visitor who is not logged in to the login page."""

    @functools.wraps(view)
    def wrapped(**kwargs):
        if g.user is None:
            return redirect(url_for("auth.login"))
        return view(**kwargs)

    return wrapped


@bp.route("/signup", methods=("GET", "POST"))
def signup():
    """Create an account, log it in and ask the engine for its world."""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        error = validate(username, password)
        if error is None:
            created = now()
            try:
                result = get_db().users.insert_one(
                    {
                        "username": username,
                        "password_hash": generate_password_hash(password),
                        "created_at": created,
                        "last_seen_at": created,
                    }
                )
            except DuplicateKeyError:
                error = "That username is taken."
            else:
                session.clear()
                session["user_id"] = str(result.inserted_id)
                request_world(result.inserted_id)
                return redirect(url_for("world.home"))
        flash(error)
    return render_template("signup.html")


@bp.route("/login", methods=("GET", "POST"))
def login():
    """Log in with a username and password."""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_db().users.find_one({"username": username})
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Wrong username or password.")
        else:
            session.clear()
            session["user_id"] = str(user["_id"])
            return redirect(url_for("world.home"))
    return render_template("login.html")


@bp.route("/logout", methods=("POST",))
def logout():
    """End the login session."""
    session.clear()
    return redirect(url_for("auth.login"))


@bp.route("/account/delete", methods=("POST",))
@login_required
def delete_account():
    """Delete the player's account for good (data contract, Deleting an account).

    The `users` document goes straight away, so the player is logged out and
    the username is free. The engine then deletes everything else of theirs.
    """
    user_id = g.user["_id"]
    request_action(user_id, None, "delete_account", {})
    get_db().users.delete_one({"_id": user_id})
    session.clear()
    return redirect(url_for("auth.login"))
