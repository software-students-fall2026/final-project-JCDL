"""The eight steps in order, and what the page asks of them."""

from walk import trips
from walk.blob_steps import FOUNDERS, GROWTH, LEVELS, READY
from walk.decisions import BIOME_NAMES, BIOMES, DEFAULTS, changed, config_path
from walk.trip_steps import TRIP
from walk.words import pct, shown
from walk.world_steps import LONG, PACE, REWARDS

STEPS = (FOUNDERS, GROWTH, LEVELS, READY, TRIP, PACE, LONG, REWARDS)
BY_ID = {step["id"]: step for step in STEPS}


def _biomes_of(step):
    return tuple(BIOMES) if step["biome"] else ("w",)


def all_fields(step):
    """Every field of a step across its biomes, each once: (biome, field)."""
    seen, found = set(), []
    for biome in _biomes_of(step):
        for field in step["fields"](biome):
            if field["k"] not in seen:
                seen.add(field["k"])
                found.append((biome, field))
    return found


def owners():
    """Which step each decision belongs to: decision -> step id."""
    return {field["k"]: step["id"] for step in STEPS for _, field in all_fields(step)}


def field_name(step, biome, field):
    """A field's label, with its place in front when the step has two."""
    shared = field["k"] in {f["k"] for f in step["fields"]("w")} & {
        f["k"] for f in step["fields"]("d")
    }
    if step["biome"] and not shared:
        return f"{BIOME_NAMES[biome]}, {field['label']}"
    return field["label"]


def outline():
    """What the page needs once: the steps, the engine's values and the owners."""
    return {
        "steps": [
            {key: step[key] for key in ("id", "nav", "q", "how", "biome")}
            for step in STEPS
        ],
        "defaults": DEFAULTS,
        "owners": owners(),
        "biomes": BIOME_NAMES,
    }


def _biome(step, asked):
    """The biome to show: the one asked for, if the step has two and it is real."""
    if step["biome"] and isinstance(asked, str) and asked in BIOMES:
        return asked
    return "w"


def view(step_id, biome, decisions):
    """One step as the page shows it for these decisions."""
    step = BY_ID[step_id]
    biome = _biome(step, biome)
    fields = [
        {**field, "path": config_path(field["k"])} for field in step["fields"](biome)
    ]
    return {
        "id": step_id,
        "biome": biome,
        "fields": fields,
        "picture": step["picture"](decisions, biome),
        "means": step["means"](decisions, biome),
    }


def recommend(step_id, biome, decisions):
    """The recommended values for a step, and why."""
    step = BY_ID[step_id]
    return step["recommend"](decisions, _biome(step, biome))


def context(step_id, biome, decisions):
    """Everything about a step as text, to paste into a chat with an assistant."""
    step = BY_ID[step_id]
    shown_step = view(step_id, biome, decisions)
    number = STEPS.index(step) + 1
    homes = [choice["home"] for choice in trips.choices(decisions, BIOMES["w"])]
    numbers = "; ".join(
        f"{field['label']} = {shown(decisions[field['k']])} "
        f"(engine {shown(DEFAULTS[field['k']])})"
        for field in shown_step["fields"]
    )
    changes = "; ".join(
        f"{config_path(key)} {shown(DEFAULTS[key])} to {shown(decisions[key])}"
        for key in changed(decisions)
    )
    return "\n\n".join(
        [
            "I am balancing the browser game Blob God with its balance "
            "walkthrough. Answer in plain, short sentences. Use the real "
            "numbers below. If you recommend values, say exactly which fields "
            "and numbers, and why. Say so when something is a judgment call.",
            "THE GAME: the player is a god over a meadow of blobs. Blobs have "
            "four base stats (Strength, Speed, Health, Stamina), age from child "
            "to adult to elder, breed, and go on expeditions past up to three "
            "checkpoints. A blob that lives through a checkpoint waits there "
            "and the player picks keep going or come home. No blob turns back "
            "by itself. At a checkpoint: readiness is the blob's stats over the "
            "recommended levels, averaged; one survival roll from a curve over "
            "readiness; then damage off Health, more when under-ready; then "
            "the tested stats grow.",
            "THE STEPS, IN ORDER: "
            + "; ".join(
                f"{index + 1}. {each['nav']}" for index, each in enumerate(STEPS)
            )
            + ". Later steps depend on earlier ones.",
            f"CURRENT STEP: {number}. {step['q']} How it works: {step['how']}",
            f"THIS STEP'S NUMBERS: {numbers}",
            "WHAT THE WALKTHROUGH WORKED OUT: " + " ".join(shown_step["means"]),
            f"FOUNDERS SENT STRAIGHT ON IN THE WOODS: {pct(homes[0])} are alive "
            f"after checkpoint 1, {pct(homes[1])} after checkpoint 2, "
            f"{pct(homes[2])} after all three.",
            f"DECISIONS THAT DIFFER FROM THE ENGINE: {changes or 'none'}",
            "MY QUESTION: ",
        ]
    )
