"""Step 5: how far one trip gets, and what the player's choice costs."""

from adapters.expeditions import default_config, evaluate
from walk import founders, pictures, trips
from walk.blob_steps import number, readiness_at, select
from walk.decisions import BIOME_NAMES, BIOMES, build, with_values
from walk.pictures import ENGINE, YOURS, chart, heading, line, note
from walk.words import one, pct

WOODS = BIOMES["w"]
ENGINE_SETTINGS = default_config()["expeditions"]
SAFE_TARGET = 0.95
# The numbers the fit may change, and the values it tries for each.
KNOBS = {
    "wd2": ("checkpoint 2 damage", (1, 1.5, 2, 2.5, 3, 4)),
    "w2": ("checkpoint 2 level", (10, 11, 12, 13)),
    "w2_phys": ("checkpoint 2 Physical resistance", (0, 3, 5)),
    "wf3": ("checkpoint 3 fatigue", (2, 3, 4, 6)),
    "wd3": ("checkpoint 3 damage", (1, 2, 3, 4, 5)),
    "w3": ("checkpoint 3 level", (12, 14, 16, 18)),
    "w3_phys": ("checkpoint 3 Physical resistance", (0, 3, 6, 9)),
    "w3_eva": ("checkpoint 3 Evasion", (0, 3, 6)),
}
FIT_TRIPS = 400
CHOICE_NAMES = (
    "Home after checkpoint 1",
    "Home after checkpoint 2",
    "Go for all three",
)


def _fields(biome):
    found = [
        select(
            "play_stop",
            "The player brings the blob home",
            [
                [1, "after checkpoint 1"],
                [2, "after checkpoint 2"],
                [3, "never: go for all three"],
            ],
        ),
        number(
            "tg2",
            "Target: founders who survive pushing on to checkpoint 2, %",
            most=100,
        ),
        number("tg3", "Target: founders who survive going for all three, %", most=100),
    ]
    for kind, word in (("d", "damage"), ("f", "fatigue")):
        found += [
            number(f"{biome}{kind}{index}", f"Checkpoint {index}: {word}", step=0.5)
            for index in (1, 2, 3)
        ]
    return found + [
        number("x_unready", "Damage multiplier for a badly unready blob", step=0.1),
        number(
            "x_ready",
            "Damage multiplier for a blob far over the level",
            step=0.05,
            most=2,
        ),
        number(
            "t_start", "Tiredness starts to hurt at this % of Stamina used", most=99
        ),
        number("t_max", "Readiness lost when Stamina is fully used, %", most=100),
    ]


def _fatigue_totals(decisions, biome):
    """A typical founder's fatigue after each checkpoint, if it got that far."""
    rate = build(decisions)["expeditions"]["biomes"][BIOMES[biome]]["fatigue_rate"]
    total, found = 0, []
    for index in (1, 2, 3):
        total += decisions[f"{biome}f{index}"] * rate
        found.append(total)
    return found


def _choice_rows(decisions, biome):
    found = trips.choices(decisions, BIOMES[biome])
    most = max(0.01, *(choice["strength"] for choice in found))
    rows = []
    for index, choice in enumerate(found):
        picked = decisions["play_stop"] == index + 1
        target = decisions.get(f"tg{index + 1}") if biome == "w" else None
        rows.append(
            {
                "label": CHOICE_NAMES[index] + (" (picked)" if picked else ""),
                "bold": picked,
                "bars": [
                    {
                        "segments": [{"share": choice["home"], "color": "good"}],
                        "mark": target / 100 if target is not None else None,
                    },
                    {
                        "segments": [
                            {"share": choice["strength"] / most, "color": "gold"}
                        ]
                    },
                ],
                "value": f"{pct(choice['home'])} come home, "
                f"+{round(choice['strength'], 2):g} Strength",
            }
        )
    return pictures.bars(
        "Survival and growth for each choice the player can make",
        rows,
        [
            {
                "mark": "good",
                "text": "share of founders who come home alive, 0% to 100%",
            },
            {
                "mark": "gold",
                "text": "average Strength gained per founder sent, longest bar is the most",
            },
            note("White mark: your target for that choice (Woods)"),
        ],
    )


def _checkpoint_rows(decisions, biome):
    found = trips.choices(decisions, BIOMES[biome])[decisions["play_stop"] - 1]
    sent, rows = found["sent"], []
    for index in range(decisions["play_stop"]):
        parts = [
            found[key][index] / sent for key in ("past", "roll", "damage", "turned")
        ]
        never = 1 - found["reach"][index] / sent - parts[3]
        rows.append(
            {
                "label": f"Checkpoint {index + 1}",
                "bars": [
                    {
                        "segments": [
                            {"share": share, "color": color}
                            for share, color in zip(
                                parts, ("good", "roll", "dmg", "turn")
                            )
                        ]
                    }
                ],
                "value": f"{pct(parts[0])} get past",
                "detail": f"{pct(parts[1])} die at the survival roll, "
                f"{pct(parts[2])} die from damage, {pct(parts[3])} turn back too "
                "tired to try"
                + (f", {pct(never)} never got this far." if never > 0.0005 else "."),
            }
        )
    return pictures.bars(
        "What happens to founders at each checkpoint",
        rows,
        [
            {"mark": "good", "text": "got past"},
            {"mark": "roll", "text": "died at the survival roll"},
            {"mark": "dmg", "text": "died from damage"},
            {"mark": "turn", "text": "turned back tired"},
            note(
                "Bar length: share of all founders sent, 0% to 100%. Empty "
                "space: never reached it."
            ),
        ],
    )


