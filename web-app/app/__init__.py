"""The Blob god web app: accounts, and a player's view of their own world."""

import os

from dotenv import load_dotenv
from flask import Flask
from pymongo import ASCENDING, MongoClient

from app import auth, deity, expedition, family, news, speed, world


def create_app(test_config=None):
    """Build the Flask app. Tests pass their own config, including a mongomock db."""
    load_dotenv()
    flask_app = Flask(__name__, static_folder="../static")
    flask_app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY"),
        MONGO_URI=os.environ.get("MONGO_URI", "mongodb://localhost:27017"),
        MONGO_DBNAME=os.environ.get("MONGO_DBNAME", "blob_god"),
        # Lax keeps the login cookie off posts that start on another site.
        SESSION_COOKIE_SAMESITE="Lax",
        # Only turn this on once the site is served over HTTPS.
        SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE") == "true",
    )
    if test_config:
        flask_app.config.update(test_config)
    if not flask_app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY must be set to sign login sessions")

    db = flask_app.config.get("DB")
    if db is None:
        client = MongoClient(flask_app.config["MONGO_URI"])
        db = client[flask_app.config["MONGO_DBNAME"]]
    flask_app.extensions["db"] = db
    db.users.create_index([("username", ASCENDING)], unique=True)

    flask_app.register_blueprint(auth.bp)
    flask_app.register_blueprint(world.bp)
    flask_app.register_blueprint(family.bp)
    flask_app.register_blueprint(news.bp)
    flask_app.register_blueprint(deity.bp)
    flask_app.register_blueprint(expedition.bp)
    flask_app.register_blueprint(speed.bp)
    return flask_app
