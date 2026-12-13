"""The last page: what changed, what it leads to, and text to copy out."""

import json

from walk import steps, trips
from walk.decisions import BIOMES, DEFAULTS, changed, config_changes, config_path
from walk.words import pct, shown

NOTHING = "No changes from the engine."


def changes(decisions):
    """Each changed decision, with its name, where it lives and both values."""
    owner = steps.owners()
    found = []
    for key in changed(decisions):
        step = steps.BY_ID[owner[key]]
        biome, field = next(
            (biome, field)
            for biome, field in steps.all_fields(step)
            if field["k"] == key
        )
        found.append(
            {
                "k": key,
                "label": steps.field_name(step, biome, field),
                "path": config_path(key),
                "was": shown(DEFAULTS[key]),
                "now": shown(decisions[key]),
            }
        )
    return found


def result(decisions):
    """One sentence on what the decisions do to a founder's first trip."""
    yours = trips.choices(decisions, BIOMES["w"])
    engine = trips.choices(DEFAULTS, BIOMES["w"])
    return (
        "With these decisions, founders on a first trip into the Woods come home "
        f"alive {pct(yours[0]['home'])} of the time if the player stops after "
        f"checkpoint 1, {pct(yours[1]['home'])} after checkpoint 2 and "
        f"{pct(yours[2]['home'])} going for all three. With the engine's numbers "
        f"today: {pct(engine[0]['home'])}, {pct(engine[1]['home'])} and "
        f"{pct(engine[2]['home'])}."
    )


def config_lines(decisions):
    """One line per changed config value: path, the engine's value, yours."""
    lines = [
        f"{path}: {before} -> {after}"
        for path, before, after in config_changes(decisions)
    ]
    return "\n".join(lines) if lines else NOTHING


def _nest(found, path, value):
    parts = path.replace("[", ".").replace("]", "").split(".")
    for part in parts[:-1]:
        found = found.setdefault(part, {})
    found[parts[-1]] = value


def config_block(decisions):
    """The changed config values as nested JSON, shaped like the config."""
    found = {}
    for path, _, after in config_changes(decisions):
        _nest(found, path, after)
    if not found:
        return NOTHING
    return (
        json.dumps(found, indent=2)
        + "\n\nLists show only the entries that changed, keyed by position: "
        "0 is the first."
    )


def notes(decisions, decided, everything=False):
    """The decisions step by step in plain words. `decided` is the step ids
    marked decided. With `everything`, unchanged numbers are listed too."""
    lines = []
    for index, step in enumerate(steps.STEPS):
        state = "decided" if step["id"] in decided else "not decided"
        lines.append(f"Step {index + 1}: {step['nav']} ({state})")
        for biome, field in steps.all_fields(step):
            key = field["k"]
            differs = decisions[key] != DEFAULTS[key]
            if not differs and not everything:
                continue
            was = f" (engine: {shown(DEFAULTS[key])})" if differs else ""
            lines.append(
                f"  {steps.field_name(step, biome, field)}: "
                f"{shown(decisions[key])}{was}  [{config_path(key)}]"
            )
    return "\n".join(lines + ["", result(decisions)])


def summary(decisions, decided):
    """Everything the last page shows and copies."""
    return {
        "changes": changes(decisions),
        "result": result(decisions),
        "copy": {
            "lines": config_lines(decisions),
            "block": config_block(decisions),
            "notes": notes(decisions, decided),
            "all": notes(decisions, decided, everything=True),
        },
    }
