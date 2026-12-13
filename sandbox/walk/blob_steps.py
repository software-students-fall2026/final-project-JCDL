"""Steps 1 to 4: founders, growth, checkpoint levels and the survival roll."""

from adapters.expeditions import default_config, evaluate, rules
from walk import founders, pictures
from walk.decisions import BIOMES, DEFAULTS, build, with_values
from walk.pictures import ENGINE, YOURS, chart, heading, line, note
from walk.words import one, pct, pct1

WOODS = BIOMES["w"]
ENGINE_CONFIG = default_config()


def number(key, label, **more):
    """A number field. `more` takes step, most and least for its slider."""
    return {"k": key, "label": label, "type": "num", **more}


def select(key, label, options):
    """A field with a few named choices."""
    return {"k": key, "label": label, "type": "sel", "options": options}


def readiness_at(decisions, biome):
    """How ready a typical founder is for each checkpoint of a biome."""
    config, blob = build(decisions), founders.typical_blob(decisions)
    checkpoints = config["expeditions"]["biomes"][biome]["checkpoints"]
    return [rules.readiness(blob, checkpoint, config) for checkpoint in checkpoints]


# ---- Step 1: founders ----


def _founder_fields(_biome):
    return [
        number("f_lo", "Lowest a founder stat can be"),
        number("f_hi", "Highest a founder stat can be"),
        select(
            "f_shape",
            "How the rolls are spread",
            [
                ["even", "Evenly: every value equally likely"],
                ["bell", "Bell curve: most near the middle"],
            ],
        ),
    ]


def _founder_picture(decisions, _biome):
    yours, engine = founders.distribution(decisions), founders.distribution(DEFAULTS)
    top = max(share for _, share in yours + engine) * 1.15
    low, high = DEFAULTS["f_lo"], DEFAULTS["f_hi"]
    box = [[low - 0.5, 0], [low - 0.5, engine[0][1]]]
    box += [[high + 0.5, engine[0][1]], [high + 0.5, 0]]
    every = 1 if len(yours) <= 14 else 2
    return [
        chart(
            "How likely each founder stat value is",
            "Across: the value of one base stat",
            "Up: share of founders with that value",
            max(decisions["f_hi"], high) + 1,
            top,
            x_min=min(decisions["f_lo"], low) - 1,
            x_ticks=[value for value, _ in yours][::every],
            y_format="pct",
            bars=[{"x": value, "y": share} for value, share in yours],
            lines=[line(box, "was")],
            legend=[YOURS, {**ENGINE, "text": f"the engine today ({low} to {high})"}],
        )
    ]


def _founder_means(decisions, _biome):
    spread = founders.distribution(decisions)
    low, high = decisions["f_lo"], decisions["f_hi"]
    edge = spread[0][1] + spread[-1][1] if len(spread) > 1 else 1
    bell = decisions["f_shape"] == "bell"
    return [
        f"A typical founder has about {one(founders.typical(decisions))} in each "
        "base stat. Everything after this step is judged against that number.",
        f"The weakest founder stat is {low} and the strongest is {high}, so the "
        f"best founder is {one(high / low)} times the worst.",
        f"{pct(edge)} of rolls land on the very lowest or very highest value. "
        + (
            "With a bell curve the extremes are rare, so most founders feel "
            "alike and a great one is a treat."
            if bell
            else "With even rolls an extreme founder is as common as an average one."
        ),
        (
            "The engine cannot roll a bell curve today. Choosing it means a "
            "small engine change."
            if bell
            else "This is how the engine rolls today."
        ),
    ]


def _founder_recommend(_decisions, _biome):
    return {
        "text": "Bell curve from 5 to 15. The typical founder stays at 10, which "
        "keeps every other number easy to read. Most founders land between 8 "
        "and 12, and a 5 or a 15 turns up about once in 40 rolls, so a rare "
        "great founder is exciting without making the first trip a lottery. "
        "The bell curve needs a small engine change. Until then, an even roll "
        "from 8 to 12 is the closest the engine can do.",
        "set": {"f_lo": 5, "f_hi": 15, "f_shape": "bell"},
    }


