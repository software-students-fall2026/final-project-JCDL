"""Ageing, life stages, death of old age, and a world ending (spec section 7).

Each blob has its own life: the three stage lengths it drew when it joined
the world (`blobs.life`, `draw_life`). On every step a living blob gets older
by the game time the step covers, at home or away, at a pace set by its love
(`ageing_speed`): a child at the usual pace, an adult or an elder more slowly
the more love it has, and a Beloved blob not at all. Its stats rise through
childhood, stay level as an adult and fall as an elder, and at the end of its
life it dies of old age. When no blob of a world is alive, the world ends.

The first death of old age in a world earns the `first_old_age_death`
achievement (spec section 11).

The rule functions at the top are pure: a blob and the config in, values
out. Only `die` and the tick steps at the bottom touch MongoDB.
"""

import math

from engine.achievements import award
from engine.events import add_event
from engine.friends import add_friendships_ended, leave_friends
from engine.registry import tick_step

CHILD, ADULT, ELDER = "child", "adult", "elder"
STAGES = (CHILD, ADULT, ELDER)
OLD_AGE = "old_age"
BELOVED = "beloved"
FIRST_OLD_AGE_DEATH = "first_old_age_death"


def stage_lengths(blob, config):
    """A blob's own stage lengths, in game seconds, keyed `child_seconds` and so on.

    They are `blobs.life`. A blob stored before that field existed, or no
    blob at all, gets the usual lengths in `config.life`.
    """
    life = (blob or {}).get("life") or config["life"]
    return {f"{stage}_seconds": life[f"{stage}_seconds"] for stage in STAGES}


def draw_life(config, rng):
    """The stage lengths of a blob that joins the world now, for `blobs.life`.

    One normal roll, held inside `config.life.z_range`, stretches each usual
    length by `exp(spread * z)` with that stage's spread. So most lives are
    close to the usual length, a longer life is rarer the longer it is, and a
    lucky blob is lucky in every stage. Lengths are whole game seconds.
    """
    settings = config["life"]
    low, high = settings["z_range"]
    z = min(high, max(low, rng.normalvariate(0, 1)))
    return {
        f"{stage}_seconds": round(
            settings[f"{stage}_seconds"] * math.exp(settings["spread"][stage] * z)
        )
        for stage in STAGES
    }


def lifespan_seconds(blob, config):
    """How much age this blob lives to, in game seconds: its three stages.

    This is the one place that knows the length of a life. Love does not
    change it: love changes how fast the blob's age moves (`ageing_speed`).
    """
    return sum(stage_lengths(blob, config).values())


def life_stage(age, config, blob=None):
    """The life stage at this age, for this blob's own stage lengths.

    A blob is an adult from the moment its age reaches the length of its
    childhood. Without a blob the usual lengths in `config.life` are used.
    """
    lengths = stage_lengths(blob, config)
    if age < lengths["child_seconds"]:
        return CHILD
    if age < lengths["child_seconds"] + lengths["adult_seconds"]:
        return ADULT
    return ELDER


def age_factor(age, blob, config):
    """A blob's stats at this age, as a share of their full-grown values.

    The share rises in a straight line from `age_curve.at_birth` to 1 through
    childhood, is 1 for the whole of adulthood, and falls in a straight line
    to `age_curve.at_death` at the end of the blob's life.
    """
    curve = config["blobs"]["age_curve"]
    lengths = stage_lengths(blob, config)
    child = lengths["child_seconds"]
    if age < child:
        return curve["at_birth"] + (1 - curve["at_birth"]) * max(0.0, age) / child
    elder_start = child + lengths["adult_seconds"]
    if age < elder_start:
        return 1.0
    elder = lifespan_seconds(blob, config) - elder_start
    passed = 1.0 if elder <= 0 else min(1.0, (age - elder_start) / elder)
    return 1 - (1 - curve["at_death"]) * passed


