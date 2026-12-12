"""The Expeditions (engine) tab: the real expedition rules, tuned by config.

Everything here runs the engine's own functions through adapters/. Change a
number or a curve shape in the config, and every chart shows what the real
rules do with it. The engine's defaults are the starting point, and Compare
shows what a change does against a pinned config.
"""

import copy
import json

import altair as alt
import pandas as pd
import streamlit as st

from adapters import expeditions as trips
from adapters.expeditions import RANKS, SHAPES, evaluate
from lab import compare as comparing

# The curves in config.expeditions, where they live, and what x means.
CURVES = {
    "Death": (("odds", "death_curve"), "readiness after rank and fatigue", 0, 2),
    "Rank and death": (
        ("odds", "rank_death_curve"),
        "rank (0 Rookie, 6 Grandmaster)",
        0,
        6,
    ),
    "Rank relief": (
        ("odds", "rank_relief_curve"),
        "rank (0 Rookie, 6 Grandmaster)",
        0,
        6,
    ),
    "Wild mate": (("odds", "wild_mate_curve"), "readiness", 0, 2),
    "Fatigue hurts": (("fatigue", "hurt_curve"), "fatigue / Stamina", 0, 1),
    "Damage": (("damage", "curve"), "readiness after rank and fatigue", 0, 2),
    "Evasion dodge": (("damage", "evasion_curve"), "Evasion / recommended", 0, 2),
    "Travel time": (("travel", "speed_curve"), "Speed", 0, 40),
    "Growth": (("growth", "curve"), "stat / recommended", 0, 2),
    "Breakthrough": (("breakthrough", "curve"), "readiness", 0, 2),
    "Breakthrough and rank": (("breakthrough", "rank_curve"), "rank", 0, 6),
}
# The numbers each curve shape reads.
SHAPE_PARAMS = {
    "linear": ("x0", "y0", "x1", "y1"),
    "logistic": ("y0", "y1", "midpoint", "steepness"),
    "exponential": ("y0", "y1", "rate"),
}
RESULT_ORDER = ["died", "breakthrough", "wild_mate", "grew"]
# One colour per result and trip ending, the same in every chart.
COLOURS = {
    "died": "#d9534f",
    "breakthrough": "#8e6bd8",
    "wild_mate": "#e0a030",
    "grew": "#4caf6a",
    "turned_back": "#7a8a99",
    "came_home": "#2e8bc0",
    "went_on": "#b9c4cc",
}
WORDS = {
    "died": "died",
    "breakthrough": "breakthrough",
    "wild_mate": "wild mate",
    "grew": "grew",
    "turned_back": "turned back",
    "came_home": "came home",
    "went_on": "went on",
}


def _words(name):
    """A config or result name as words: whispering_woods → Whispering woods."""
    return WORDS.get(name, name.replace("_", " ").capitalize())


def _colour(names, title=None):
    """An Altair colour channel using the shared colour for each name."""
    shown = [_words(name) for name in names]
    return alt.Color(
        "label:N",
        title=title,
        sort=shown,
        scale=alt.Scale(domain=shown, range=[COLOURS[name] for name in names]),
    )


def _state():
    """The config being edited and the pinned one, kept between clicks."""
    if "engine_config" not in st.session_state:
        st.session_state.engine_config = trips.default_config()
        st.session_state.engine_baseline = trips.default_config()
        st.session_state.engine_baseline_label = "the engine's defaults"
        st.session_state.engine_version = 0
    return st.session_state.engine_config


def _key(name):
    """A widget key for the config editors. A new config gets new widgets, so
    they show its values instead of the ones typed before."""
    return f"engine-v{st.session_state.engine_version}-{name}"


def _replace_config(config):
    """Start editing a new config, and redraw the editors with its values."""
    st.session_state.engine_config = config
    st.session_state.engine_version += 1
    st.rerun()