# ---- Step 2: growth ----

_GROWTH_KEYS = ("g_below", "g_above", "g_mid", "g_steep")


def _growth_curve(decisions):
    return build(decisions)["expeditions"]["growth"]["curve"]


def growth_line(decisions, clears):
    """A typical founder's Strength as it clears Woods checkpoint 1 again and again."""
    curve, level = _growth_curve(decisions), decisions["w1"]
    stat = founders.typical(decisions)
    points = [[0, stat]]
    for clear in range(1, clears + 1):
        stat += level * evaluate(curve, stat / level) if level > 0 else 0
        points.append([clear, stat])
    return points


def _growth_fields(_biome):
    return [
        number(
            "g_below", "Gain for a blob far below the level, % of the level", step=0.5
        ),
        number(
            "g_above", "Gain for a blob far above the level, % of the level", step=0.1
        ),
        number(
            "g_mid",
            "Stat, as % of the level, where the gain is halfway between those two",
            most=200,
        ),
        number(
            "g_steep", "How sharply the gain drops around that point", most=20, step=0.5
        ),
    ]


def _growth_picture(decisions, _biome):
    curve = _growth_curve(decisions)
    engine = ENGINE_CONFIG["expeditions"]["growth"]["curve"]
    top = max(decisions["g_below"] / 100, engine["y0"], 0.02) * 1.15
    middle = founders.typical(decisions)
    dots = []
    for index, key in enumerate(("w1", "w2", "w3")):
        share = min(2, middle / decisions[key]) if decisions[key] > 0 else 2
        dots.append(
            {
                "x": share,
                "y": evaluate(curve, share),
                "label": f"Typical founder at Woods checkpoint {index + 1}",
            }
        )
    yours = growth_line(decisions, 20)
    before = growth_line(
        with_values(decisions, **{key: DEFAULTS[key] for key in _GROWTH_KEYS}), 20
    )
    high = max(yours[-1][1], before[-1][1], decisions["w2"]) * 1.1
    return [
        heading("1. The gain depends on the gap"),
        chart(
            "Gain per checkpoint against how the blob's stat compares to the level",
            "Across: the blob's stat as a share of the checkpoint's level "
            "(100% = exactly at it)",
            "Up: gain per checkpoint, % of the level",
            2,
            top,
            x_ticks=[0, 0.5, 1, 1.5, 2],
            x_format="pct",
            y_format="pct1",
            lines=[
                line(pictures.curve_points(engine, 2), "was"),
                line(pictures.curve_points(curve, 2)),
            ],
            dots=dots,
            legend=[
                YOURS,
                ENGINE,
                note(
                    "Circles: a typical founder at each Woods checkpoint. Left of "
                    "100% is below the level, right is above."
                ),
            ],
        ),
        heading("2. What that does over many trips"),
        chart(
            "Strength of a typical founder as it clears checkpoint 1 again and again",
            "Across: times it has cleared Woods checkpoint 1",
            "Up: its Strength",
            20,
            high,
            x_ticks=[0, 5, 10, 15, 20],
            lines=[line(before, "was"), line(yours)],
            hlines=[
                {
                    "y": decisions["w2"],
                    "label": f"Level of Woods checkpoint 2 ({decisions['w2']})",
                }
            ],
            legend=[
                YOURS,
                ENGINE,
                note(
                    "The line flattens because the gap closes: the stronger it "
                    "gets, the less checkpoint 1 teaches it."
                ),
            ],
        ),
    ]


