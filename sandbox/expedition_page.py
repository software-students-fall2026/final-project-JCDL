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
    """The sidebar-like controls for the blob sent on the trips."""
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
        key=f"engine-{preset}-rank",
    )
    values["luck"] = columns[1].slider("Luck", 0, 10, 0, key=f"engine-{preset}-luck")
    values["talent"] = columns[2].slider(
        "Talent", 0, 10, 0, key=f"engine-{preset}-talent"
    )
    levels = trips.love_levels(config)
    values["love_level"] = columns[3].selectbox(
        "Love", levels, key=f"engine-{preset}-love"
    )
    values["life_stage"] = settings.get("life_stage", "adult")
    values["evolved"] = settings.get("evolved", {})
    if values["evolved"]:
        st.caption(
            "Evolved stats: "
            + ", ".join(f"{k} {v}" for k, v in values["evolved"].items())
        )
    return trips.make_blob(**values)


def _curve_chart(curve, name, x_label, bounds):
    """A curve drawn across the range its input usually takes."""
    low, high = bounds
    xs = [low + (high - low) * i / 100 for i in range(101)]
    data = pd.DataFrame({"x": xs, "y": [evaluate(curve, x) for x in xs]})
    st.altair_chart(
        alt.Chart(data)
        .mark_line()
        .encode(x=alt.X("x", title=x_label), y=alt.Y("y", title=name)),
        width="stretch",
    )


def curve_editor(config):
    """Pick a curve, change its shape or numbers, and see it drawn."""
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
    group, key = path
    config["expeditions"][group][key] = fresh
    _curve_chart(fresh, name, x_label, (low, high))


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
            edited = json.loads(text)
        except json.JSONDecodeError as error:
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


def _odds_chart(odds):
    """The four chances at a checkpoint as bars."""
    data = pd.DataFrame({"result": list(odds), "chance": list(odds.values())})
    st.altair_chart(
        alt.Chart(data)
        .mark_bar()
        .encode(
            x=alt.X("result", sort=RESULT_ORDER, title=None),
            y=alt.Y("chance", axis=alt.Axis(format="%")),
            tooltip=["result", alt.Tooltip("chance", format=".1%")],
        ),
        width="stretch",
    )


def checkpoint_section(blob, biome, config, seed):
    """One checkpoint written out: the measures, the odds, each roll, the result."""
    number = st.radio("Checkpoint", [1, 2, 3], horizontal=True, key="engine-number")
    shown = trips.explain_checkpoint(blob, biome, number, config, seed)
    st.markdown(
        "**Recommended:** "
        + ", ".join(f"{k} {v}" for k, v in shown["checkpoint"]["recommended"].items())
    )
    columns = st.columns(3)
    columns[0].metric("Readiness", f"{shown['readiness']:.2f}")
    columns[1].metric("Tiredness", f"{shown['tiredness']:.2f}")
    columns[2].metric("Luck push", f"{shown['luck_push']:.3f}")
    _odds_chart(shown["odds"])
    st.markdown(
        f"**Result:** {shown['result']} · damage {shown['damage']:.2f} · "
        f"rank {shown['rank']}"
    )
    if shown["gains"]:
        st.markdown(
            "**Gains:** "
            + ", ".join(f"{k} +{v:.2f}" for k, v in shown["gains"].items())
        )
    rolls = pd.DataFrame(
        [
            {"roll": index, "method": roll.method, "result": roll.result}
            for index, roll in enumerate(shown["rolls"], start=1)
        ]
    )
    with st.expander(f"Every roll ({len(rolls)})"):
        st.dataframe(rolls, hide_index=True)


def _funnel_chart(summary):
    """How many trips reach each checkpoint, and how many die there."""
    rows = []
    for line in summary["checkpoints"]:
        rows.append(
            {
                "checkpoint": line["checkpoint"],
                "what": "reached",
                "share": line["reached"],
            }
        )
        rows.append(
            {
                "checkpoint": line["checkpoint"],
                "what": "died here",
                "share": line["died"],
            }
        )
    st.altair_chart(
        alt.Chart(pd.DataFrame(rows))
        .mark_bar()
        .encode(
            x=alt.X("checkpoint:O"),
            xOffset="what",
            y=alt.Y("share", axis=alt.Axis(format="%"), title="share of trips"),
            color="what",
            tooltip=["checkpoint", "what", alt.Tooltip("share", format=".1%")],
        ),
        width="stretch",
    )