def _curve_at(config, path):
    """The curve dict at a path inside config.expeditions."""
    group, key = path
    return config["expeditions"][group][key]


def blob_controls(config):
    """The blob sent on the trips, in a box that shows a one-line summary."""
    preset = st.session_state.get("engine-preset", list(trips.PRESETS)[0])
    with st.expander(f"Blob: {preset}", expanded=False):
        preset = st.selectbox("Start from", list(trips.PRESETS), key="engine-preset")
        settings = trips.PRESETS[preset]
        columns = st.columns(4)
        values = {}
        for column, stat in zip(columns, ("strength", "speed", "health", "stamina")):
            values[stat] = column.number_input(
                stat.capitalize(),
                min_value=0.0,
                value=float(settings.get(stat, 10)),
                key=f"engine-{preset}-{stat}",
            )
        columns = st.columns(4)
        ranks = list(RANKS)
        values["rank"] = columns[0].selectbox(
            "Rank",
            ranks,
            index=ranks.index(settings.get("rank", "rookie")),
            format_func=_words,
            key=f"engine-{preset}-rank",
        )
        values["luck"] = columns[1].slider(
            "Luck", 0, 10, 0, key=f"engine-{preset}-luck"
        )
        values["talent"] = columns[2].slider(
            "Talent", 0, 10, 0, key=f"engine-{preset}-talent"
        )
        values["love_level"] = columns[3].selectbox(
            "Love",
            trips.love_levels(config),
            format_func=_words,
            key=f"engine-{preset}-love",
        )
        values["life_stage"] = settings.get("life_stage", "adult")
        values["evolved"] = settings.get("evolved", {})
        if values["evolved"]:
            st.caption(
                "Evolved stats: "
                + ", ".join(f"{_words(k)} {v}" for k, v in values["evolved"].items())
            )
        if values["life_stage"] == "child":
            st.caption(
                "A child's gains here go straight onto its stats. The engine scales "
                "them by age, so checkpoints 2 and 3 are only approximate."
            )
    blob = trips.make_blob(**values)
    stats = blob["stats_now"]
    st.caption(
        f"Strength {stats['strength']:g} · Speed {stats['speed']:g} · Health "
        f"{stats['health']:g} · Stamina {stats['stamina']:g} · {_words(blob['rank'])} "
        f"· luck {values['luck']} · talent {values['talent']} · "
        f"{_words(values['love_level'])}"
    )
    return blob


def _curve_chart(curve, title, x_label, bounds, mark=None):
    """A curve drawn across the range its input usually takes.

    `mark` draws a dashed line where today's blob sits on it.
    """
    low, high = bounds
    if mark is not None:
        low, high = min(low, mark), max(high, mark)
    xs = [low + (high - low) * i / 100 for i in range(101)]
    data = pd.DataFrame({"x": xs, "y": [evaluate(curve, x) for x in xs]})
    chart = (
        alt.Chart(data)
        .mark_line()
        .encode(x=alt.X("x", title=x_label), y=alt.Y("y", title=title))
    )
    if mark is not None:
        chart += (
            alt.Chart(pd.DataFrame({"x": [mark]}))
            .mark_rule(color="#d9534f", strokeDash=[4, 4])
            .encode(x="x")
        )
    st.altair_chart(chart.properties(height=180), width="stretch")


def curve_editor(config):
    """Pick a curve, change its shape or numbers, and see it drawn."""
    st.caption("Changes apply at once, to every tab below.")
    name = st.selectbox("Curve", list(CURVES), key="engine-curve")
    path, x_label, low, high = CURVES[name]
    curve = _curve_at(config, path)
    shapes = list(SHAPES)
    shape = st.selectbox(
        "Shape", shapes, index=shapes.index(curve["shape"]), key=_key(f"shape-{name}")
    )
    fresh = {"shape": shape}
    columns = st.columns(len(SHAPE_PARAMS[shape]))
    for column, param in zip(columns, SHAPE_PARAMS[shape]):
        fresh[param] = column.number_input(
            param,
            value=float(curve.get(param, 0.0)),
            format="%.4f",
            key=_key(f"{name}-{shape}-{param}"),
        )
    if any(fresh[param] != curve.get(param) for param in SHAPE_PARAMS[shape]) or (
        shape != curve["shape"]
    ):
        group, key = path
        config["expeditions"][group][key] = fresh
    _curve_chart(fresh, name, x_label, (low, high))


