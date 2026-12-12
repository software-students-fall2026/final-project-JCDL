"""Friends: blobs at home make friends, and a death ends them (spec section 6).

On every step each pair of living blobs at home that are not friends yet has
a chance to become friends, set by `config.friends.befriend_chance_per_hour`.
A friendship goes both ways, so each blob lists the other in `friends`.
Nothing but a death ends one: what else could, and how many friends a blob
can have, are not settled (spec section 13).

The rule functions at the top are pure. Only the tick step and the two
functions for a death touch MongoDB.

Crash safety, the rule engine/clock.py states: the state is written first and
the news last, so a crash can lose a `befriended` event but never add one
twice.
"""

import itertools

from engine.events import add_event
from engine.registry import tick_step

HOUR = 60 * 60
HOME = "home"


def befriend_chance(game_seconds, config):
    """The chance that one pair of blobs befriends in a step of this length.

    The config gives the chance for one game hour. A step can be shorter or
    longer, so the chance is compounded: missing in two half-hour steps is as
    likely as missing in one whole hour.
    """
    per_hour = config["friends"]["befriend_chance_per_hour"]
    per_hour = min(1.0, max(0.0, per_hour))
    return 1 - (1 - per_hour) ** (max(0.0, game_seconds) / HOUR)


def new_friendships(blobs, chance, rng):
    """The pairs of these blobs that become friends, as (id, id).

    Every pair that is not friends yet gets one roll. The blobs are taken in
    the order given, so the same blobs and the same seed give the same pairs.
    """
    pairs = []
    for first, second in itertools.combinations(blobs, 2):
        if second["_id"] in first["friends"] or first["_id"] in second["friends"]:
            continue
        if rng.random() < chance:
            pairs.append((first["_id"], second["_id"]))
    return pairs


def _complete_one_sided(db, blobs):
    """Give a friendship that only one blob lists its missing side.

    A crash between the two writes of a new friendship leaves it on one blob
    only. A death that failed after its first write leaves the same picture:
    the blob still lives and lists friends that no longer list it. The two
    cannot be told apart, so the missing side is added without any news. For
    a new friendship the `befriended` event is lost. For a failed death the
    friendship is back as it was, and the next step's death ends it.

    The blobs passed in are not changed. new_friendships skips a pair that
    either blob lists, so a completed pair is not rolled for again.
    """
    by_id = {blob["_id"]: blob for blob in blobs}
    for blob in blobs:
        for friend_id in blob["friends"]:
            friend = by_id.get(friend_id)
            if friend is None or blob["_id"] in friend["friends"]:
                continue
            db.blobs.update_one(
                {"_id": friend_id}, {"$addToSet": {"friends": blob["_id"]}}
            )


@tick_step(order=30)
def make_friends(ctx):
    """Let the living blobs at home of a world make friends.

    This runs after ageing, so a blob that died in this step makes no
    friends, and before pairing, so pairing sees this step's friendships.
    """
    found = ctx.db.blobs.find(
        {"world_id": ctx.world["_id"], "alive": True}, {"friends": 1, "location": 1}
    )
    living = list(found.sort("_id", 1))
    _complete_one_sided(ctx.db, living)
    at_home = [blob for blob in living if blob["location"] == HOME]
    chance = befriend_chance(ctx.game_seconds, ctx.config)
    for first, second in new_friendships(at_home, chance, ctx.rng):
        ctx.db.blobs.update_one({"_id": first}, {"$addToSet": {"friends": second}})
        ctx.db.blobs.update_one({"_id": second}, {"$addToSet": {"friends": first}})
        add_event(ctx, "befriended", [first, second])


def leave_friends(ctx, blob_id):
    """Take a dying blob out of its friends' lists. Returns who its friends were.

    This is the first write of a death. The caller then marks the blob dead
    and clears its own list, and only after that calls add_friendships_ended.
    The blob's own list is left alone here: if the engine stops before the
    blob is marked dead, the next step finds it alive with its list intact
    and does the death again, so no dead blob is ever left in a list.
    """
    # Read again: a friend that died earlier in this step is already gone.
    friends = ctx.db.blobs.find_one({"_id": blob_id}, {"friends": 1})["friends"]
    ctx.db.blobs.update_many(
        {"world_id": ctx.world["_id"], "friends": blob_id},
        {"$pull": {"friends": blob_id}},
    )
    return friends


def add_friendships_ended(ctx, blob_id, friend_ids):
    """Add the news that each of a dead blob's friendships has ended."""
    for friend_id in friend_ids:
        add_event(ctx, "friendship_ended", [blob_id, friend_id])
