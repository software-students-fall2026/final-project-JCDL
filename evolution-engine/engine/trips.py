"""Expeditions in the running game (spec section 12, data contract `expeditions`).

Two action handlers and one tick step:

- `send_expedition` sends a blob from home to a checkpoint the player picks.
- `expedition_choice` answers for a blob waiting at a checkpoint: keep going
  or come home.
- `move_trips` moves every running trip of a world forward on each step.

The roll for a checkpoint is made in secret when the blob sets off towards
it, and stored in `rolled`. A blob the roll dooms dies at `doomed_at`, a
random moment of the stretch, never at the checkpoint itself. The rules are
the pure functions in expeditions/rules.py and expeditions/rewards.py. This
module only reads and writes MongoDB.

Every stored time is real time, so game seconds from the config are turned
into real time with `time.speed` before they are stored.
"""

from datetime import timedelta

from engine.achievements import award, holds_every_evolved_stat
from engine.actions import NOT_UNDERSTOOD, Rejected
from engine.ageing import age_factor, stats_at
from engine.events import add_event
from engine.friends import add_friendships_ended, leave_friends
from engine.registry import action_handler, tick_step
from engine.rng import rng_for
from expeditions import rewards, rules

HOME, TRAVELLING, RESTING = "home", "travelling", "resting"
ONWARD, HEADING_HOME = "onward", "home"
KEEP_GOING, COME_HOME = "keep_going", "come_home"
RUNNING, FINISHED = "running", "finished"
CAME_HOME = "came_home"
# The death cause of a blob that dies on a trip.
EXPEDITION = "expedition"
# Stats are kept to two decimals, like a founder's.
DECIMALS = 2

NOT_AT_HOME = "That blob is not at home."
BIOME_CLOSED = "That biome is not open yet."
NOT_KNOWN = "That blob has not reached the checkpoint before that one yet."
NOT_WAITING = "That blob is not waiting at a checkpoint."
NOTHING_FURTHER = "There is no checkpoint beyond this one. It can only come home."
ALREADY_LEFT = "That blob has already set off."


def _speed(config):
    """Game seconds per real second. A paused clock counts as real time."""
    speed = config["time"]["speed"]
    return speed if speed > 0 else 1


def _real(game_seconds, config):
    """Game seconds as a stretch of real time."""
    return timedelta(seconds=game_seconds / _speed(config))


def _game(delta, config):
    """A stretch of real time as game seconds. Never negative."""
    return max(0.0, delta.total_seconds() * _speed(config))


def visits(blob, biome, config):
    """How many times a blob has reached each checkpoint of a biome."""
    count = len(rewards.settings(config)["biomes"][biome]["checkpoints"])
    stored = list((blob.get("checkpoint_visits") or {}).get(biome, []))
    return (stored + [0] * count)[:count]


def set_off(blob, where, start, config, rng):
    """The trip fields for setting off at `start`. `where` is (biome, checkpoint).

    Three draws: the travel time, then the roll and where on the stretch a
    doomed blob dies.
    """
    biome, number = where
    checkpoint = rules.checkpoint_at(biome, number, config)
    known = visits(blob, biome, config)[number - 1] > 0
    seconds = rules.travel_seconds(blob, checkpoint, config, rng, known)
    roll = rules.roll_on_departure(blob, biome, number, config, rng)
    end = start + _real(seconds, config)
    doomed = None
    if roll["doom_share"] is not None:
        doomed = start + (end - start) * roll["doom_share"]
    return {
        "heading": ONWARD,
        "stretch_started_at": start,
        "next_change_at": end,
        "rolled": roll["result"],
        "doomed_at": doomed,
    }


def action_rng(ctx):
    """The seeded random numbers for one action."""
    return rng_for(ctx.world["seed"], ctx.world["step"], f"action:{ctx.action['_id']}")


def _checkpoint_number(value, count):
    """The checkpoint a payload asks for, or None when it is not one."""
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if 1 <= value <= count else None