def _refuse_constant(name):
    """json.loads calls this for NaN and Infinity, which the rules cannot use."""
    raise ValueError(f"{name} is not allowed")


def config_editor(config):
    """Every number in config.expeditions as JSON, for anything the curve editor
    does not cover."""
    # No key: the box refills whenever the config changes, so it never
    # shows numbers older than the curve editor's.
    text = st.text_area(
        "config.expeditions as JSON",
        json.dumps(config["expeditions"], indent=2),
        height=300,
    )
    if st.button("Use this JSON", key="engine-json-apply"):
        try:
            edited = json.loads(text, parse_constant=_refuse_constant)
        except ValueError as error:
            st.error(f"Not valid JSON: {error}")
        else:
            fresh = copy.deepcopy(config)
            fresh["expeditions"] = edited
            problem = trips.check_config(fresh)
            if problem:
                st.error(f"The rules cannot run with this config: {problem}")
            else:
                _replace_config(fresh)
    st.download_button(
        "Download this config",
        json.dumps(config["expeditions"], indent=2),
        file_name="expeditions-config.json",
        key="engine-download",
    )


def _bars(rows, names, y_title, x="label:N"):
    """Bars in the shared colours. `rows` has label and share columns."""
    data = pd.DataFrame(rows)
    return (
        alt.Chart(data)
        .mark_bar()
        .encode(
            x=alt.X(
                x,
                sort=[_words(n) for n in names],
                title=None,
                axis=alt.Axis(labelAngle=0),
            ),
            y=alt.Y("share", axis=alt.Axis(format="%"), title=y_title),
            color=_colour(names),
            tooltip=["label", alt.Tooltip("share", format=".1%")],
        )
    )


def _step(number, title, explain):
    """A numbered step card."""
    box = st.container(border=True)
    box.markdown(f"**{number}. {title}**")
    box.caption(explain)
    return box


