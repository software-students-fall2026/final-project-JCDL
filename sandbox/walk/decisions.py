"""The numbers the walkthrough asks for, and the engine config they make.

A decision is one number on the page, written the way a person thinks of it:
a chance as a percentage, a lifetime in game days. `build` turns a set of
decisions into a full engine config. The starting value of every decision is
read from the engine's own DEFAULT_CONFIG, so the page never drifts from it.
"""

import copy
import math

from adapters.expeditions import default_config
from walk.words import DAY, HOUR

BASE_STATS = ("strength", "speed", "health", "stamina")
BIOMES = {"w": "whispering_woods", "d": "sunscorch_desert"}
BIOME_NAMES = {"w": "Whispering Woods", "d": "Sunscorch Desert"}

# decision: (place in the config, what to multiply the config value by).
_SCALED = {
    "g_below": ("expeditions.growth.curve.y0", 100),
    "g_above": ("expeditions.growth.curve.y1", 100),
    "g_mid": ("expeditions.growth.curve.midpoint", 100),
    "g_steep": ("expeditions.growth.curve.steepness", 1),
    "k_unready": ("expeditions.odds.death_curve.y0", 100),
    "k_ready": ("expeditions.odds.death_curve.y1", 100),
    "k_mid": ("expeditions.odds.death_curve.midpoint", 100),
    "k_steep": ("expeditions.odds.death_curve.steepness", 1),
    "x_unready": ("expeditions.damage.curve.y0", 1),
    "x_ready": ("expeditions.damage.curve.y1", 1),
    "t_start": ("expeditions.fatigue.hurt_curve.x0", 100),
    "t_max": ("expeditions.fatigue.hurt_curve.y1", 100),
    "p_child": ("life.child_seconds", 1 / DAY),
    "p_adult": ("life.adult_seconds", 1 / DAY),
    "p_elder": ("life.elder_seconds", 1 / DAY),
    "p_speed": ("time.speed", 1),
    "p_rest": ("breeding.rest_seconds", 1 / HOUR),
    "p_pair": ("breeding.pair_chance_per_hour", 100),
    "m_start": ("meadow.start_capacity", 1),
    "m_first": ("meadow.first_room", 1),
    "m_step": ("meadow.room_step", 1),
    "m_cost": ("deity.costs.expand_meadow.first", 1),
    "m_coststep": ("deity.costs.expand_meadow.step", 1),
    "m_biome": ("deity.costs.open_biome", 1),
    "m_cp1": ("deity.achievements.checkpoint_cleared.whispering_woods:1", 1),
    "m_cp2": ("deity.achievements.checkpoint_cleared.whispering_woods:2", 1),
    "m_cp3": ("deity.achievements.checkpoint_cleared.whispering_woods:3", 1),
    "m_bio": ("deity.achievements.biome_cleared", 1),
}

# The hazard levels a checkpoint asks for: decision, biome, checkpoint, stat.
_HAZARDS = {
    "w2_phys": ("w", 2, "physical_resistance"),
    "w3_phys": ("w", 3, "physical_resistance"),
    "w3_eva": ("w", 3, "evasion"),
    "d2_heat": ("d", 2, "heat_resistance"),
    "d3_heat": ("d", 3, "heat_resistance"),
    "d3_poison": ("d", 3, "poison_resistance"),
}

# Decisions that are not config values. They are choices about how to look.
_EXTRAS = {
    "f_shape": ("even", "not in the engine yet"),
    "play_stop": (3, "the player's choice, not a config value"),
    "tg1": (80, "a target you set, not a config value"),
    "tg2": (65, "a target you set, not a config value"),
    "tg3": (45, "a target you set, not a config value"),
    "l_clears": (10, "an assumption about play, not in the config"),
    "l_places": (0, "a what-if, not in the config"),
    "l_ratio": (1.8, "a what-if, not in the config"),
}

# The most a decision may be, where the engine or the maths has a real limit.
_MOST = {
    "f_hi": 500,
    "t_start": 99,
    "tg1": 100,
    "tg2": 100,
    "tg3": 100,
    "l_places": 6,
    "l_clears": 200,
}
# No number on the page means anything past this, and the maths stays finite.
_LARGEST = 1_000_000
_LEAST = {"f_lo": 1, "p_speed": 0.01, "p_child": 0.01, "l_ratio": 1.01}
_WHOLE = ("f_lo", "f_hi", "l_clears", "l_places")


def _get(config, path):
    for part in path.split("."):
        config = config[int(part)] if isinstance(config, list) else config[part]
    return config


def _put(config, path, value):
    *parts, last = path.split(".")
    for part in parts:
        config = config[int(part)] if isinstance(config, list) else config[part]
    if isinstance(config, list):
        config[int(last)] = value
    else:
        config[last] = value