@action_handler("send_expedition")
def send_expedition(ctx):
    """Send a blob from home to the checkpoint the player picked.

    The trip takes the action's `_id`, so a retry after a crash finds the
    trip it already made and only finishes the blob's side.
    """
    payload = ctx.payload
    blob = ctx.db.blobs.find_one({"_id": payload.get("blob_id")})
    if blob is None or not blob.get("alive"):
        raise Rejected(NOT_AT_HOME)
    trip_id = ctx.action["_id"]
    if ctx.db.expeditions.find_one({"_id": trip_id}, {"_id": 1}) is None:
        if blob["location"] != HOME or blob.get("expedition_id") is not None:
            raise Rejected(NOT_AT_HOME)
        biome = payload.get("biome")
        biomes = rewards.settings(ctx.config)["biomes"]
        if biome not in biomes or biome not in ctx.world.get("open_biomes", []):
            raise Rejected(BIOME_CLOSED)
        target = _checkpoint_number(
            payload.get("checkpoint"), len(biomes[biome]["checkpoints"])
        )
        if target is None:
            raise Rejected(NOT_UNDERSTOOD)
        if target > 1 and visits(blob, biome, ctx.config)[target - 2] == 0:
            raise Rejected(NOT_KNOWN)
        trip = {
            "_id": trip_id,
            "world_id": ctx.world["_id"],
            "blob_id": blob["_id"],
            "biome": biome,
            "status": RUNNING,
            "started_at": ctx.now,
            "ended_at": None,
            "checkpoint": 0,
            "target": target,
            "outcome": None,
            "wild_blob_id": None,
            "stamina_gain": None,
            "log": [],
            **set_off(blob, (biome, 1), ctx.now, ctx.config, action_rng(ctx)),
        }
        ctx.db.expeditions.insert_one(trip)
        add_event(ctx, "expedition_left", [blob["_id"]], biome)
    ctx.db.blobs.update_one(
        {"_id": blob["_id"]},
        {"$set": {"location": TRAVELLING, "expedition_id": trip_id}},
    )


@action_handler("expedition_choice")
def expedition_choice(ctx):
    """Keep going to the next checkpoint, or come home, for a waiting blob."""
    payload = ctx.payload
    blob = ctx.db.blobs.find_one({"_id": payload.get("blob_id")})
    trip = None
    if blob is not None and blob.get("expedition_id") is not None:
        trip = ctx.db.expeditions.find_one(
            {"_id": blob["expedition_id"], "status": RUNNING}
        )
    if trip is None or not blob.get("alive") or blob["location"] != RESTING:
        raise Rejected(NOT_WAITING)
    choice = payload.get("choice")
    if trip["heading"] is not None:
        # The trip was written but the engine stopped before the blob was.
        # Finish the blob. If this is the same choice tried again, it is done;
        # a different choice is too late, because the blob has already left.
        _set_location(ctx, blob, TRAVELLING)
        if choice != _choice_made(trip):
            raise Rejected(ALREADY_LEFT)
        return
    rng = action_rng(ctx)
    if choice == KEEP_GOING:
        if not rules.can_keep_going(trip, ctx.config):
            raise Rejected(NOTHING_FURTHER)
        number = trip["checkpoint"] + 1
        changes = set_off(blob, (trip["biome"], number), ctx.now, ctx.config, rng)
        changes["target"] = number
    elif choice == COME_HOME:
        seconds = rules.home_seconds(
            blob, trip["biome"], trip["checkpoint"], ctx.config, rng
        )
        changes = {
            "heading": HEADING_HOME,
            "stretch_started_at": ctx.now,
            "next_change_at": ctx.now + _real(seconds, ctx.config),
        }
    else:
        raise Rejected(NOT_UNDERSTOOD)
    # The trip first: if the engine stops before the blob is written, the
    # retry and the next step both finish it from the trip.
    ctx.db.expeditions.update_one({"_id": trip["_id"]}, {"$set": changes})
    _set_location(ctx, blob, TRAVELLING)


def _choice_made(trip):
    """The choice a waiting trip's written heading shows was made."""
    return COME_HOME if trip["heading"] == HEADING_HOME else KEEP_GOING