def checkpoint_section(blob, biome, config, seed):
    """One checkpoint as ordered steps: the measures, the odds, the roll, the result."""
    columns = st.columns(3)
    number = columns[0].radio(
        "Checkpoint", [1, 2, 3], horizontal=True, key="engine-number"
    )
    stats = blob["stats_now"]
    blob = copy.deepcopy(blob)
    blob["fatigue"] = columns[1].slider(
        "Fatigue on arrival", 0.0, float(stats["stamina"]), 0.0, key="engine-fatigue"
    )
    blob["health_now"] = columns[2].slider(
        "Health on arrival",
        0.1,
        float(max(stats["health"], 0.1)),
        float(max(stats["health"], 0.1)),
        key="engine-health",
    )
    st.caption(
        "A blob arriving with the fatigue and health above. On a real trip they "
        "come from the stretches before; Many trips runs those."
    )
    shown = trips.explain_checkpoint(blob, biome, number, config, seed)
    odds = config["expeditions"]["odds"]
    with _step(
        1,
        f"Readiness: {shown['readiness']:.2f}",
        "Each tested stat over its recommended level, capped, averaged; a hazard "
        "counts half. 1.00 means the blob exactly meets the checkpoint.",
    ):
        st.markdown(
            "Recommended: "
            + ", ".join(
                f"{_words(k)} {v} (has {stats.get(k, 0):g})"
                for k, v in shown["checkpoint"]["recommended"].items()
            )
        )
    with _step(
        2,
        f"Rank: {shown['readiness']:.2f} → {shown['after_rank']:.2f}",
        "Rank makes up part of a shortfall (rank relief). It does nothing for a "
        "blob already at or above 1.00.",
    ):
        _curve_chart(
            odds["rank_relief_curve"],
            "relief",
            "rank (0 Rookie, 6 Grandmaster)",
            (0, 6),
            shown["rank_position"],
        )
    with _step(
        3,
        f"Fatigue: {shown['after_rank']:.2f} → {shown['effective']:.2f}",
        f"Fatigue is {shown['fatigue_share']:.0%} of Stamina, so the blob is "
        f"{shown['tiredness']:.0%} worse. Only dying and damage use this lowered "
        "readiness.",
    ):
        _curve_chart(
            config["expeditions"]["fatigue"]["hurt_curve"],
            "how much worse",
            "fatigue / Stamina",
            (0, 1),
            shown["fatigue_share"],
        )
    death = shown["odds"]["died"]
    with _step(
        4,
        f"Death: {death:.1%}",
        f"Death curve at {shown['effective']:.2f} gives {shown['death_base']:.1%}, "
        f"times {shown['rank_death']:.2f} for rank, times "
        f"{1 - shown['luck_push']:.2f} for luck and love.",
    ):
        _curve_chart(
            odds["death_curve"],
            "death",
            "readiness after rank and fatigue",
            (0, 2),
            shown["effective"],
        )
    with _step(
        5,
        "The four chances",
        "What is left after death is shared out: breakthrough and wild mate from "
        "their own curves, scaled down by fatigue and up by luck; grew takes the rest.",
    ):
        st.altair_chart(
            _bars(
                [
                    {"label": _words(name), "share": shown["odds"][name]}
                    for name in RESULT_ORDER
                ],
                RESULT_ORDER,
                "chance",
            ).properties(height=200),
            width="stretch",
        )
    first = shown["rolls"][0].result if shown["rolls"] else None
    with _step(
        6,
        f"The roll: {_words(shown['result'])}",
        f"One draw of {first:.3f}, checked against the chances in the order died, "
        "breakthrough, wild mate, grew. Damage that takes the last of the health "
        "also kills.",
    ):
        st.markdown(f"Damage {shown['damage']:.2f} of {blob['health_now']:.2f} health.")
    with _step(
        7,
        "Gains",
        "Growth for each tested stat the blob has, any new evolved stat, and a rank "
        "up on a breakthrough.",
    ):
        if shown["gains"]:
            st.markdown(
                ", ".join(f"{_words(k)} +{v:.2f}" for k, v in shown["gains"].items())
                + f" · rank {_words(shown['rank'])}"
            )
        else:
            st.markdown("Nothing.")
    labels = (
        ["the roll", "damage: evasion", "damage: spread"]
        + [f"growth: {_words(k)}" for k in trips.growth_draws(shown["checkpoint"])]
        + [f"new stat: {_words(k)}" for k in trips.EVOLVED_STATS]
    )
    rolls = pd.DataFrame(
        [
            {
                "roll": index,
                "used for": labels[index - 1] if index <= len(labels) else "",
                "result": roll.result,
            }
            for index, roll in enumerate(shown["rolls"], start=1)
        ]
    )
    with st.expander(f"Every roll ({len(rolls)})"):
        st.dataframe(rolls, hide_index=True)


