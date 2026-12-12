"""Connecting to MongoDB, with the settings from the environment."""

import os

import pymongo
from dotenv import load_dotenv


def connect(client_class=pymongo.MongoClient):
    """Return the game database named by MONGO_URI and MONGO_DBNAME."""
    load_dotenv()
    client = client_class(os.environ["MONGO_URI"])
    return client[os.environ["MONGO_DBNAME"]]
