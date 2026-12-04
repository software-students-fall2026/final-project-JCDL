"""Web app for Blob Evolution."""

import os
from datetime import datetime, timedelta, timezone

from bson import ObjectId
from bson.errors import InvalidId
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, session
from pymongo import MongoClient

load_dotenv()


def create_app():
    """Create the Flask app and connect it to MongoDB."""
    app = Flask(__name__)
    app.secret_key = os.getenv("SECRET_KEY", "dev-secret-key")

    client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"))
    app.db = client[os.getenv("MONGO_DBNAME", "blob_evolution")]

    app.config["EVOLVE_EVERY_SECONDS"] = int(os.getenv("EVOLVE_EVERY_SECONDS", "3600"))

    def current_generation():
        """Return the generations document with the highest number, or None."""
        return app.db.generations.find_one(sort=[("number", -1)])

    @app.route("/")
    def home():
        """Show the living blobs, most loved first, and the current generation."""
        blobs = list(app.db.blobs.find({"alive": True}).sort("loves", -1))

        generation_number = 0
        seconds_left = 0
        generation = current_generation()
        if generation is not None:
            generation_number = generation["number"]
            # MongoDB gives the time back without a timezone. It is always UTC.
            started_at = generation["started_at"].replace(tzinfo=timezone.utc)
            interval = timedelta(seconds=app.config["EVOLVE_EVERY_SECONDS"])
            next_at = started_at + interval
            time_left = next_at - datetime.now(timezone.utc)
            seconds_left = max(0, int(time_left.total_seconds()))

        return render_template(
            "index.html",
            blobs=blobs,
            generation_number=generation_number,
            seconds_left=seconds_left,
        )

    @app.post("/api/love/<blob_id>")
    def love(blob_id):
        """Add one love to a living blob and return its new number of loves."""
        try:
            object_id = ObjectId(blob_id)
        except InvalidId:
            return jsonify(error="Unknown blob."), 404

        blob = app.db.blobs.find_one({"_id": object_id, "alive": True})
        generation = current_generation()
        if blob is None or generation is None:
            return jsonify(error="Unknown blob."), 404

        # A visitor may love each blob once per generation.
        if session.get("generation") != generation["number"]:
            session["generation"] = generation["number"]
            session["loved"] = []
        if blob_id in session["loved"]:
            return jsonify(error="You already loved this blob."), 409

        app.db.blobs.update_one({"_id": object_id}, {"$inc": {"loves": 1}})
        session["loved"] = session["loved"] + [blob_id]
        return jsonify(loves=blob["loves"] + 1), 200

    return app
