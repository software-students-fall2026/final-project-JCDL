"""Every feature module, so the engine registers them all at start-up.

Add one line per new module that uses engine.registry. Nothing else in the
engine needs to change for a new action handler or tick step.
"""

import importlib

FEATURES = ("engine.create_world",)


def load_features(names=FEATURES):
    """Import each feature module, which registers its handlers and steps."""
    for name in names:
        importlib.import_module(name)