def love_shield(love, config):
    """How much a blob's love protects it, from 0 (none) to 1 (fully).

    `min(1, love / stop_at) ** power`, from `config.love.ageing`. It slows
    the ageing of an adult or an elder, and lowers its chance of a mishap
    (engine/mishaps.py).
    """
    settings = config["love"]["ageing"]
    share = min(1.0, max(0.0, love or 0) / settings["stop_at"])
    return share ** settings["power"]


def ageing_speed(blob, config):
    """How fast this blob ages, as a share of game time, from 0 to 1.

    A Beloved blob does not age. A child ages at the usual pace. An adult or
    an elder ages at `1 - love_shield`, so a blob kept at high love stops
    ageing and one whose love fades starts again.
    """
    if blob["love_level"] == BELOVED:
        return 0.0
    if life_stage(blob["age"], config, blob) == CHILD:
        return 1.0
    return 1.0 - love_shield(blob.get("love", 0), config)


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
    """Whether time passes for this blob at all. It never does for a Beloved blob."""
    return blob["love_level"] != BELOVED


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
    """Age a blob by some game time, at its own `ageing_speed`.

    Returns the fields that change and whether the blob has reached the end
    of its life. Age never goes down.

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
    older = blob["age"] + game_seconds * ageing_speed(blob, config)
    age = max(blob["age"], min(end, older))
    before = stats_at(blob, age_factor(blob["age"], blob, config))
    stats = stats_at(blob, age_factor(age, blob, config))
    changes = {
        "age": age,
        "life_stage": life_stage(age, config, blob),
        "stats_now": stats,
        "health_now": aged_health(
            blob["health_now"], before["health"], stats["health"]
        ),
        "fatigue": min(blob["fatigue"], stats["stamina"]),
    }
    return changes, age >= end


def die(ctx, blob, changes, cause):
    """Record a blob's death, with `changes` to its other fields, and end its friendships.

    The order of the writes is what makes a crash between them safe:

    1. The blob's id is pulled from its friends' lists (engine/friends.py).
    2. The blob is marked dead and its own list is cleared.
    3. The news is added: the ended friendships, then the death.

    A crash after 1 leaves the blob alive with its own list intact, so the
    next step does all of this again and repairs it: no dead blob is ever
    left in a friend's list. A crash after 2 can lose an event but never add
    one twice, because the next step finds the blob already dead and skips
    it. That is the crash-safety rule engine/clock.py states.

    A blob that was away is no longer on its trip. engine/trips.py finds it
    dead and closes the trip.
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
                "death_cause": cause,
                "location": None,
                "expedition_id": None,
                "friends": [],
            }
        },
    )
    add_friendships_ended(ctx, blob_id, friends)
    add_event(ctx, "died", [blob_id], cause)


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
            die(ctx, blob, changes, OLD_AGE)
            continue
        ctx.db.blobs.update_one({"_id": blob["_id"]}, {"$set": changes})
        if changes["life_stage"] != blob["life_stage"]:
            add_event(ctx, "grew_up", [blob["_id"]], changes["life_stage"])


@tick_step(order=85)
def award_first_old_age_death(ctx):
    """Earn `first_old_age_death` once a blob of the world has died of old age.

    It looks for the death instead of being told of it, so an engine that
    stops between a death and the award earns it on the next step. Only
    `old_age` counts, never a mishap or a death on an expedition.
    """
    earned = ctx.world.get("achievements", [])
    if any(entry["key"] == FIRST_OLD_AGE_DEATH for entry in earned):
        return
    query = {"world_id": ctx.world["_id"], "death_cause": OLD_AGE}
    if ctx.db.blobs.find_one(query, {"_id": 1}) is None:
        return
    award(ctx, FIRST_OLD_AGE_DEATH)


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
    # The state first, then the news, as in die.
    ctx.db.worlds.update_one(
        {"_id": world_id}, {"$set": {"status": "ended", "ended_at": ctx.now}}
    )
    add_event(ctx, "world_ended")
