"""The engine's wake-up loop.

Each wake-up is one tick: read the config (storing the defaults the first
time), skip the paused time of any world whose player came back, handle the
waiting player requests, then move every active world forward. The loop
never stops because one tick failed. It logs the error and tries again on
the next wake-up.
"""

import logging
import time

from engine.actions import handle_pending
from engine.clock import advance_world, resume_world
from engine.config import load_config
from engine.registry import REGISTRY
from engine.timeutil import utc_now

LOG = logging.getLogger(__name__)


def resume_worlds(db, now, config):
    """Skip the paused time of every active world whose player came back.

    This runs before the actions, so a timer an action sets is not shifted
    by a pause that ended before the action. A world that fails is logged
    and skipped.
    """
    for world in db.worlds.find({"status": "active"}):
        try:
            resume_world(db, world, now, config)
        except Exception:  # pylint: disable=broad-exception-caught
            LOG.exception("World %s failed to resume", world["_id"])


def advance_worlds(db, now, config, registry):
    """Move every active world's clock forward. Returns how many moved without error.

    A world that fails is logged and skipped, so it never stops the others.
    """
    count = 0
    for world in db.worlds.find({"status": "active"}):
        try:
            advance_world(db, world, now, config, registry)
            count += 1
        except Exception:  # pylint: disable=broad-exception-caught
            LOG.exception("World %s failed to move forward", world["_id"])
    return count


def run_tick(db, now, registry=REGISTRY):
    """One wake-up: resume paused worlds, handle the actions, move the worlds."""
    config = load_config(db)
    resume_worlds(db, now, config)
    try:
        handle_pending(db, now, config, registry)
    except Exception:  # pylint: disable=broad-exception-caught
        # The unhandled actions stay pending for the next wake-up.
        LOG.exception("Handling the actions failed")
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
