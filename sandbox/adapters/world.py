"""Run a whole world over time with the engine's real clock and breeding rules.

What comes from the engine, unchanged:
- `engine.clock.plan_advance` and `split`: how far a world moves while the
  player is away, when it pauses, and how many steps a wake-up covers.
- `engine.create_world.make_founders`: the founders.
- `engine.breeding.pair_can_breed` and `count_children`, and
  `genes.inheritance.inherit`: who can breed, how many children, and what
  each child inherits.

What the sandbox stands in for, because the engine has no tick step for it
yet: ageing through the life stages and death of old age (section 7 of
docs/game-spec.md), and how pairs form, which uses
`breeding.pair_chance_per_hour`. Stats do not rise and fall with age here.
"""

import copy
import random
from collections import Counter
from datetime import datetime, timedelta

from engine.clock import plan_advance, split
from engine.create_world import make_founders
from engine import breeding
from genes.inheritance import inherit
from genes.table import BASE_STATS

START = datetime(2026, 1, 1)
HOUR = 3600
DAY = 24 * HOUR

# How the cap on time away is counted. Issue #82 leaves this open.
CAP_MODES = {
    "real": "Real time (the engine today)",
    "game": "Game time (the cap divided by the speed)",
    "both": "Whichever comes first: real time, or game time",
}


def real_cap_seconds(time_config, mode, game_cap_seconds=None):
    """The cap on time away in real seconds, counted the way `mode` says.

    `game_cap_seconds` is the game-time limit for "game" and "both"; it
    defaults to `away_cap_seconds`.
    """
    real = time_config["away_cap_seconds"]
    game = real if game_cap_seconds is None else game_cap_seconds
    as_real = game / time_config["speed"] if time_config["speed"] > 0 else real
    if mode == "real":
        return real
    if mode == "game":
        return as_real
    if mode == "both":
        return min(real, as_real)
    raise ValueError(f"unknown cap mode {mode!r}")


def away(config, away_seconds, mode="real", game_cap_seconds=None):
    """What happens to a world while its player is away for `away_seconds`.

    Uses the engine's own plan_advance. Returns the cap in real seconds, the
    real and game seconds the world lived, and the real seconds it was
    paused, which is also how far its timers shift when the player returns.
    """
    time_config = dict(config["time"])
    time_config["away_cap_seconds"] = real_cap_seconds(
        time_config, mode, game_cap_seconds
    )
    back = START + timedelta(seconds=away_seconds)
    plan = plan_advance(START, START, back, time_config)
    lived = (plan.end - plan.start).total_seconds()
    # On return the engine sees the stopped clock and skips the gap.
    on_return = plan_advance(plan.end, back, back, time_config)
    return {
        "cap_real_seconds": time_config["away_cap_seconds"],
        "lived_real_seconds": lived,
        "lived_game_seconds": lived * time_config["speed"],
        "paused_real_seconds": on_return.paused.total_seconds(),
    }


