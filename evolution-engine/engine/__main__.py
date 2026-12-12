"""Start the engine: `python -m engine`.

It reads MONGO_URI, MONGO_DBNAME and TICK_SECONDS from the environment (see
env.example) and wakes up every TICK_SECONDS until it is stopped.
"""

import logging
import os

from engine.db import connect
from engine.features import load_features
from engine.loop import run_forever

DEFAULT_TICK_SECONDS = 2


def main(ticks=None):
    """Connect, register every feature and run the loop."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    load_features()
    tick_seconds = float(os.environ.get("TICK_SECONDS", DEFAULT_TICK_SECONDS))
    if tick_seconds <= 0:
        raise ValueError("TICK_SECONDS must be more than 0")
    logging.getLogger(__name__).info("Engine started, waking every %ss", tick_seconds)
    run_forever(connect(), tick_seconds, ticks=ticks)


if __name__ == "__main__":  # pragma: no cover
    main()