def _set_location(ctx, blob, location):
    """Write a blob's location."""
    blob["location"] = location
    ctx.db.blobs.update_one({"_id": blob["_id"]}, {"$set": {"location": location}})


def apply_gains(blob, gains, rank, config):
    """The blob fields that change when it gains stats and perhaps a rank.

    A gain is added to the full-grown value, in `base` or `evolved`. A key
    the blob has no evolved value for is a new evolved stat. `stats_now` is
    then worked out again with the blob's age counted in.
    """
    base, evolved = dict(blob["base"]), dict(blob["evolved"])
    for key, amount in gains.items():
        if key in base:
            base[key] = round(base[key] + amount, DECIMALS)
        else:
            evolved[key] = round(evolved.get(key, 0) + amount, DECIMALS)
    grown = {**blob, "base": base, "evolved": evolved}
    stats = stats_at(grown, age_factor(blob["age"], blob, config))
    return {"base": base, "evolved": evolved, "stats_now": stats, "rank": rank}


def _save(ctx, blob, fields):
    """Write some of a blob's fields."""
    ctx.db.blobs.update_one(
        {"_id": blob["_id"]}, {"$set": {key: blob[key] for key in fields}}
    )


def _close(ctx, trip, outcome, at, stamina_gain=None):
    """End a trip."""
    ctx.db.expeditions.update_one(
        {"_id": trip["_id"]},
        {
            "$set": {
                "status": FINISHED,
                "ended_at": at,
                "outcome": outcome,
                "stamina_gain": stamina_gain,
                "heading": None,
                "stretch_started_at": None,
                "next_change_at": None,
                "doomed_at": None,
                "rolled": None,
            }
        },
    )
    add_event(ctx._replace(now=at), "expedition_returned", [trip["blob_id"]], outcome)


def _die(ctx, blob, trip, at, reached=None):
    """A blob dies on its trip, and the trip ends.

    The writes come in the order engine/ageing.py gives for a death, so a
    crash part-way is repaired on the next step: friends first, then the
    blob, then the news, then the trip. A trip whose blob is already dead is
    closed by move_trips. `reached` is the checkpoint_reached detail of a
    death at a checkpoint, so that news comes before the death.
    """
    moment = ctx._replace(now=at)
    friends = leave_friends(moment, blob["_id"])
    ctx.db.blobs.update_one(
        {"_id": blob["_id"]},
        {
            "$set": {
                "alive": False,
                "died_at": at,
                "death_cause": EXPEDITION,
                "health_now": 0,
                "location": None,
                "expedition_id": None,
                "friends": [],
            }
        },
    )
    if reached is not None:
        add_event(moment, "checkpoint_reached", [blob["_id"]], reached)
    add_friendships_ended(moment, blob["_id"], friends)
    add_event(moment, "died", [blob["_id"]], EXPEDITION)
    _close(ctx, trip, rewards.DIED, at)


def _come_home(ctx, blob, trip, at):
    """A blob reaches the Meadow, and the trip ends with the Stamina it taught.

    The blob is written before the trip is closed. If the engine stops in
    between, the next step finds the blob already home and only closes the
    trip, so the Stamina is never given twice and `stats_history` gets one
    entry for the trip.
    """
    if blob.get("expedition_id") != trip["_id"]:
        _close(ctx, trip, CAME_HOME, at, trip.get("stamina_gain"))
        return
    exhausted = rules.is_exhausted(blob)
    gain = rewards.stamina_growth(
        blob, trip["checkpoint"], CAME_HOME, ctx.config, exhausted
    )
    gain = round(gain, DECIMALS)
    if gain > 0:
        blob.update(apply_gains(blob, {"stamina": gain}, blob["rank"], ctx.config))
    blob["location"], blob["expedition_id"] = HOME, None
    # One snapshot of the stats the player sees, for the graphs in the bio.
    # It is written with the blob, so a trip never adds two.
    snapshot = {
        "at": at,
        "expedition_id": trip["_id"],
        "stats": dict(blob["stats_now"]),
    }
    blob["stats_history"] = [*(blob.get("stats_history") or []), snapshot]
    _save(
        ctx,
        blob,
        (
            "base",
            "stats_now",
            "health_now",
            "fatigue",
            "location",
            "expedition_id",
            "stats_history",
        ),
    )
    _close(ctx, trip, CAME_HOME, at, gain)


