"""The engine's wake-up loop.

Each wake-up is one tick: read the config, handle the waiting player
requests, then move every active world forward. The loop never stops because
one tick failed. It logs the error and tries again on the next wake-up.
"""

import logging
import time
from typing import NamedTuple

from engine.actions import handle_pending
from engine.registry import REGISTRY
from engine.timeutil import utc_now

LOG = logging.getLogger(__name__)


class StepContext(NamedTuple):
    """What a tick step gets for one world."""

    db: object
    world: dict
    now: object
    config: dict


def read_config(db):
    """The stored config document, or an empty one before it exists."""
    return db.config.find_one({"_id": "config"}) or {}


def advance_worlds(db, now, config, registry):
    """Run every tick step once for every active world. Returns how many worlds.

    A step that fails is logged and skipped for that world only, so one broken
    world or step never stops the others. Each step reads the world fresh, so
    it sees what the steps before it changed.
    """
    steps = registry.steps()
    count = 0
    for world_id in db.worlds.distinct("_id", {"status": "active"}):
        for step in steps:
            world = db.worlds.find_one({"_id": world_id})
            try:
                step.run(StepContext(db, world, now, config))
            except Exception:  # pylint: disable=broad-exception-caught
                LOG.exception("Step %s failed for world %s", step.name, world_id)
        count += 1
    return count


def run_tick(db, now, registry=REGISTRY):
    """One wake-up: handle the pending actions, then move the worlds forward."""
    config = read_config(db)
    handle_pending(db, now, config, registry)
    advance_worlds(db, now, config, registry)


def run_forever(db, tick_seconds, registry=REGISTRY, ticks=None, sleep=time.sleep):
    """Wake up every `tick_seconds` and run a tick, for ever.

    `ticks` stops the loop after that many wake-ups, for tests.
    """
    done = 0
    while ticks is None or done < ticks:
        started = time.monotonic()
        try:
            run_tick(db, utc_now(), registry)
        except Exception:  # pylint: disable=broad-exception-caught
            LOG.exception("Tick failed")
        done += 1
        sleep(max(0.0, tick_seconds - (time.monotonic() - started)))
