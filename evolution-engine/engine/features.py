"""Every feature module, so the engine registers them all at start-up.

Add one line per new module that uses engine.registry. Nothing else in the
engine needs to change for a new action handler or tick step.
"""

import importlib

# One module per line, each with a trailing comma.
FEATURES = (
    "engine.create_world",
    "engine.ageing",
    "engine.mishaps",
    "engine.recovery",
    "engine.love",
    "engine.friends",
    "engine.pairing",
    "engine.trips",
    "engine.achievements",
    "engine.purchases",
    "engine.speed",
    "engine.account",
    "engine.naming",
)


def load_features(names=None):
    """Import each feature module, which registers its handlers and steps."""
    for name in FEATURES if names is None else names:
        importlib.import_module(name)