def _news_of_arrival(ctx, blob, where, outcome, gained):
    """The news of clearing a checkpoint, and the achievements it earns.

    The result first, then each new stat and a new rank, each with the
    world's achievement for it if this is the first time.
    """
    biome, number = where
    blob_id = [blob["_id"]]
    add_event(ctx, "checkpoint_reached", blob_id, f"{number}:{outcome['result']}")
    award(ctx, "checkpoint_cleared", f"{biome}:{number}")
    if number == len(ctx.config["expeditions"]["biomes"][biome]["checkpoints"]):
        award(ctx, "biome_cleared", biome)
    learned = [
        key
        for key in gained["gains"]
        if key not in blob["base"] and key not in blob["evolved"]
    ]
    for key in learned:
        add_event(ctx, "evolved_stat_gained", blob_id, key)
        award(ctx, "evolved_stat", key)
    if learned and holds_every_evolved_stat([*blob["evolved"], *learned]):
        award(ctx, "all_evolved_stats")
    if gained["rank"] != blob["rank"]:
        add_event(ctx, "rank_up", blob_id, gained["rank"])
        award(ctx, "rank_reached", gained["rank"])


def _log_entry(number, outcome, gained, at):
    """The trip's log entry for a checkpoint, with values as the player sees them."""
    return {
        "checkpoint": number,
        "result": outcome["result"],
        "damage": round(outcome["damage"], DECIMALS),
        "gains": {
            key: round(value, DECIMALS) for key, value in gained["gains"].items()
        },
        "at": at,
    }


def _die_at_checkpoint(ctx, blob, trip, entry):
    """The damage at a checkpoint takes the last of a blob's health.

    The death comes first, and it closes the trip, so a stop part-way can
    lose the log entry but never move the trip on.
    """
    detail = f"{entry['checkpoint']}:{rewards.DIED}"
    _die(ctx, blob, trip, entry["at"], detail)
    ctx.db.expeditions.update_one(
        {"_id": trip["_id"]},
        {"$set": {"checkpoint": entry["checkpoint"]}, "$push": {"log": entry}},
    )
    _save(ctx, blob, ("checkpoint_visits",))


def _count_visit(blob, biome, number, config):
    """Add 1 to a blob's visits to a checkpoint (not yet written)."""
    counts = visits(blob, biome, config)
    counts[number - 1] += 1
    blob["checkpoint_visits"] = {**(blob.get("checkpoint_visits") or {}), biome: counts}


def _arrive(ctx, blob, trip, at, rng):
    """A blob reaches the checkpoint ahead. Returns whether the trip goes on.

    Four draws for landing and the gains' own draws, then, for a blob that
    passes straight on, three more for the next stretch.
    """
    number = trip["checkpoint"] + 1
    biome = trip["biome"]
    checkpoint = rules.checkpoint_at(biome, number, ctx.config)
    outcome = rules.land(blob, checkpoint, trip["rolled"], ctx.config, rng)
    gained = rewards.checkpoint_gains(blob, checkpoint, outcome, ctx.config, rng)
    entry = _log_entry(number, outcome, gained, at)
    _count_visit(blob, biome, number, ctx.config)
    if outcome["result"] == rewards.DIED:
        _die_at_checkpoint(ctx, blob, trip, entry)
        return False
    fields = apply_gains(blob, gained["gains"], gained["rank"], ctx.config)
    fields["health_now"] = max(0.0, blob["health_now"] - outcome["damage"])
    changes = {"checkpoint": number, "rolled": None, "doomed_at": None}
    if number < trip["target"]:
        changes.update(
            set_off({**blob, **fields}, (biome, number + 1), at, ctx.config, rng)
        )
    else:
        fields["location"] = RESTING
        changes.update(
            {"heading": None, "stretch_started_at": at, "next_change_at": None}
        )
    # The trip, then the blob, then the news. A stop part-way can lose the
    # gains but never give them twice: the next step finds the trip moved on.
    ctx.db.expeditions.update_one(
        {"_id": trip["_id"]}, {"$set": changes, "$push": {"log": entry}}
    )
    before = {**blob}
    blob.update(fields)
    _save(
        ctx,
        blob,
        ("base", "evolved", "stats_now", "rank", "health_now", "fatigue")
        + ("checkpoint_visits", "location"),
    )
    _news_of_arrival(ctx._replace(now=at), before, (biome, number), outcome, gained)
    trip.update(changes)
    return True