def _picture(decisions, biome):
    settings = build(decisions)["expeditions"]
    damage, hurt = settings["damage"]["curve"], settings["fatigue"]["hurt_curve"]
    damage_was = ENGINE_SETTINGS["damage"]["curve"]
    hurt_was = ENGINE_SETTINGS["fatigue"]["hurt_curve"]
    ready = readiness_at(decisions, BIOMES[biome])
    stamina = founders.typical(decisions)
    top = max(decisions["x_unready"], damage_was["y0"], 1) * 1.1
    lost = max(decisions["t_max"] / 100, hurt_was["y1"], 0.1) * 1.15
    tired_dots = []
    for index, total in enumerate(_fatigue_totals(decisions, biome)):
        share = min(1, total / stamina)
        tired_dots.append(
            {
                "x": share,
                "y": evaluate(hurt, share),
                "label": f"After checkpoint {index + 1}",
            }
        )
    return [
        heading("The player's choice: risk against reward"),
        _choice_rows(decisions, biome),
        heading("1. Damage depends on how ready the blob is"),
        chart(
            "Damage multiplier against readiness",
            "Across: how ready the blob is (100% = exactly at the level)",
            "Up: damage, as a multiple of the listed amount",
            2,
            top,
            x_ticks=[0, 0.5, 1, 1.5, 2],
            x_format="pct",
            y_format="times",
            lines=[
                line(pictures.curve_points(damage_was, 2), "was"),
                line(pictures.curve_points(damage, 2)),
            ],
            dots=[
                {
                    "x": min(2, share),
                    "y": evaluate(damage, share),
                    "label": f"Typical founder, checkpoint {index + 1}",
                }
                for index, share in enumerate(ready)
            ],
            legend=[
                YOURS,
                ENGINE,
                note("The damage you type for a checkpoint is multiplied by this."),
            ],
        ),
        heading("2. Tiredness depends on how much Stamina is used up"),
        chart(
            "Readiness lost against share of Stamina used",
            "Across: fatigue as a share of the blob's Stamina",
            "Up: share of readiness lost to tiredness",
            1,
            lost,
            x_ticks=[0, 0.25, 0.5, 0.75, 1],
            x_format="pct",
            y_format="pct",
            lines=[
                line(pictures.curve_points(hurt_was, 1), "was"),
                line(pictures.curve_points(hurt, 1)),
            ],
            dots=tired_dots,
            legend=[
                YOURS,
                ENGINE,
                note(
                    "Circles: a typical founder's fatigue after each checkpoint, "
                    "if it got that far. At 100% it has already turned back."
                ),
            ],
        ),
        heading(
            "3. What happens to founders, checkpoint by checkpoint, with the "
            "choice you picked"
        ),
        _checkpoint_rows(decisions, biome),
    ]


def _means(decisions, biome):
    homes = [choice["home"] for choice in trips.choices(decisions, BIOMES[biome])]
    stop = decisions["play_stop"]
    pick = (
        "goes for all three checkpoints"
        if stop == 3
        else f"comes home after checkpoint {stop}"
    )
    middle = founders.typical(decisions)
    curve = build(decisions)["expeditions"]["damage"]["curve"]
    ready = readiness_at(decisions, BIOMES[biome])
    hits = ", then ".join(
        one(decisions[f"{biome}d{index + 1}"] * evaluate(curve, ready[index]))
        for index in range(3)
    )
    totals = _fatigue_totals(decisions, biome)
    stops = next((index + 1 for index in (1, 2) if totals[index] >= middle), None)
    return [
        f"With the choice you picked (the player {pick}), {pct(homes[stop - 1])} "
        f"of founders come home alive from the {BIOME_NAMES[biome]}.",
        f"The push-your-luck spread: {pct(homes[0])} come home if the player "
        f"stops after checkpoint 1, {pct(homes[1])} after checkpoint 2, and "
        f"{pct(homes[2])} if they go for all three. The drop between those "
        "numbers is the price of greed, and it is the main thing this step tunes.",
        f"A typical founder has about {one(middle)} Health. It takes roughly "
        f"{hits} damage at the three checkpoints, and heals only a little "
        "between them.",
        f"It has about {one(middle)} Stamina. Fatigue adds up to "
        f"{', then '.join(one(total) for total in totals)}. "
        + (
            f"So it turns back before checkpoint {stops}."
            if stops
            else "So tiredness never stops it."
        ),
        "Damage is not a fixed number. A blob at the level takes "
        f"{one(evaluate(curve, 1))} times the listed damage, a blob at half the "
        f"level {one(evaluate(curve, 0.5))} times, and a blob at one and a half "
        f"times the level {one(evaluate(curve, 1.5))} times.",
        "Turning back tired is a safe ending. If too many die, lower damage. If "
        "too many clear everything, raise fatigue or the levels in step 3.",
    ]


