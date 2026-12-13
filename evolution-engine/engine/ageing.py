"""Ageing, life stages, death of old age, and a world ending (spec section 7).

On every step a living blob gets older by the game time the step covers,
at home or away. The one exception is a Beloved blob at home. Its stats
rise through childhood, stay level as an adult and fall as an elder, and at
the end of its life it dies of old age. When no blob of a world is alive,
the world ends.

The rule functions at the top are pure: a blob and the config in, values
out. Only the two tick steps at the bottom touch MongoDB.
"""

from engine.events import add_event
from engine.friends import add_friendships_ended, leave_friends
from engine.registry import tick_step

CHILD, ADULT, ELDER = "child", "adult", "elder"
OLD_AGE = "old_age"


def lifespan_seconds(_blob, config):
    """How long this blob lives, in game seconds.

    This is the one place that knows the length of a life. It takes the blob
    so that something about the blob, such as its love level (#44), can
    lengthen its life here later without changing any caller.
    """
    life = config["life"]
    return life["child_seconds"] + life["adult_seconds"] + life["elder_seconds"]


def life_stage(age, config):
    """The life stage of a blob of this age.

    A blob is an adult from the moment its age reaches the length of
    childhood, which is the age a founder starts at.
    """
    life = config["life"]
    if age < life["child_seconds"]:
        return CHILD
    if age < life["child_seconds"] + life["adult_seconds"]:
        return ADULT
    return ELDER


def age_factor(age, blob, config):
    """A blob's stats at this age, as a share of their full-grown values.

    The share rises in a straight line from `age_curve.at_birth` to 1 through
    childhood, is 1 for the whole of adulthood, and falls in a straight line
    to `age_curve.at_death` at the end of the blob's life.
    """
    curve = config["blobs"]["age_curve"]
    life = config["life"]
    child = life["child_seconds"]
    if age < child:
        return curve["at_birth"] + (1 - curve["at_birth"]) * max(0.0, age) / child
    elder_start = child + life["adult_seconds"]
    if age < elder_start:
        return 1.0
    elder = lifespan_seconds(blob, config) - elder_start
    passed = 1.0 if elder <= 0 else min(1.0, (age - elder_start) / elder)
    return 1 - (1 - curve["at_death"]) * passed


def stats_at(blob, factor):
    """`stats_now`: every base and evolved stat the blob has, at this share.

    A full-grown blob gets its full values unchanged. Otherwise a value is
    kept to two decimals, like a founder's stats.
    """
    full = {**blob["base"], **blob["evolved"]}
    if factor == 1:
        return full
    return {key: round(value * factor, 2) for key, value in full.items()}


def is_ageing(blob):
    """Whether time passes for this blob. It does not for a Beloved blob at home."""
    return not (blob["love_level"] == "beloved" and blob["location"] == "home")


def aged_health(value, old_limit, new_limit):
    """A blob's health after age moves its Health from one limit to another.

    A rise in the limit is added to the health, and a fall adds nothing. The
    result is then held at or under the new limit. Health at or above the old
    limit lands exactly on the new one, so that a blob at full health stays
    at full health with no rounding error from the sum.
    """
    if value >= old_limit:
        return new_limit
    return min(new_limit, value + max(0, new_limit - old_limit))


def grow_older(blob, game_seconds, config):
    """Age a blob by some game time.

    Returns the fields that change and whether the blob has reached the end
    of its life.

    Growing up never hurts or tires a blob, and growing old never heals one
    (spec section 7). When age raises Health, health rises by the same
    amount, so a hurt child stays hurt by the same number of points. When age
    lowers Health, health is only cut down to the new limit. Fatigue is how
    tired a blob is, so it never rises with Stamina, and is only cut down to
    the new limit when age lowers Stamina.

    What age adds is the blob's stats at its age after the step less its
    stats at its age before it, not the stored `stats_now`. So only age
    moves health: a stat gained since `stats_now` was last written does not
    also heal the blob.
    """
    end = lifespan_seconds(blob, config)
    age = min(end, blob["age"] + game_seconds)
    before = stats_at(blob, age_factor(blob["age"], blob, config))
    stats = stats_at(blob, age_factor(age, blob, config))
    changes = {
        "age": age,
        "life_stage": life_stage(age, config),
        "stats_now": stats,
        "health_now": aged_health(
            blob["health_now"], before["health"], stats["health"]
        ),
        "fatigue": min(blob["fatigue"], stats["stamina"]),
    }
    return changes, age >= end


def _die_of_old_age(ctx, blob, changes):
    """Record a blob's death of old age and end its friendships.

    The order of the writes is what makes a crash between them safe:

    1. The blob's id is pulled from its friends' lists (engine/friends.py).
    2. The blob is marked dead and its own list is cleared.
    3. The news is added: the ended friendships, then the death.

    A crash after 1 leaves the blob alive with its own list intact, so the
    next step does all of this again and repairs it: no dead blob is ever
    left in a friend's list. A crash after 2 can lose an event but never add
    one twice, because the next step finds the blob already dead and skips
    it. That is the crash-safety rule engine/clock.py states.
    """
    blob_id = blob["_id"]
    friends = leave_friends(ctx, blob_id)
    ctx.db.blobs.update_one(
        {"_id": blob_id},
        {
            "$set": {
                **changes,
                "alive": False,
                "died_at": ctx.now,
                "death_cause": OLD_AGE,
                "location": None,
                "expedition_id": None,
                "friends": [],
            }
        },
    )
    add_friendships_ended(ctx, blob_id, friends)
    add_event(ctx, "died", [blob_id], OLD_AGE)


@tick_step(order=10)
def age_blobs(ctx):
    """Age every living blob of the world by the step's game time.

    This runs first in a step, so a blob that dies does nothing else in it.
    """
    world_id = ctx.world["_id"]
    for blob in list(ctx.db.blobs.find({"world_id": world_id, "alive": True})):
        if not is_ageing(blob):
            continue
        changes, died = grow_older(blob, ctx.game_seconds, ctx.config)
        if died:
            _die_of_old_age(ctx, blob, changes)
            continue
        ctx.db.blobs.update_one({"_id": blob["_id"]}, {"$set": changes})
        if changes["life_stage"] != blob["life_stage"]:
            add_event(ctx, "grew_up", [blob["_id"]], changes["life_stage"])


@tick_step(order=90)
def end_empty_world(ctx):
    """End the world once none of its blobs is alive.

    This runs late in a step, so a death from any earlier tick step ends the
    world in the same step. A world with no blobs at all is left alone: its
    founders may still be on their way (see create_world).
    """
    world_id = ctx.world["_id"]
    if ctx.db.blobs.count_documents({"world_id": world_id, "alive": True}, limit=1):
        return
    if not ctx.db.blobs.count_documents({"world_id": world_id}, limit=1):
        return
    # The state first, then the news, as in _die_of_old_age.
    ctx.db.worlds.update_one(
        {"_id": world_id}, {"$set": {"status": "ended", "ended_at": ctx.now}}
    )
    add_event(ctx, "world_ended")
