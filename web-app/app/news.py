"""The news: what happened in the player's world since they last opened News.

The engine stores each event as a type, the blobs it is about and a detail (data
contract, `events`). The web app writes the sentence the player reads. Events after
`users.news_seen_at` are new, and every event is new while that is null.
"""

from datetime import datetime, timezone

from flask import Blueprint, abort, g, jsonify, request

from app.auth import login_required
from app.db import active_world, get_db, now

bp = Blueprint("news", __name__)

# The types the game spec (section 2) calls news, plus the end of a world. Growing
# up and love levels have sentences too, but the player sees those on the blob.
SHOWN_TYPES = (
    "born",
    "died",
    "befriended",
    "friendship_grew",
    "friendship_ended",
    "expedition_left",
    "expedition_returned",
    "rank_up",
    "evolved_stat_gained",
    "achievement",
    "world_ended",
)
# Most new entries one opening shows, and how many older ones fill an empty pop-up.
MOST_NEW = 100
EARLIER = 10

BIOMES = {
    "whispering_woods": "the Whispering Woods",
    "sunscorch_desert": "the Sunscorch Desert",
}
ACHIEVEMENTS = {
    "new_generation": "A new generation",
    "checkpoint_cleared": "Checkpoint cleared",
    "biome_cleared": "Biome cleared",
    "evolved_stat": "An evolved stat",
    "rank_reached": "A new rank",
    "first_wild_mate": "The first wild mate",
    "first_beloved": "The first Beloved blob",
    "first_big_mutation": "The first big mutation",
    "first_old_age_death": "The first death of old age",
    "all_evolved_stats": "Every evolved stat",
    "meadow_full": "A full Meadow",
}
SOMEONE = "A blob"


def words(value):
    """An enum value as plain lower-case words: `close_friends` is "close friends"."""
    return str(value or "").replace("_", " ")


def title(value):
    """An enum value as a name: `cared_for` is "Cared for"."""
    text = words(value)
    return text[:1].upper() + text[1:]


def sentence(event, names):
    """The sentence the player reads for one event.

    `names` maps each blob id to its name. A blob with no name, or one the page
    could not find, is "A blob". A type the page does not know yet still gets a
    sentence, so a new engine event never breaks the news.
    """
    ids = event.get("blob_ids") or []
    who = [names.get(blob_id) or SOMEONE for blob_id in ids]
    first = who[0] if who else SOMEONE
    second = who[1] if len(who) > 1 else SOMEONE
    detail = event.get("detail")
    kind = event.get("type")
    if kind in TWO_BLOBS:
        return TWO_BLOBS[kind](first, second, detail)
    if kind in ONE_BLOB:
        return ONE_BLOB[kind](first, detail, who)
    if kind == "achievement":
        return f"You earned an achievement: {ACHIEVEMENTS.get(detail, title(detail))}."
    if kind == "world_ended":
        return "Every blob has died, so your world has ended."
    return "Something happened in your Meadow."


def born(child, _detail, who):
    """A child and, after it, its two parents."""
    if len(who) >= 3:
        return f"{child} was born to {who[1]} and {who[2]}."
    return f"{child} was born."


def grew_up(blob, stage, _who):
    """The blob's new life stage."""
    if stage == "adult":
        return f"{blob} grew up."
    if stage == "elder":
        return f"{blob} is getting old."
    return f"{blob} is now {words(stage) or 'older'}."


def died(blob, cause, _who):
    """The death cause."""
    if cause == "old_age":
        return f"{blob} died of old age."
    if cause == "expedition":
        return f"{blob} died on an expedition."
    return f"{blob} died."


def returned(blob, outcome, who):
    """The trip's outcome, and the wild blob when one came home too."""
    if outcome == "wild_mate":
        mate = who[1] if len(who) > 1 else "a wild blob"
        return f"{blob} came home from its expedition with {mate}, a wild mate."
    if outcome == "died":
        return f"{blob} did not come back from its expedition."
    return f"{blob} came home from its expedition."