def _results_chart(summary):
    """The result mix at each checkpoint, among the blobs that reached it."""
    rows = [
        {"checkpoint": line["checkpoint"], "result": result, "share": share}
        for line in summary["checkpoints"]
        if line["reached"]
        for result, share in line["results"].items()
    ]
    st.altair_chart(
        alt.Chart(pd.DataFrame(rows))
        .mark_bar()
        .encode(
            x=alt.X("checkpoint:O"),
            y=alt.Y("share", axis=alt.Axis(format="%"), title="share of arrivals"),
            color=alt.Color("result", sort=RESULT_ORDER),
            order=alt.Order("result"),
            tooltip=["checkpoint", "result", alt.Tooltip("share", format=".1%")],
        ),
        width="stretch",
    )


def _hours_chart(results):
    """How long whole trips take, in game hours."""
    data = pd.DataFrame({"hours": [trip["seconds"] / 3600 for trip in results]})
    st.altair_chart(
        alt.Chart(data)
        .mark_bar()
        .encode(x=alt.X("hours", bin=alt.Bin(maxbins=30)), y="count()"),
        width="stretch",
    )


def trips_section(blob, biome, config, seed, times):
    """Many trips with the real rules, as charts."""
    results = trips.run_trips(blob, biome, config, seed, times)
    summary = trips.summarize(results)
    columns = st.columns(len(summary["outcomes"]))
    for column, (name, share) in zip(columns, summary["outcomes"].items()):
        column.metric(name.replace("_", " "), f"{share:.1%}")
    st.caption(
        f"Average trip {summary['average_hours']:.1f} game hours · "
        f"Stamina gained {summary['average_stamina_gain']:.2f} per trip · gains per trip: "
        + ", ".join(f"{k} {v:.2f}" for k, v in summary["average_gains"].items())
    )
    left, right = st.columns(2)
    with left:
        st.markdown("**How far blobs get**")
        _funnel_chart(summary)
    with right:
        st.markdown("**Result at each checkpoint**")
        _results_chart(summary)
    arrivals = pd.DataFrame(
        [
            {
                "checkpoint": line["checkpoint"],
                "health": line["health"],
                "fatigue": line["fatigue"],
            }
            for line in summary["checkpoints"]
            if line["reached"]
        ]
    )
    left, right = st.columns(2)
    with left:
        st.markdown("**Health and fatigue on arrival (average)**")
        st.dataframe(arrivals, hide_index=True)
    with right:
        st.markdown("**Trip length**")
        _hours_chart(results)
    return summary


def compare_section(blob, biome, config, seed, times):
    """This config against the pinned one, on the same trips and rolls."""
    baseline = st.session_state.engine_baseline
    left, right = st.columns(2)
    if left.button("Pin this config as the baseline", key="engine-pin"):
        st.session_state.engine_baseline = copy.deepcopy(config)
        st.session_state.engine_baseline_label = "the config you pinned"
        baseline = st.session_state.engine_baseline
    if right.button("Reset the baseline to the engine's defaults", key="engine-unpin"):
        st.session_state.engine_baseline = trips.default_config()
        st.session_state.engine_baseline_label = "the engine's defaults"
        baseline = st.session_state.engine_baseline
    st.caption(f"Comparing against {st.session_state.engine_baseline_label}.")
    changes = comparing.differences(baseline["expeditions"], config["expeditions"])
    if not changes:
        st.info("Nothing changed yet. Change a curve or a number above.")
        return
    st.markdown("**What changed**")
    for where, old, new in changes:
        st.markdown(f"- `{where}`: {old} → {new}")
    before = trips.summarize(trips.run_trips(blob, biome, baseline, seed, times))
    after = trips.summarize(trips.run_trips(blob, biome, config, seed, times))
    rows = pd.DataFrame(
        trips.compare(before, after), columns=["what", "before", "after", "change"]
    )
    st.dataframe(
        rows.style.format({"before": "{:.1%}", "after": "{:.1%}", "change": "{:+.1%}"}),
        hide_index=True,
    )


def expedition_tab(seed, times):
    """Lay out the tab."""
    config = _state()
    st.markdown(
        "Runs the engine's real expedition rules (`evolution-engine/expeditions/`) "
        "with the config below. Start from the engine's defaults, change a curve, "
        "and see what the real game would do."
    )
    biome = st.selectbox("Biome", trips.biomes(config), key="engine-biome")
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