def _homes(decisions, times=FIT_TRIPS):
    return [choice["home"] for choice in trips.choices(decisions, WOODS, times)]


def _miss(homes, targets):
    """How far the three survival shares are from the targets. 0 is a hit."""
    safe = min(0, homes[0] - targets[0]) ** 2
    return safe + sum((homes[index] - targets[index]) ** 2 for index in (1, 2))


def fit(decisions):
    """The closest fit to the targets found by changing one number at a time.

    Tries each value of each knob in turn and keeps a change only when it
    brings the three survival shares closer to the targets. Two passes. Every
    try runs the same founders with the same luck, so a change is never kept
    just because of chance.
    """
    targets = (SAFE_TARGET, decisions["tg2"] / 100, decisions["tg3"] / 100)
    best, least = dict(decisions), _miss(_homes(decisions), targets)
    for _ in range(2):
        for key, (_, values) in KNOBS.items():
            for value in values:
                if best[key] == value:
                    continue
                trial = with_values(best, **{key: value})
                miss = _miss(_homes(trial), targets)
                if miss < least - 0.0005:
                    best, least = trial, miss
    return {key: best[key] for key in KNOBS if best[key] != decisions[key]}


def _recommend(decisions, biome):
    if biome != "w":
        return {
            "text": "Settle the Woods first. The Desert is for blobs that have "
            "finished the Woods, so its damage only makes sense once you know "
            "how strong those blobs are. Until then keep the engine's numbers.",
            "set": {},
        }
    now = _homes(decisions, trips.TRIPS)
    wanted = (decisions["tg2"] / 100, decisions["tg3"] / 100)
    shares = f"{pct(now[0])}, {pct(now[1])} and {pct(now[2])}"
    if (
        now[0] >= SAFE_TARGET - 0.03
        and abs(now[1] - wanted[0]) < 0.04
        and abs(now[2] - wanted[1]) < 0.05
    ):
        return {
            "text": f"Your numbers already hit the targets: {shares} of founders "
            "come home after checkpoint 1, after pushing to checkpoint 2 and "
            "going for all three. Leave them.",
            "set": {},
        }
    changes = fit(decisions)
    fitted = with_values(decisions, **changes)
    after = trips.choices(fitted, WOODS)
    parts = "; ".join(
        f"{KNOBS[key][0]} from {decisions[key]:g} to {value:g}"
        for key, value in changes.items()
    )
    cleared = after[2]["past"][2] / after[2]["sent"]
    return {
        "text": "Your targets for founders in the Woods are about "
        f"{pct(SAFE_TARGET)} home on the safe choice, {decisions['tg2']:g}% "
        f"pushing on to checkpoint 2 and {decisions['tg3']:g}% going for all "
        f"three. Today they are {shares}. Trying each checkpoint 2 and 3 number "
        "one at a time, the closest fit is: "
        f"{parts or 'no change'}. That gives about "
        f"{pct(after[0]['home'])}, {pct(after[1]['home'])} and "
        f"{pct(after[2]['home'])}. "
        + (
            "Be aware that almost no founder actually clears checkpoint 3 here. "
            "Those who survive going for all three mostly do it by turning "
            "back tired. For founders to have a real shot at checkpoint 3, its "
            "level has to come down a lot in step 3. "
            if cleared < 0.02
            else f"{pct(cleared)} of founders actually clear checkpoint 3. "
        )
        + "Some of these numbers belong to step 3, so that step will be marked "
        "to look at again. This is one fit of several that would work, so "
        "treat it as a starting point: to keep the levels high and soften the "
        "dying curve instead, use step 4.",
        "set": changes,
    }


TRIP = {
    "id": "trip",
    "nav": "How far a trip goes",
    "q": "How far should one trip get?",
    "how": "After each checkpoint the blob pauses and the player picks: keep "
    "going or come home. Going further risks more and grows more. Two things "
    "wear the blob down, and neither is a fixed number. Damage comes off "
    "Health at every checkpoint: the listed amount multiplied by a factor "
    "that depends on readiness, so an unready blob is hurt much more, and it "
    "dies if Health runs out. Fatigue builds toward Stamina: as more is used, "
    "tiredness lowers readiness, and a blob that would run out of Stamina "
    "turns back by itself. Pick a choice below to see the game from that "
    "player's side. The engine does not pause for the player yet, so this "
    "page applies the choice itself on top of the engine's rules.",
    "biome": True,
    "fields": _fields,
    "picture": _picture,
    "means": _means,
    "recommend": _recommend,
}