def _growth_means(decisions, _biome):
    curve, middle = _growth_curve(decisions), founders.typical(decisions)
    path = growth_line(decisions, 60)
    examples = ", ".join(
        f"a stat of {stat} gains +{one(10 * evaluate(curve, stat / 10))}"
        for stat in (5, 8, 10, 12, 15)
    )
    gains = [
        (
            one(decisions[key] * evaluate(curve, middle / decisions[key]))
            if decisions[key] > 0
            else "0"
        )
        for key in ("w1", "w2", "w3")
    ]
    reached = next((clear for clear, stat in path if stat >= decisions["w2"]), None)
    return [
        f"At a checkpoint with a level of 10: {examples}.",
        "The same blob learns more at a harder checkpoint. A typical founder "
        f"({one(middle)}) gains +{gains[0]} at Woods checkpoint 1 (level "
        f"{decisions['w1']}), +{gains[1]} at checkpoint 2 (level {decisions['w2']}) "
        f"and +{gains[2]} at checkpoint 3 (level {decisions['w3']}), if it "
        "survives them.",
        f"Clearing only checkpoint 1, a typical founder goes from {one(middle)} "
        f"to {one(path[5][1])} Strength after 5 clears and {one(path[10][1])} "
        "after 10. "
        + (
            f"It never reaches the level of checkpoint 2 ({decisions['w2']}) that way."
            if reached is None
            else f"It reaches the level of checkpoint 2 ({decisions['w2']}) "
            f"after {reached} clears."
        ),
        "So this step decides the trade the player faces: safe, slow growth at "
        "an easy checkpoint, or fast, risky growth at a hard one.",
    ]


def _growth_recommend(_decisions, _biome):
    return {
        "text": "Keep the engine's values. They already make the gap matter in "
        "the right way: a weak blob catches up quickly, a blob at the level "
        "gains a medium amount, and a strong blob gains almost nothing from an "
        "easy checkpoint, so players must push forward or breed. Come back "
        "here only if step 3 shows the gaps between checkpoints take too many "
        "trips to close.",
        "set": {key: DEFAULTS[key] for key in _GROWTH_KEYS},
    }


# ---- Step 3: checkpoint levels ----

_LEVEL_FIELDS = {
    "w": [
        ("w1", "Checkpoint 1: Strength and Speed"),
        ("w2", "Checkpoint 2: Strength and Speed"),
        ("w2_phys", "Checkpoint 2: Physical resistance"),
        ("w3", "Checkpoint 3: Strength and Speed"),
        ("w3_phys", "Checkpoint 3: Physical resistance"),
        ("w3_eva", "Checkpoint 3: Evasion"),
    ],
    "d": [
        ("d1", "Checkpoint 1: Strength"),
        ("d2", "Checkpoint 2: Strength"),
        ("d2_heat", "Checkpoint 2: Heat resistance"),
        ("d3", "Checkpoint 3: Strength"),
        ("d3_heat", "Checkpoint 3: Heat resistance"),
        ("d3_poison", "Checkpoint 3: Poison resistance"),
    ],
}


def _level_fields(biome):
    return [number(key, label) for key, label in _LEVEL_FIELDS[biome]]


def _levels(decisions, biome):
    return [decisions[f"{biome}{index}"] for index in (1, 2, 3)]


def _level_picture(decisions, biome):
    spread, levels = founders.distribution(decisions), _levels(decisions, biome)
    top = max(share for _, share in spread) * 1.3
    ticks = sorted({decisions["f_lo"], decisions["f_hi"], *levels})
    return [
        chart(
            "Founder stats against the three checkpoint levels",
            "Across: the value of one base stat",
            "Up: share of founders with that value",
            max(decisions["f_hi"], *levels) + 2,
            top,
            x_min=min(decisions["f_lo"], *levels) - 2,
            x_ticks=ticks,
            y_format="pct",
            bars=[{"x": value, "y": share} for value, share in spread],
            vlines=[
                {"x": level, "label": f"Checkpoint {index + 1}: {level}"}
                for index, level in enumerate(levels)
            ],
            legend=[
                {"mark": "gold", "text": "founders, from step 1"},
                note("Dashed lines: the level each checkpoint expects"),
            ],
        )
    ]


def who_for(middle, level):
    """In words, the kind of blob a checkpoint level suits."""
    times = level / middle
    if times <= 0.95:
        return "for a below-average founder"
    if times <= 1.1:
        return "for a typical founder"
    if times <= 1.45:
        return "for a founder with several trips behind it, or a good child"
    if times <= 2:
        return "for a later generation"
    return "far beyond any founder"


