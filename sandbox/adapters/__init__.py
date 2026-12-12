"""Thin wrappers that run the real engine functions, read-only.

Importing this package puts `evolution-engine/` on the import path, so the
adapters run the engine's own code with the sandbox's config and a random
generator that records every roll. Nothing here changes the engine.
"""

import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[2] / "evolution-engine"
# Appended, so a sandbox module never hides behind an engine one of the same name.
if str(ENGINE) not in sys.path:
    sys.path.append(str(ENGINE))
