"""Web app for Blob Evolution."""

import os

from dotenv import load_dotenv
from flask import Flask, render_template
from pymongo import MongoClient

load_dotenv()


def create_app():
    """Create the Flask app and connect it to MongoDB."""
    app = Flask(__name__)
    app.secret_key = os.getenv("SECRET_KEY", "dev-secret-key")

    client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"))
    app.db = client[os.getenv("MONGO_DBNAME", "blob_evolution")]

    @app.route("/")
    def home():
        """Show the living blobs, most loved first."""
        blobs = list(app.db.blobs.find({"alive": True}).sort("loves", -1))
        return render_template("index.html", blobs=blobs)

    return app
