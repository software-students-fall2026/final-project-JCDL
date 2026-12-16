"""Friends: friendships grow through five tiers at home (spec section 6).

Every pair of living blobs has a friendship. Its `strength` grows each time
the two spend time together at home, and its `tier` is the highest of the
five tiers that strength has reached. On every step each pair at home gets
one roll to meet, set by `config.friends.meet_chance_per_hour`. A pair that
is apart, because one or both are away, fades by `fade_per_hour` instead, but
never below the start of its tier, so a tier is never lost. Nothing but a
death ends a friendship.

Each blob stores an entry for the other with the same `strength` and `tier`
(data contract, `blobs.friends`). A pair has an entry from its first meeting,
while it is still Strangers. Reaching Acquaintances is the `befriended`
event, and each tier above it a `friendship_grew` event.

The rule functions at the top are pure. Only the tick step and the two
functions for a death touch MongoDB.

Crash safety, the rule engine/clock.py states: the state is written first and
the news last, so a crash can lose an event but never add one twice.
"""

import itertools

from engine.events import add_event
from engine.registry import tick_step

HOUR = 60 * 60
HOME = "home"
TIERS = ("strangers", "acquaintances", "friends", "close_friends", "best_friends")
STRANGERS, ACQUAINTANCES = TIERS[0], TIERS[1]


def meet_chance(game_seconds, config):
    """The chance that one pair at home spends time together in a step.

    The config gives the chance for one game hour. A step can be shorter or
    longer, so it gets that share of the rate: two half-hour steps bring as
    many meetings, on average, as one whole hour.
    """
    per_hour = min(1.0, max(0.0, config["friends"]["meet_chance_per_hour"]))
    return min(1.0, per_hour * max(0.0, game_seconds) / HOUR)


def tier_start(tier, config):
    """The strength at which a tier starts. Strangers starts at nothing."""
    if tier == STRANGERS:
        return 0.0
    return float(config["friends"]["tier_starts"][tier])


def tier_for(strength, config):
    """The highest tier whose start this strength has reached."""
    reached = STRANGERS
    for tier in TIERS[1:]:
        if strength >= tier_start(tier, config):
            reached = tier
    return reached


def _higher(first, second):
    """The higher of two tiers."""
    return max(first, second, key=TIERS.index)


def grown(strength, tier, config):
    """A pair's strength and tier after spending time together once.

    The tier follows the strength up and never drops, so a pair held at a
    tier above its strength stays there.
    """
    strength = float(strength + max(0.0, config["friends"]["strength_per_meeting"]))
    return strength, _higher(tier, tier_for(strength, config))


def faded(strength, tier, game_seconds, config):
    """A pair's strength and tier after this much game time apart.

    Fading undoes progress towards the next tier, but stops at the start of
    the tier the pair has reached. The tier itself never changes. Time apart
    never adds strength: a pair already below the start of its tier, after
    the tier starts were raised in the config, stays where it is.
    """
    lost = max(0.0, config["friends"]["fade_per_hour"]) * max(0.0, game_seconds) / HOUR
    strength = float(strength)
    return min(strength, max(tier_start(tier, config), strength - lost)), tier


def meetings(blob_ids, chance, rng):
    """The pairs of these blobs that spend time together, as (id, id).

    Every pair gets one roll. The ids are taken in the order given, so the
    same blobs and the same seed give the same pairs.
    """
    return [
        pair for pair in itertools.combinations(blob_ids, 2) if rng.random() < chance
    ]


def tiers_reached(before, after):
    """The tiers a pair passed going from one tier to a higher one, in order."""
    return TIERS[TIERS.index(before) + 1 : TIERS.index(after) + 1]


def _links(entries, config):
    """A blob's stored `friends` as {friend id: (strength, tier)}.

    Before tiers an entry was a bare id, which meant the two had befriended.
    Such an entry counts as Acquaintances at the strength that tier starts.
    """
    links = {}
    for entry in entries:
        if isinstance(entry, dict):
            links[entry["blob_id"]] = (entry["strength"], entry["tier"])
        else:
            links[entry] = (tier_start(ACQUAINTANCES, config), ACQUAINTANCES)
    return links


def _entries(links):
    """What `_links` read, back in the shape `blobs.friends` stores."""
    return [
        {"blob_id": friend_id, "strength": strength, "tier": tier}
        for friend_id, (strength, tier) in links.items()
    ]