def _level_means(decisions, biome):
    ready = readiness_at(decisions, BIOMES[biome])
    middle, levels = founders.typical(decisions), _levels(decisions, biome)
    found = []
    for index, level in enumerate(levels):
        base_only = min(2, middle / level) if level > 0 else 1
        pulled = ready[index] < base_only - 0.005
        found.append(
            f"Checkpoint {index + 1} expects {level}. "
            f"{pct(founders.share_at_least(decisions, level))} of founder stats "
            f"are at or above that. A typical founder ({one(middle)}) is "
            f"{pct(ready[index])} ready"
            + (", pulled down by hazard stats it does not have yet." if pulled else ".")
        )
    words = [who_for(middle, level) for level in levels]
    found.append(
        f"In words: checkpoint 1 is {words[0]}, checkpoint 2 is {words[1]}, "
        f"checkpoint 3 is {words[2]}."
    )
    return found


def _level_recommend(decisions, biome):
    middle = founders.typical(decisions)

    def at(times):
        return max(1, int(middle * times + 0.5))

    if biome == "w":
        return {
            "text": f"For the Woods: checkpoint 1 at {at(0.9)}, a touch under a "
            "typical founder, so most founders are ready for it. Checkpoint 2 "
            f"at {at(1.3)}, which a founder reaches after a handful of trips or "
            f"one good child. Checkpoint 3 at {at(1.8)}, which needs a later "
            "generation. Lower checkpoint 2's Physical resistance to 3 as "
            "well. A blob gains a hazard stat at 3, so a blob that has just "
            "earned it is exactly ready.",
            "set": {"w1": at(0.9), "w2": at(1.3), "w3": at(1.8), "w2_phys": 3},
        }
    return {
        "text": "For the Desert: start where the Woods end. Checkpoint 1 at "
        f"{at(1.8)}, checkpoint 2 at {at(2.4)}, checkpoint 3 at {at(3.2)}. That "
        "keeps the Desert out of reach for founders and makes it the goal for "
        "blobs that have finished the Woods.",
        "set": {"d1": at(1.8), "d2": at(2.4), "d3": at(3.2)},
    }


# ---- Step 4: what being ready buys ----


def _death_curve(decisions):
    return build(decisions)["expeditions"]["odds"]["death_curve"]


def _ready_fields(_biome):
    return [
        number(
            "k_unready", "Chance of dying for a hopelessly unready blob, %", most=100
        ),
        number(
            "k_ready",
            "Chance of dying for a blob far over the level, %",
            most=100,
            step=0.5,
        ),
        number("k_mid", "Readiness where the chance is halfway, %", most=150),
        number("k_steep", "Steepness: higher is more sudden", most=30),
    ]


def _ready_picture(decisions, _biome):
    curve = _death_curve(decisions)
    engine = ENGINE_CONFIG["expeditions"]["odds"]["death_curve"]
    top = max(0.1, decisions["k_unready"] / 100, engine["y0"]) * 1.1
    ready = readiness_at(decisions, WOODS)
    return [
        chart(
            "Chance of dying at one checkpoint against readiness",
            "Across: how ready the blob is (100% = exactly at the level)",
            "Up: chance of dying at that checkpoint",
            1.5,
            top,
            x_ticks=[0, 0.5, 1, 1.5],
            x_format="pct",
            y_format="pct",
            lines=[
                line(pictures.curve_points(engine, 1.5), "was"),
                line(pictures.curve_points(curve, 1.5)),
            ],
            dots=[
                {
                    "x": min(1.5, share),
                    "y": evaluate(curve, share),
                    "label": f"Typical founder, Woods {index + 1}",
                }
                for index, share in enumerate(ready)
            ],
            legend=[
                YOURS,
                ENGINE,
                note("Circles: where a typical founder sits at each Woods checkpoint"),
            ],
        )
    ]