def _funnel_chart(summary):
    """Of all trips: what happened at each checkpoint, stacked."""
    names = ["died", "turned_back", "wild_mate", "came_home", "went_on"]
    rows = [
        {
            "checkpoint": line["checkpoint"],
            "label": _words(name),
            "share": line["next"][name],
        }
        for line in summary["checkpoints"]
        for name in names
    ]
    st.altair_chart(
        alt.Chart(pd.DataFrame(rows))
        .mark_bar()
        .encode(
            x=alt.X("checkpoint:O", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("share", axis=alt.Axis(format="%"), title="share of all trips"),
            color=_colour(names, "then"),
            order=alt.Order("order:Q"),
            tooltip=["checkpoint", "label", alt.Tooltip("share", format=".1%")],
        )
        .transform_calculate(
            order=f"indexof({[_words(n) for n in names]}, datum.label)"
        ),
        width="stretch",
    )


def _results_chart(summary):
    """The result mix at each checkpoint, among the blobs that reached it."""
    rows = [
        {"checkpoint": line["checkpoint"], "label": _words(result), "share": share}
        for line in summary["checkpoints"]
        if line["reached"]
        for result, share in line["results"].items()
    ]
    st.altair_chart(
        alt.Chart(pd.DataFrame(rows))
        .mark_bar()
        .encode(
            x=alt.X("checkpoint:O", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("share", axis=alt.Axis(format="%"), title="share of arrivals"),
            color=_colour(RESULT_ORDER, "result"),
            tooltip=["checkpoint", "label", alt.Tooltip("share", format=".1%")],
        ),
        width="stretch",
    )


def _hours_chart(results):
    """How long whole trips take, in game hours."""
    data = pd.DataFrame({"hours": [trip["seconds"] / 3600 for trip in results]})
    st.altair_chart(
        alt.Chart(data)
        .mark_bar()
        .encode(
            x=alt.X("hours", bin=alt.Bin(maxbins=30), title="trip length (game hours)"),
            y=alt.Y("count()", title="trips"),
        ),
        width="stretch",
    )


def _outcome_tiles(summary, before=None):
    """One tile per way a trip can end, with the change if there is a before."""
    columns = st.columns(len(summary["outcomes"]))
    for column, (name, share) in zip(columns, summary["outcomes"].items()):
        delta = None
        if before is not None:
            delta = f"{(share - before['outcomes'][name]) * 100:+.1f} pts"
        column.metric(
            _words(name),
            f"{share:.1%}",
            delta=delta,
            delta_color="inverse" if name == "died" else "normal",
        )


def trips_section(blob, biome, config, seed, times):
    """Many trips with the real rules, as charts."""
    results = trips.run_trips(blob, biome, config, seed, times)
    summary = trips.summarize(results)
    st.caption(f"{times} trips, using the sidebar's seed and number of runs.")
    _outcome_tiles(summary)
    columns = st.columns(2)
    columns[0].metric("Average trip (game hours)", f"{summary['average_hours']:.1f}")
    columns[1].metric(
        "Stamina gained per trip", f"{summary['average_stamina_gain']:.2f}"
    )
    st.caption(
        "Growth per trip: "
        + (
            ", ".join(
                f"{_words(k)} {v:.2f}" for k, v in summary["average_gains"].items()
            )
            or "none"
        )
    )
    if summary["new_stat_share"]:
        st.caption(
            "New evolved stats: "
            + ", ".join(
                f"{_words(k)} in {v:.0%} of trips"
                for k, v in summary["new_stat_share"].items()
            )
        )
    st.markdown("**What happens at each checkpoint** (share of all trips)")
    _funnel_chart(summary)
    st.markdown("**The roll at each checkpoint** (share of blobs that got there)")
    _results_chart(summary)
    arrivals = pd.DataFrame(
        [
            {
                "checkpoint": line["checkpoint"],
                "reached": f"{line['reached']:.0%}",
                "health": f"{line['health']:.1f}" if line["reached"] else "no arrivals",
                "fatigue": f"{line['fatigue']:.1f}" if line["reached"] else "",
            }
            for line in summary["checkpoints"]
        ]
    )
    st.markdown("**Health and fatigue on arrival** (average)")
    st.dataframe(arrivals, hide_index=True)
    st.markdown("**Trip length**")
    _hours_chart(results)


def _before_after_chart(before, after):
    """Each way a trip can end, before and after, side by side."""
    long = pd.DataFrame(
        [
            {
                "outcome": _words(name),
                "version": version,
                "share": data["outcomes"][name],
            }
            for name in trips.TRIP_OUTCOMES
            for version, data in (("before", before), ("after", after))
        ]
    )
    st.altair_chart(
        alt.Chart(long)
        .mark_bar()
        .encode(
            x=alt.X("outcome", title=None, axis=alt.Axis(labelAngle=0)),
            xOffset=alt.XOffset("version", sort=["before", "after"]),
            y=alt.Y("share", axis=alt.Axis(format="%"), title="share of trips"),
            color=alt.Color("version", sort=["before", "after"]),
            tooltip=["version", "outcome", alt.Tooltip("share", format=".1%")],
        ),
        width="stretch",
    )


def _baseline_controls(config):
    """Pin the config, or go back to the engine's defaults. Returns the baseline."""
    left, right = st.columns(2)
    if left.button("Pin this config as the baseline", key="engine-pin"):
        st.session_state.engine_baseline = copy.deepcopy(config)
        st.session_state.engine_baseline_label = "the config you pinned"
    if right.button("Reset the baseline to the engine's defaults", key="engine-unpin"):
        st.session_state.engine_baseline = trips.default_config()
        st.session_state.engine_baseline_label = "the engine's defaults"
    st.caption(
        f"Comparing against {st.session_state.engine_baseline_label}. Both run with "
        "the same seed, and each checkpoint gets its own rolls, so a change at one "
        "checkpoint does not reshuffle the others."
    )
    return st.session_state.engine_baseline


def _compare_results(before, after):
    """The biggest change in a sentence, then tiles, bars and the full table."""
    rows = trips.compare(before, after)
    biggest = rows[0]
    st.markdown(
        f"**Biggest change:** {biggest[0]} went from {biggest[1]:.1%} to "
        f"{biggest[2]:.1%} ({biggest[3] * 100:+.1f} points)."
    )
    _outcome_tiles(after, before)
    _before_after_chart(before, after)
    table = pd.DataFrame(rows, columns=["what", "before", "after", "change"])
    st.dataframe(
        table.style.format(
            {"before": "{:.1%}", "after": "{:.1%}", "change": "{:+.1%}"}
        ),
        hide_index=True,
    )


def compare_section(blob, biome, config, seed, times):
    """This config against the pinned one, with the same seed."""
    baseline = _baseline_controls(config)
    changes = comparing.differences(baseline["expeditions"], config["expeditions"])
    if not changes:
        st.info(
            "Nothing changed yet. Open **Tune the config** above and change a curve."
        )
        return
    if biome not in trips.biomes(baseline):
        st.info(f"The baseline has no {_words(biome)}, so there is nothing to compare.")
        return
    st.markdown("**What changed**")
    for where, old, new in changes:
        st.markdown(f"- `{where}`: {old} → {new}")
    before = trips.summarize(trips.run_trips(blob, biome, baseline, seed, times))
    after = trips.summarize(trips.run_trips(blob, biome, config, seed, times))
    _compare_results(before, after)


def expedition_tab(seed, times):
    """Lay out the tab."""
    config = _state()
    st.markdown(
        "Runs the engine's real expedition rules (`evolution-engine/expeditions/`) "
        "with the config below. Start from the engine's defaults, change a curve, "
        "and see what the real game would do. Uses the sidebar's **Seed** and "
        "**How many runs** only."
    )
    biome = st.selectbox(
        "Biome", trips.biomes(config), format_func=_words, key="engine-biome"
    )
    blob = blob_controls(config)
    with st.expander("Tune the config", expanded=False):
        if st.button("Reset to the engine's defaults", key="engine-reset"):
            _replace_config(trips.default_config())
        curve_editor(config)
        config_editor(config)
    one, many, versus = st.tabs(["One checkpoint", "Many trips", "Compare"])
    with one:
        checkpoint_section(blob, biome, config, seed)
    with many:
        trips_section(blob, biome, config, seed, times)
    with versus:
        compare_section(blob, biome, config, seed, times)
