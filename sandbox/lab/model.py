"""Models: a decision written as ordered steps, and running it.

A model is a plain dictionary, saved as JSON in sandbox/models/. It has
named inputs and a list of steps that run in order. There are three kinds of
step:

- "chance": a curve turns one input into a chance. One roll decides whether
  that outcome happens. If it does, the model stops there.
  Example: the chance of dying, from the stat gap.
- "choice": each outcome gets a score from a curve of one input, softmax
  turns the scores into odds, and one roll picks the outcome. The model
  carries on, so later steps can depend on it.
  Example: grew, breakthrough or wild mate.
- "amount": draws a number from a distribution and keeps it with the result.
  With "when", it runs only after one of those outcomes.
  Example: how much a stat grows, only when it grew.

Running a model returns the outcome, the amounts, and a trace with one entry
per step that ran, which is what the page draws.
"""

import copy
import json
import random
import re
from collections import Counter
from pathlib import Path

from lab import formulas

MODELS = Path(__file__).resolve().parent.parent / "models"
KINDS = ("chance", "choice", "amount")


def check(model):
    """Raise ValueError if the model cannot run; return it unchanged if it can."""
    for key in ("name", "inputs", "steps"):
        if key not in model:
            raise ValueError(f"model is missing '{key}'")
    for number, item in enumerate(model["steps"], start=1):
        kind = item.get("kind")
        if kind not in KINDS:
            raise ValueError(f"step {number} has unknown kind {kind!r}")
        if kind == "chance":
            _check_curve(item, number, model["inputs"])
        elif kind == "choice":
            if not item.get("outcomes"):
                raise ValueError(f"step {number} has no outcomes")
            for option in item["outcomes"].values():
                _check_curve(option, number, model["inputs"])
        elif item.get("formula") not in formulas.DISTRIBUTIONS:
            raise ValueError(f"step {number} has unknown distribution")
    return model


def _check_curve(part, number, inputs):
    """Check one curve: a known formula on a known input."""
    if part.get("formula") not in formulas.CURVES:
        raise ValueError(f"step {number} has unknown curve {part.get('formula')!r}")
    if part.get("input") not in inputs:
        raise ValueError(f"step {number} uses unknown input {part.get('input')!r}")


def input_values(model, overrides=None):
    """The value of every input: its default, unless overrides gives one."""
    values = {name: spec["value"] for name, spec in model["inputs"].items()}
    values.update(overrides or {})
    return values


def run_once(model, values, rng):
    """Run the model once. Return (outcome, amounts, trace).

    outcome is None if no chance or choice step decided one.
    """
    outcome, amounts, trace = None, {}, []
    for item in model["steps"]:
        if item["kind"] == "amount" and "when" in item and outcome not in item["when"]:
            continue
        entry = {"id": item["id"], "kind": item["kind"]}
        trace.append(entry)
        if item["kind"] == "chance":
            x = values[item["input"]]
            chance = formulas.clamp(formulas.curve(item["formula"], x, item["params"]))
            roll = rng.random()
            entry.update(x=x, chance=chance, roll=roll, hit=roll < chance)
            if roll < chance:
                return item["outcome"], amounts, trace
        elif item["kind"] == "choice":
            scores = {
                name: formulas.curve(
                    part["formula"], values[part["input"]], part["params"]
                )
                for name, part in item["outcomes"].items()
            }
            odds = formulas.softmax(scores, item.get("temperature", 1.0))
            roll = rng.random()
            outcome = formulas.pick(odds, roll)
            entry.update(scores=scores, odds=odds, roll=roll, outcome=outcome)
        else:
            value = formulas.sample(item["formula"], rng, item["params"])
            amounts[item["id"]] = value
            entry.update(value=value)
    return outcome, amounts, trace


def run_many(model, values, times, seed=None):
    """Run the model `times` times. Return (outcome counts, amounts by step).

    Run number i always gets the same random numbers for a given seed, however
    the model is set up. So when two versions are compared, a run only comes
    out differently if the change itself made it different.
    """
    if times < 1:
        raise ValueError("times must be at least 1")
    base = random.randrange(2**32) if seed is None else seed
    counts, amounts = Counter(), {}
    for number in range(times):
        rng = random.Random(base * 1_000_003 + number)
        outcome, drawn, _trace = run_once(model, values, rng)
        counts[outcome] += 1
        for key, value in drawn.items():
            amounts.setdefault(key, []).append(value)
    return counts, amounts


def slug(name):
    """A safe file name for a model: lowercase letters, digits and dashes."""
    cleaned = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not cleaned:
        raise ValueError("a model needs a name with letters or digits")
    return cleaned


def save(model, folder=MODELS):
    """Write the model to <folder>/<name>.json and return the path."""
    check(model)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{slug(model['name'])}.json"
    path.write_text(json.dumps(model, indent=2) + "\n", encoding="utf-8")
    return path


def load(name, folder=MODELS):
    """Read a saved model by name."""
    path = Path(folder) / f"{slug(name)}.json"
    return check(json.loads(path.read_text(encoding="utf-8")))


def saved(folder=MODELS):
    """The names of every saved model, sorted."""
    folder = Path(folder)
    if not folder.exists():
        return []
    return sorted(path.stem for path in folder.glob("*.json"))


def duplicate(model):
    """A deep copy, so the page can edit a model without changing the saved one."""
    return copy.deepcopy(model)