def _travel(blob, trip, seconds, config):
    """Heal a travelling blob for some game seconds, and tire it on the way out.

    On a stretch towards a checkpoint the blob gains the share of the
    stretch's fatigue those seconds cover, up to its Stamina. On the way
    home it gains none.
    """
    blob["health_now"] = rules.heal(blob, seconds, config)
    if trip["heading"] != ONWARD or seconds <= 0:
        return
    whole = _game(trip["next_change_at"] - trip["stretch_started_at"], config)
    added = rules.stretch_fatigue(trip["biome"], trip["checkpoint"] + 1, config)
    share = 1.0 if whole <= 0 else min(1.0, seconds / whole)
    blob["fatigue"] = min(blob["stats_now"]["stamina"], blob["fatigue"] + added * share)


def move_trip(ctx, trip, start, rng):
    """Move one running trip from `start` to the end of the step.

    A trip can cross several moments in one step: reaching a checkpoint,
    passing it, and setting off for the next one. Each is handled at its
    own time, in order.
    """
    blob = ctx.db.blobs.find_one({"_id": trip["blob_id"]})
    if blob is None or not blob.get("alive"):
        died_at = (blob or {}).get("died_at") or ctx.now
        _close(ctx, trip, rewards.DIED, died_at)
        return
    expected = RESTING if trip["heading"] is None else TRAVELLING
    if blob.get("expedition_id") == trip["_id"] and blob["location"] != expected:
        _set_location(ctx, blob, expected)
    cursor = start
    while True:
        since = max(cursor, trip["stretch_started_at"])
        if trip["heading"] is None:
            seconds = _game(ctx.now - since, ctx.config)
            blob["health_now"] = rules.heal(blob, seconds, ctx.config)
            blob["fatigue"] = rules.recover(blob, seconds, ctx.config)
            _save(ctx, blob, ("health_now", "fatigue"))
            return
        event_at = trip["next_change_at"]
        doomed = trip.get("doomed_at")
        if doomed is not None:
            event_at = min(event_at, doomed)
        until = min(event_at, ctx.now)
        _travel(blob, trip, _game(until - since, ctx.config), ctx.config)
        cursor = until
        if event_at > ctx.now:
            _save(ctx, blob, ("health_now", "fatigue"))
            return
        if doomed is not None and doomed <= trip["next_change_at"]:
            _save(ctx, blob, ("health_now", "fatigue"))
            _die(ctx, blob, trip, doomed)
            return
        if trip["heading"] == HEADING_HOME:
            _come_home(ctx, blob, trip, event_at)
            return
        if not _arrive(ctx, blob, trip, event_at, rng):
            return


# After ageing (10), so a blob that died of old age this step is found dead
# and its trip closed. After healing at home (15), so a blob that comes home
# in this step is not healed twice for it.
@tick_step(order=25)
def move_trips(ctx):
    """Move every running trip of the world to the end of the step."""
    start = ctx.now - _real(ctx.game_seconds, ctx.config)
    query = {"world_id": ctx.world["_id"], "status": RUNNING}
    for trip in list(ctx.db.expeditions.find(query).sort("started_at", 1)):
        rng = rng_for(ctx.world["seed"], ctx.step, f"trip:{trip['_id']}")
        move_trip(ctx, trip, start, rng)
