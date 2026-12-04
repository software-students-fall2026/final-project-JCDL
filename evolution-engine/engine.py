"""Evolution engine: creates the first generation, then evolves the blobs on a timer."""

import os
import random
import time
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from pymongo import MongoClient

from genes import average_genes, breed, mutate, random_genes

load_dotenv()

SECONDS_BETWEEN_CHECKS = 5


def new_blob(generation, genes, parents, now):
    """Build a blob document that follows the data contract."""
    return {
        "generation": generation,
        "genes": genes,
        "parents": parents,
        "loves": 0,
        "alive": True,
        "born_at": now,
    }


def latest_generation(db):
    """Return the generations document with the highest number, or None."""
    return db.generations.find_one(sort=[("number", -1)])


def save_generation(db, number, now):
    """Save a generations document describing the blobs that are alive right now."""
    living = list(db.blobs.find({"alive": True}))
    db.generations.insert_one(
        {
            "number": number,
            "started_at": now,
            "blob_ids": [blob["_id"] for blob in living],
            "average_genes": average_genes([blob["genes"] for blob in living]),
        }
    )


def create_first_generation(db, population_size, now):
    """Fill an empty database with generation 1: random blobs with no parents."""
    blobs = []
    for _ in range(population_size):
        blobs.append(new_blob(1, random_genes(), [], now))
    db.blobs.insert_many(blobs)
    save_generation(db, 1, now)


def loves_of(blob):
    """Return a blob's number of loves. Used to sort blobs."""
    return blob["loves"]


def litter_size():
    """Return how many children one pairing produces.

    None 10% of the time, one 70% of the time, and more than one 20% of the time.
    Two is the most likely big litter, and each extra child is half as likely again.
    """
    roll = random.random()
    if roll < 0.1:
        return 0
    if roll < 0.8:
        return 1
    children = 2
    while random.random() < 0.5:
        children = children + 1
    return children


def death_chance(rank, count):
    """Return the chance of dying for the blob at a rank, where 0 is the most loved.

    The most loved blob has a 10% chance, the least loved 90%, and the blobs in
    between are spread evenly from one to the other.
    """
    if count < 2:
        return 0.5
    return 0.1 + 0.8 * rank / (count - 1)


def evolve_once(db, pairings, now):
    """Run one evolution step and return the number of the new generation."""
    number = latest_generation(db)["number"] + 1

    living = list(db.blobs.find({"alive": True}))
    random.shuffle(living)
    living.sort(key=loves_of, reverse=True)

    survivors = []
    losers = []
    for rank, blob in enumerate(living):
        if random.random() < death_chance(rank, len(living)):
            losers.append(blob)
        else:
            survivors.append(blob)
    # Two blobs are needed to breed, so the two most loved losers are spared if needed.
    while len(survivors) < 2 and losers:
        survivors.append(losers.pop(0))

    for blob in losers:
        db.blobs.update_one({"_id": blob["_id"]}, {"$set": {"alive": False}})
    for blob in survivors:
        db.blobs.update_one({"_id": blob["_id"]}, {"$set": {"loves": 0}})

    children = []
    for _ in range(pairings):
        parent_a, parent_b = random.sample(survivors, 2)
        parents = [parent_a["_id"], parent_b["_id"]]
        for _ in range(litter_size()):
            genes = mutate(breed(parent_a["genes"], parent_b["genes"]))
            children.append(new_blob(number, genes, parents, now))
    if children:
        db.blobs.insert_many(children)

    save_generation(db, number, now)
    return number


def tick(db, population_size, interval_seconds, now):
    """Do whatever is due at the time `now` and say what was done."""
    latest = latest_generation(db)
    if latest is None:
        create_first_generation(db, population_size, now)
        return "Created generation 1"

    # MongoDB gives the time back without a timezone. It is always UTC.
    started_at = latest["started_at"].replace(tzinfo=timezone.utc)
    if now >= started_at + timedelta(seconds=interval_seconds):
        number = evolve_once(db, population_size // 2, now)
        return f"Evolved to generation {number}"
    return "Waiting"


def main():
    """Connect to MongoDB and keep checking whether a new generation is due."""
    client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"))
    db = client[os.getenv("MONGO_DBNAME", "blob_evolution")]
    population_size = int(os.getenv("POPULATION_SIZE", "16"))
    interval_seconds = int(os.getenv("EVOLVE_EVERY_SECONDS", "3600"))

    print(f"Evolution engine started, one generation every {interval_seconds}s")
    while True:
        result = tick(db, population_size, interval_seconds, datetime.now(timezone.utc))
        if result != "Waiting":
            print(result, flush=True)
        time.sleep(SECONDS_BETWEEN_CHECKS)


if __name__ == "__main__":
    main()