def tick_load(config, tick_seconds):
    """What one engine wake-up does for one world, from the engine's split.

    Returns the game seconds a wake-up covers, how many steps that is, and
    whether the engine keeps up (it takes at most max_steps_per_tick steps
    per wake-up, and the rest waits for the next one).
    """
    time_config = config["time"]
    end = START + timedelta(seconds=tick_seconds)
    steps = len(split(START, end, time_config))
    game = tick_seconds * time_config["speed"]
    needed = -(-game // time_config["max_step_seconds"]) if game > 0 else 0
    return {
        "game_seconds": game,
        "steps": steps,
        "keeps_up": needed <= time_config["max_steps_per_tick"],
    }


def lifespan(config):
    """A blob's whole life in game seconds: childhood, adulthood, elder stage."""
    life = config["life"]
    return life["child_seconds"] + life["adult_seconds"] + life["elder_seconds"]


def stage(age, config):
    """The life stage at an age in game seconds, or None past the end of life."""
    life = config["life"]
    if age < life["child_seconds"]:
        return "child"
    if age < life["child_seconds"] + life["adult_seconds"]:
        return "adult"
    if age < lifespan(config):
        return "elder"
    return None


def _child(parents, config, rng, now, number):
    """A newborn, with what it inherits from the real inheritance rules."""
    child = copy.deepcopy(parents[0])
    child.update(inherit(parents, [], config, rng))
    child.update(
        {
            "_id": f"child-{number}",
            "age": 0,
            "life_stage": "child",
            "times_bred": 0,
            "last_bred_at": None,
            "born_at": now,
            "stats_now": dict(child["base"]),
        }
    )
    return child


def _breed(living, room, when, config, rng):
    """Pairs form at random and breed with the real rules. Returns the newborns.

    `when` is (the game time now, the hours the step covers).
    """
    now, hours = when
    chance = config["breeding"]["pair_chance_per_hour"] * hours
    adults = [blob for blob in living if breeding.can_breed(blob, now, config)]
    rng.shuffle(adults)
    born = []
    for first, second in zip(adults[::2], adults[1::2]):
        pair = (first, second)
        if rng.random() >= chance:
            continue
        if not breeding.pair_can_breed(pair, room - len(born), now, config):
            continue
        for blob in pair:
            blob["times_bred"] += 1
            blob["last_bred_at"] = now
        for _ in range(breeding.count_children(pair, room - len(born), config, rng)):
            born.append(_child(list(pair), config, rng, now, rng.random()))
    return born


def _snapshot(day, living, deaths):
    """One row of the timeline."""
    stages = Counter(blob["life_stage"] for blob in living)
    row = {"day": day, "alive": len(living), **stages, **deaths}
    for stat in BASE_STATS:
        values = [blob["base"][stat] for blob in living]
        row[stat] = sum(values) / len(values) if values else 0.0
    return row


def _step(living, game_now, config, rng, counts):
    """One engine step of game time: ageing, death of old age, then breeding.

    Returns the blobs alive after it. `counts` gains the births and deaths.
    """
    step_game = config["time"]["max_step_seconds"]
    for blob in living:
        blob["age"] += step_game
        blob["life_stage"] = stage(blob["age"], config)
    counts["old age"] += sum(blob["life_stage"] is None for blob in living)
    living = [blob for blob in living if blob["life_stage"] is not None]
    room = config["meadow"]["start_capacity"] - len(living)
    born = _breed(living, room, (game_now, step_game / HOUR), config, rng)
    counts["births"] += len(born)
    return living + born


def _founders(config, rng):
    """The engine's own founders, each given an id for the breeding rules."""
    founders = make_founders("sandbox", START, config, rng)
    for number, blob in enumerate(founders):
        blob["_id"] = f"founder-{number}"
    return founders


def simulate(config, real_days, seed, away_window=None, cap=None):
    """A world over `real_days` of real time, one engine step at a time.

    `away_window` is (start day, days away) for a player who leaves; while
    away the world lives until the cap, then pauses until they return.
    `cap` is (mode, game_cap_seconds) for how the cap is counted.
    Returns one timeline row per step: real day, population by stage,
    average base stats, and births and deaths by cause so far.
    """
    rng = random.Random(seed)
    step_game = config["time"]["max_step_seconds"]
    step_real = step_game / config["time"]["speed"]
    living = _founders(config, rng)
    frozen = _frozen(config, away_window, cap)
    game_now, counts, timeline, real = START, Counter(), [], 0.0
    while real < real_days * DAY:
        real += step_real
        if not frozen[0] <= real < frozen[1]:
            game_now += timedelta(seconds=step_game)
            living = _step(living, game_now, config, rng, counts)
        timeline.append(_snapshot(real / DAY, living, counts))
    return timeline


def _frozen(config, away_window, cap):
    """The real-second window in which the world is paused, or an empty one."""
    if not away_window:
        return (0.0, 0.0)
    start_day, days = away_window
    mode, game_cap = cap or ("real", None)
    cap_real = real_cap_seconds(config["time"], mode, game_cap)
    leave = start_day * DAY
    return (leave + cap_real, leave + days * DAY)