def _checkpoint(letter, number):
    return f"expeditions.biomes.{BIOMES[letter]}.checkpoints.{number - 1}"


def _checkpoint_keys():
    """The per-checkpoint decisions: decision -> (config path, kind)."""
    keys = {}
    for letter in BIOMES:
        for number in (1, 2, 3):
            where = _checkpoint(letter, number)
            keys[f"{letter}{number}"] = (f"{where}.recommended", "level")
            keys[f"{letter}d{number}"] = (f"{where}.damage", "plain")
            keys[f"{letter}f{number}"] = (f"{where}.fatigue", "plain")
    for key, (letter, number, stat) in _HAZARDS.items():
        keys[key] = (f"{_checkpoint(letter, number)}.recommended.{stat}", "plain")
    return keys


_CHECKPOINT_KEYS = _checkpoint_keys()


def _round(value):
    """Tidy a number worked out from the config, such as 0.6 * 100."""
    value = round(value, 6)
    return int(value) if value == int(value) else value


def defaults():
    """Every decision at the engine's value today."""
    config = default_config()
    low, high = config["blobs"]["founder_base_ranges"]["strength"]
    found = {"f_lo": low, "f_hi": high}
    for key, (path, scale) in _SCALED.items():
        found[key] = _round(_get(config, path) * scale)
    for key, (path, kind) in _CHECKPOINT_KEYS.items():
        value = _get(config, path)
        found[key] = value["strength"] if kind == "level" else value
    found.update({key: value for key, (value, _) in _EXTRAS.items()})
    return found


DEFAULTS = defaults()


def _number(value, fallback):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return fallback
    if not math.isfinite(number) or number < 0:
        return fallback
    return int(number) if number == int(number) else number


def clean(raw):
    """A full set of decisions from whatever the page sent.

    Anything missing or not a number becomes the engine's value. A number is
    only pulled back where it has a real limit, such as a founder stat below 1.
    """
    raw = raw if isinstance(raw, dict) else {}
    found = {}
    for key, start in DEFAULTS.items():
        if key == "f_shape":
            found[key] = "bell" if raw.get(key) == "bell" else "even"
            continue
        value = _number(raw.get(key), start)
        if key in _WHOLE:
            value = int(value + 0.5)
        value = max(value, _LEAST.get(key, 0))
        found[key] = min(value, _MOST.get(key, _LARGEST))
    found["f_hi"] = max(found["f_hi"], found["f_lo"])
    found["play_stop"] = min(3, max(1, int(found["play_stop"])))
    return found


def build(decisions):
    """The full engine config these decisions make."""
    config = default_config()
    ranges = config["blobs"]["founder_base_ranges"]
    for stat in BASE_STATS:
        ranges[stat] = [decisions["f_lo"], decisions["f_hi"]]
    for key, (path, scale) in _SCALED.items():
        _put(config, path, decisions[key] / scale)
    for key, (path, kind) in _CHECKPOINT_KEYS.items():
        if kind == "level":
            levels = _get(config, path)
            for stat in BASE_STATS:
                if stat in levels:
                    levels[stat] = decisions[key]
        else:
            _put(config, path, decisions[key])
    return config


def config_path(key):
    """Where a decision lives in the config, or why it has no place there."""
    if key in _EXTRAS:
        return _EXTRAS[key][1]
    if key in ("f_lo", "f_hi"):
        end = "low end" if key == "f_lo" else "high end"
        return f"blobs.founder_base_ranges ({end})"
    path = _SCALED[key][0] if key in _SCALED else _CHECKPOINT_KEYS[key][0]
    parts = path.split(".")
    return "".join(
        f"[{part}]" if part.isdigit() else ("." if index else "") + part
        for index, part in enumerate(parts)
    )


def leaves(config, path=""):
    """Every single value in a config, keyed by its dotted path."""
    if isinstance(config, dict):
        items = (
            (f"{path}.{key}" if path else key, value) for key, value in config.items()
        )
    elif isinstance(config, list):
        items = ((f"{path}[{index}]", value) for index, value in enumerate(config))
    else:
        return {path: config}
    found = {}
    for where, value in items:
        found.update(leaves(value, where))
    return found


def config_changes(decisions):
    """The config values these decisions change: (path, engine's, yours)."""
    before, after = leaves(default_config()), leaves(build(decisions))
    return [
        (path, before[path], _round(value))
        for path, value in after.items()
        if isinstance(value, (int, float))
        and not math.isclose(before[path], value, rel_tol=1e-9, abs_tol=1e-12)
    ]


def changed(decisions):
    """The decisions that differ from the engine's values."""
    return [key for key, start in DEFAULTS.items() if decisions[key] != start]


def with_values(decisions, **values):
    """A copy of the decisions with some replaced."""
    return {**copy.copy(decisions), **values}