ONE_BLOB = {
    "born": born,
    "grew_up": grew_up,
    "died": died,
    "love_level_changed": lambda blob, level, _who: (
        f"{blob}'s love level is now {title(level) or 'Stranger'}."
    ),
    "expedition_left": lambda blob, biome, _who: (
        f"{blob} set off for {BIOMES.get(biome, words(biome) or 'an expedition')}."
    ),
    "expedition_returned": returned,
    "rank_up": lambda blob, rank, _who: f"{blob} reached the rank of {title(rank)}.",
    "evolved_stat_gained": lambda blob, stat, _who: (
        f"{blob} gained a new stat: {words(stat)}."
    ),
}
TWO_BLOBS = {
    "befriended": lambda one, two, _detail: f"{one} and {two} became acquaintances.",
    "friendship_grew": lambda one, two, tier: (
        f"{one} and {two} became {words(tier) or 'friends'}."
    ),
    "friendship_ended": lambda one, two, _detail: (
        f"The friendship between {one} and {two} has ended."
    ),
}


def as_utc(moment):
    """A stored time as an aware UTC time. MongoDB hands times back without a zone."""
    if moment.tzinfo is None:
        return moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def new_filter(world_id, seen_at):
    """The query for this world's shown events the player has not seen yet."""
    query = {"world_id": world_id, "type": {"$in": list(SHOWN_TYPES)}}
    if seen_at is not None:
        query["at"] = {"$gt": seen_at}
    return query


def new_count(user, world):
    """How many shown events are new for this player, for the badge on News."""
    return get_db().events.count_documents(
        new_filter(world["_id"], user.get("news_seen_at"))
    )


def picture(blob):
    """What the pop-up needs to draw a blob: its look, and whether it has died."""
    return {"genes": blob.get("genes") or {}, "gone": blob.get("alive", True) is False}


def items(events, world_id):
    """Each event as the pop-up draws it: its sentence and the blobs it is about.

    A friendship draws both blobs. Every other event draws the first blob it names,
    such as the child of a birth, and an achievement draws none.

    Blobs are looked up only in this world, dead ones included, and only for their
    name and look. Nothing else about a blob reaches the browser.
    """
    ids = {blob_id for event in events for blob_id in event.get("blob_ids") or []}
    blobs = {
        blob["_id"]: blob
        for blob in get_db().blobs.find(
            {"_id": {"$in": list(ids)}, "world_id": world_id},
            {"name": 1, "genes": 1, "alive": 1},
        )
    }
    names = {blob_id: blob.get("name") for blob_id, blob in blobs.items()}
    answer = []
    for event in events:
        drawn = (event.get("blob_ids") or [])[
            : 2 if event.get("type") in TWO_BLOBS else 1
        ]
        answer.append(
            {
                "text": sentence(event, names),
                "at": as_utc(event["at"]).isoformat(),
                "blobs": [
                    picture(blobs[blob_id]) for blob_id in drawn if blob_id in blobs
                ],
            }
        )
    return answer


@bp.route("/news")
@login_required
def news():
    """The new events, newest first, and the time to mark as seen.

    When nothing is new the pop-up shows the last few older events, so it is never
    empty. `seen_until` is the newest new event's time, not the time now, so an
    event the engine adds while the pop-up opens is still new next time.
    """
    world = active_world(g.user["_id"])
    if world is None:
        abort(404)
    seen_at = g.user.get("news_seen_at")
    fresh = list(
        get_db()
        .events.find(new_filter(world["_id"], seen_at))
        .sort("at", -1)
        .limit(MOST_NEW)
    )
    earlier = []
    if not fresh:
        older = {"world_id": world["_id"], "type": {"$in": list(SHOWN_TYPES)}}
        earlier = list(get_db().events.find(older).sort("at", -1).limit(EARLIER))
    return jsonify(
        {
            "fresh": items(fresh, world["_id"]),
            "earlier": items(earlier, world["_id"]),
            "seen_until": as_utc(fresh[0]["at"]).isoformat() if fresh else None,
        }
    )


@bp.route("/news/seen", methods=("POST",))
@login_required
def mark_seen():
    """Set the player's `news_seen_at` to the time the pop-up was shown up to.

    The time comes from the page, so it is checked: it must be a time, it is never
    later than now, and `news_seen_at` never moves back.
    """
    body = request.get_json(silent=True) or {}
    try:
        until = as_utc(datetime.fromisoformat(str(body.get("until"))))
    except ValueError:
        abort(400)
    until = min(until, now())
    get_db().users.update_one(
        {
            "_id": g.user["_id"],
            "$or": [{"news_seen_at": None}, {"news_seen_at": {"$lt": until}}],
        },
        {"$set": {"news_seen_at": until}},
    )
    return "", 204