def _ready_means(decisions, _biome):
    curve, ready = _death_curve(decisions), readiness_at(decisions, WOODS)
    faces = ", ".join(
        f"{pct1(evaluate(curve, share))} at Woods checkpoint {index + 1}"
        for index, share in enumerate(ready)
    )
    return [
        f"A blob exactly at the level dies {pct1(evaluate(curve, 1))} of the time "
        f"at that checkpoint. At 75% ready it dies {pct1(evaluate(curve, 0.75))}, "
        f"at 50% ready {pct1(evaluate(curve, 0.5))}.",
        f"A typical founder faces {faces}.",
        "This roll is only one of two ways to die. Damage is the other, and it "
        "comes in the next step. Tiredness also lowers readiness late in a trip.",
        "The chance also depends on rank and luck: a higher rank and more Luck "
        "both lower it.",
    ]


def midpoint_for(decisions, wanted):
    """The halfway readiness, in %, that makes a blob at the level die `wanted` often."""
    low, high = 5.0, 150.0
    for _ in range(40):
        middle = (low + high) / 2
        curve = _death_curve(with_values(decisions, k_mid=middle))
        if evaluate(curve, 1) > wanted:
            high = middle
        else:
            low = middle
    return int((low + high) / 2 + 0.5)


def _ready_recommend(decisions, _biome):
    middle = midpoint_for(decisions, 0.03)
    return {
        "text": "Aim for a blob exactly at the level to die about 3% of the time "
        "at the survival roll. With your other numbers, that means the halfway "
        f"point at {middle}% readiness. Being ready then feels safe, and going "
        "in at half readiness is a real gamble. Keep a ceiling near 60%: "
        "certain death would make under-ready trips pointless, and a low "
        "ceiling would make readiness not matter.",
        "set": {"k_mid": middle},
    }


FOUNDERS = {
    "id": "founders",
    "nav": "Founders",
    "q": "What does a starting blob look like?",
    "how": "Every world starts with four founders. Each of their four base stats "
    "(Strength, Speed, Health, Stamina) is rolled between a lowest and a "
    "highest number. This is the measuring stick: every later number only "
    "means something next to it.",
    "biome": False,
    "fields": _founder_fields,
    "picture": _founder_picture,
    "means": _founder_means,
    "recommend": _founder_recommend,
}

GROWTH = {
    "id": "growth",
    "nav": "Getting stronger",
    "q": "How fast does a blob get stronger?",
    "how": "Each time a blob gets past a checkpoint, every stat that checkpoint "
    "tests grows. How much depends on the gap between the blob's stat and the "
    "checkpoint's level. A blob well below the level learns a lot. A blob "
    "right at the level learns a medium amount. A blob well above it learns "
    "almost nothing, so easy checkpoints stop being worth farming. The gain "
    "is a share of the level, so the same gap at a harder checkpoint gives "
    "more points.",
    "biome": False,
    "fields": _growth_fields,
    "picture": _growth_picture,
    "means": _growth_means,
    "recommend": _growth_recommend,
}

LEVELS = {
    "id": "levels",
    "nav": "Checkpoint levels",
    "q": "Who is each checkpoint for?",
    "how": "Each checkpoint has a recommended level for the stats it tests. "
    "Readiness is not a setting. It is worked out for each blob at each "
    "checkpoint: its stats divided by those levels, averaged, so the same "
    "checkpoint is easy for one blob and deadly for another. Base stats count "
    "fully. Hazard stats (resistances and Evasion) count half, and a blob "
    "that lacks one scores zero for it. Founders start with no hazard stats.",
    "biome": True,
    "fields": _level_fields,
    "picture": _level_picture,
    "means": _level_means,
    "recommend": _level_recommend,
}

READY = {
    "id": "ready",
    "nav": "What ready buys",
    "q": "How much does being ready protect a blob?",
    "how": "At every checkpoint the game makes one survival roll. The chance of "
    "dying depends on readiness: low when the blob is ready, high when it is "
    "not. Three numbers shape that: the chance for a hopeless blob, the "
    "chance for a blob far over the level, and the readiness where the chance "
    "is halfway between. Steepness sets how sudden the change is.",
    "biome": False,
    "fields": _ready_fields,
    "picture": _ready_picture,
    "means": _ready_means,
    "recommend": _ready_recommend,
}