def _level(books):
    """Make the two sides of every pair of living blobs agree.

    A crash between the two writes of a step leaves a pair with an entry on
    one blob only, or with a newer entry on one than on the other. A death
    that failed after its first write leaves the same picture: the blob
    still lives and holds entries for friends that no longer hold one for
    it. The cases cannot be told apart, so both sides get the higher
    strength and the higher tier, and no news is added. For a meeting the
    event of a new tier can be lost. For a fade the side that was not
    written wins, so that step's fade is undone. For a failed death the
    friendship is back as it was, and the next step's death ends it.

    `friends` holds only living blobs of the same world (data contract). So
    an entry for any other blob, one that is dead or in another world, is
    dropped first, also without news.

    `books` is each living blob's `_links`, by blob id, and is changed in
    place.
    """
    for links in books.values():
        for friend_id in [other for other in links if other not in books]:
            del links[friend_id]
    for first, second in itertools.combinations(books, 2):
        mine, theirs = books[first].get(second), books[second].get(first)
        if mine == theirs:
            continue
        mine, theirs = mine or theirs, theirs or mine
        link = (max(mine[0], theirs[0]), _higher(mine[1], theirs[1]))
        books[first][second] = books[second][first] = link


def _pass_time(books, at_home, met, ctx):
    """Grow each pair that met and fade each pair that is apart.

    Returns the news as (tier reached, first id, second id), in pair order.
    """
    news = []
    for first, second in itertools.combinations(books, 2):
        link = books[first].get(second)
        if first in at_home and second in at_home:
            if (first, second) not in met:
                continue
            before = link or (0.0, STRANGERS)
            link = grown(*before, ctx.config)
            news += [
                (tier, first, second) for tier in tiers_reached(before[1], link[1])
            ]
        elif link is None:
            continue
        else:
            link = faded(*link, ctx.game_seconds, ctx.config)
        books[first][second] = books[second][first] = link
    return news


@tick_step(order=30)
def make_friends(ctx):
    """Grow and fade the friendships of a world's living blobs.

    This runs after ageing, so a blob that died in this step meets nobody,
    and before pairing, so pairing sees this step's tiers. Each blob whose
    list changed is written once, and the news comes after every write.
    """
    found = ctx.db.blobs.find(
        {"world_id": ctx.world["_id"], "alive": True}, {"friends": 1, "location": 1}
    )
    living = list(found.sort("_id", 1))
    books = {blob["_id"]: _links(blob["friends"], ctx.config) for blob in living}
    _level(books)
    at_home = [blob["_id"] for blob in living if blob["location"] == HOME]
    chance = meet_chance(ctx.game_seconds, ctx.config)
    met = set(meetings(at_home, chance, ctx.rng))
    news = _pass_time(books, set(at_home), met, ctx)
    for blob in living:
        entries = _entries(books[blob["_id"]])
        if entries != blob["friends"]:
            ctx.db.blobs.update_one(
                {"_id": blob["_id"]}, {"$set": {"friends": entries}}
            )
    for tier, first, second in news:
        if tier == ACQUAINTANCES:
            add_event(ctx, "befriended", [first, second])
        else:
            add_event(ctx, "friendship_grew", [first, second], tier)


def leave_friends(ctx, blob_id):
    """Take a dying blob out of its friends' lists. Returns who its friends were.

    This is the first write of a death. The caller then marks the blob dead
    and clears its own list, and only after that calls add_friendships_ended.
    The blob's own list is left alone here: if the engine stops before the
    blob is marked dead, the next step finds it alive with its list intact
    and does the death again, so no dead blob is ever left in a list.

    Only friends at Acquaintances or above are returned. A pair still at
    Strangers loses its entry too, but never had a `befriended` event, so
    it gets no `friendship_ended` either. Nor does a stale entry for a blob
    that is dead or in another world: only living blobs of this world are
    returned.
    """
    # Read again: a friend that died earlier in this step is already gone.
    own = ctx.db.blobs.find_one({"_id": blob_id}, {"friends": 1})["friends"]
    ctx.db.blobs.update_many(
        {"world_id": ctx.world["_id"], "friends.blob_id": blob_id},
        {"$pull": {"friends": {"blob_id": blob_id}}},
    )
    # A list from before tiers that no step has converted yet holds bare ids.
    ctx.db.blobs.update_many(
        {"world_id": ctx.world["_id"], "friends": blob_id},
        {"$pull": {"friends": blob_id}},
    )
    links = _links(own, ctx.config)
    found = ctx.db.blobs.find(
        {"_id": {"$in": list(links)}, "world_id": ctx.world["_id"], "alive": True},
        {"_id": 1},
    )
    living = {blob["_id"] for blob in found}
    return [
        friend_id
        for friend_id, (_, tier) in links.items()
        if tier != STRANGERS and friend_id in living
    ]


def add_friendships_ended(ctx, blob_id, friend_ids):
    """Add the news that each of a dead blob's friendships has ended."""
    for friend_id in friend_ids:
        add_event(ctx, "friendship_ended", [blob_id, friend_id])
