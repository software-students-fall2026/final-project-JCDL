"""The sandbox page. Run it with: pipenv run streamlit run app.py

A design lab for the engine's rules. Pick a saved model, change any step's
formula, numbers or notes, see one run step by step, and run it as many
times as you like to see how often each outcome comes up. Save it when it is
right. Nothing here changes the game.
"""

import random

import altair as alt
import pandas as pd
import streamlit as st

from expedition_page import expedition_tab
from time_page import time_tab
from lab import compare as comparing
from lab import formulas
from lab import model as models
from lab.recorder import RecordingRandom

KIND_HELP = {
    "chance": (
        "A curve turns the input into a chance. One roll decides it. "
        "If it happens, the run stops here."
    ),
    "choice": (
        "Each outcome gets a score from its own curve. "
        "Softmax turns the scores into odds. One roll picks."
    ),
    "amount": "A random draw from a distribution.",
}


def current_model():
    """The model being edited, kept between clicks in the session."""
    names = models.saved()
    if not names:
        st.error("No models in sandbox/models/. Add one to start.")
        st.stop()
    name = st.sidebar.selectbox("Model", names)
    if st.session_state.get("model_name") != name or st.sidebar.button(
        "Reload from file"
    ):
        st.session_state.model_name = name
        st.session_state.model = models.load(name)
        st.session_state.baseline = models.load(name)
        st.session_state.baseline_label = "the saved file"
    return st.session_state.model


def edit_params(params, defaults, key):
    """Number boxes for a formula's parameters. Returns the new parameters."""
    columns = st.columns(len(defaults))
    edited = {}
    for column, name in zip(columns, defaults):
        edited[name] = column.number_input(
            name,
            value=float(params.get(name, defaults[name])),
            key=f"{key}-{name}",
            format="%.3f",
        )
    return edited


def edit_curve(part, inputs, key):
    """Pick a curve and its input, edit its numbers. Changes part in place."""
    left, right = st.columns(2)
    names = list(formulas.CURVES)
    part["input"] = left.selectbox(
        "Input", list(inputs), index=list(inputs).index(part["input"]), key=f"{key}-in"
    )
    part["formula"] = right.selectbox(
        "Formula",
        names,
        index=names.index(part["formula"]),
        format_func=lambda n: formulas.CURVES[n].label,
        key=f"{key}-f",
    )
    spec = formulas.CURVES[part["formula"]]
    st.caption(spec.explain)
    part["params"] = edit_params(part["params"], spec.params, key)


def curve_chart(part, inputs, values, y_label):
    """The curve across its input's range, with today's input marked."""
    spec = inputs[part["input"]]
    low, high = spec["min"], spec["max"]
    xs = [low + (high - low) * i / 100 for i in range(101)]
    data = pd.DataFrame(
        {
            "x": xs,
            y_label: [formulas.curve(part["formula"], x, part["params"]) for x in xs],
        }
    )
    line = (
        alt.Chart(data).mark_line().encode(x=alt.X("x", title=spec["label"]), y=y_label)
    )
    marker = (
        alt.Chart(pd.DataFrame({"x": [values[part["input"]]]}))
        .mark_rule(color="red", strokeDash=[4, 4])
        .encode(x="x")
    )
    st.altair_chart(line + marker, width="stretch")


def density_chart(item):
    """The distribution's shape, so you can see which values are likely."""
    params = item["params"]
    if item["formula"] == "gaussian":
        low = params["mean"] - 4 * abs(params["spread"])
        high = params["mean"] + 4 * abs(params["spread"])
    else:
        pad = (params["high"] - params["low"]) * 0.2 or 1.0
        low, high = params["low"] - pad, params["high"] + pad
    xs = [low + (high - low) * i / 200 for i in range(201)]
    data = pd.DataFrame(
        {
            "value": xs,
            "likelihood": [formulas.density(item["formula"], x, params) for x in xs],
        }
    )
    st.altair_chart(
        alt.Chart(data).mark_area(opacity=0.5).encode(x="value", y="likelihood"),
        width="stretch",
    )


def step_card(number, item, model, values):
    """One step: what it does, its formula, its chart and its notes."""
    with st.container(border=True):
        st.subheader(f"{number}. {item.get('title', item['id'])}")
        st.caption(KIND_HELP[item["kind"]])
        key = f"{model['name']}-{item['id']}"
        if item["kind"] == "chance":
            st.markdown(f"Outcome if it happens: **{item['outcome']}**")
            edit_curve(item, model["inputs"], key)
            curve_chart(item, model["inputs"], values, "chance")
        elif item["kind"] == "choice":
            item["temperature"] = st.number_input(
                "Softmax temperature (low: top score almost always wins; high: odds even out)",
                value=float(item.get("temperature", 1.0)),
                min_value=0.01,
                key=f"{key}-t",
            )
            for name, part in item["outcomes"].items():
                st.markdown(f"**Score for {name}**")
                edit_curve(part, model["inputs"], f"{key}-{name}")
        else:
            if "when" in item:
                st.markdown(f"Only when the outcome is: **{', '.join(item['when'])}**")
            names = list(formulas.DISTRIBUTIONS)
            item["formula"] = st.selectbox(
                "Distribution",
                names,
                index=names.index(item["formula"]),
                format_func=lambda n: formulas.DISTRIBUTIONS[n].label,
                key=f"{key}-f",
            )
            spec = formulas.DISTRIBUTIONS[item["formula"]]
            st.caption(spec.explain)
            item["params"] = edit_params(item["params"], spec.params, key)
            density_chart(item)
        item["notes"] = st.text_area(
            "Notes", value=item.get("notes", ""), key=f"{key}-notes", height=80
        )


def show_trace(trace, outcome, amounts, rolls):
    """One run, written out step by step."""
    for number, entry in enumerate(trace, start=1):
        if entry["kind"] == "chance":
            verdict = "it happens" if entry["hit"] else "it does not"
            st.markdown(
                f"**{number}. {entry['id']}**: input {entry['x']:.2f} → chance "
                f"{entry['chance']:.1%}. Rolled {entry['roll']:.3f}, so {verdict}."
            )
        elif entry["kind"] == "choice":
            odds = ", ".join(f"{k} {v:.1%}" for k, v in entry["odds"].items())
            scores = ", ".join(f"{k} {v:.2f}" for k, v in entry["scores"].items())
            st.markdown(
                f"**{number}. {entry['id']}**: scores {scores} → odds {odds}. "
                f"Rolled {entry['roll']:.3f}, so **{entry['outcome']}**."
            )
        else:
            st.markdown(f"**{number}. {entry['id']}**: drew {entry['value']:.3f}.")
    drawn = ", ".join(f"{key} {value:.3f}" for key, value in amounts.items())
    st.success(f"Result: **{outcome}**" + (f" ({drawn})" if drawn else ""))
    with st.expander(f"Every roll the run made ({len(rolls)})"):
        st.table(pd.DataFrame([r._asdict() for r in rolls]))


def run_section(model, values, seed, times):
    """One run step by step, and many runs summed up."""
    left, right = st.columns(2)
    with left:
        st.markdown("**One run, step by step**")
        rng = RecordingRandom(st.session_state.get("one_seed", seed))
        if st.button("Roll again"):
            st.session_state.one_seed = random.randrange(10**9)
            rng = RecordingRandom(st.session_state.one_seed)
        outcome, amounts, trace = models.run_once(model, values, rng)
        show_trace(trace, outcome, amounts, rng.rolls)
    with right:
        st.markdown(f"**{times:,} runs**")
        counts, amounts = models.run_many(model, values, times, seed)
        table = pd.DataFrame(
            {"outcome": [str(k) for k in counts], "runs": list(counts.values())}
        )
        table["share"] = table["runs"] / times
        st.altair_chart(
            alt.Chart(table)
            .mark_bar()
            .encode(
                x="outcome",
                y=alt.Y("share", axis=alt.Axis(format="%")),
                tooltip=["runs"],
            ),
            width="stretch",
        )
        for key, drawn in amounts.items():
            st.markdown(f"**{key}** over {len(drawn)} runs")
            st.altair_chart(
                alt.Chart(pd.DataFrame({key: drawn}))
                .mark_bar()
                .encode(x=alt.X(key, bin=alt.Bin(maxbins=40)), y="count()"),
                width="stretch",
            )


def baseline_controls(model):
    """Buttons to pick what the current version is compared with."""
    left, right = st.columns(2)
    if left.button("Make the current version the baseline"):
        st.session_state.baseline = models.duplicate(model)
        st.session_state.baseline_label = "the version you pinned"
    if right.button("Compare with the saved file again"):
        st.session_state.baseline = models.load(st.session_state.model_name)
        st.session_state.baseline_label = "the saved file"
    return st.session_state.baseline


def before_after_chart(rows):
    """Bars side by side: each outcome's share of runs, before and after."""
    long = pd.concat(
        [
            rows.assign(version="before", share=rows["before_share"]),
            rows.assign(version="after", share=rows["after_share"]),
        ]
    )
    st.altair_chart(
        alt.Chart(long)
        .mark_bar()
        .encode(
            x=alt.X("outcome", title=None),
            xOffset=alt.XOffset("version", sort=["before", "after"]),
            y=alt.Y("share", axis=alt.Axis(format="%"), title="share of runs"),
            color=alt.Color("version", sort=["before", "after"]),
            tooltip=["version", "outcome", alt.Tooltip("share", format=".1%")],
        ),
        width="stretch",
    )


def before_after_table(rows, amounts):
    """The same numbers as a table, then how each amount step changed."""
    table = rows[
        ["outcome", "before_runs", "after_runs", "change_runs", "change_points"]
    ]
    st.dataframe(
        table.rename(
            columns={
                "before_runs": "before",
                "after_runs": "after",
                "change_runs": "change (runs)",
                "change_points": "change (points)",
            }
        ),
        hide_index=True,
        column_config={
            "change (points)": st.column_config.NumberColumn(format="%+.1f")
        },
    )
    for key, stats in amounts.items():
        shown = [
            f"{key}: drawn {stats['before_count']:,} → {stats['after_count']:,} times"
        ]
        if stats["before_mean"] is not None and stats["after_mean"] is not None:
            shown.append(
                f"average {stats['before_mean']:.3f} → {stats['after_mean']:.3f}"
            )
        st.markdown("- " + ", ".join(shown))


def compare_tab(model, values, seed, times):
    """Before and after: what you changed, and what it does to the outcomes."""
    st.markdown(
        f"Comparing your current version with **{st.session_state.baseline_label}**. "
        f"Both run {times:,} times with the same seed, so any difference comes "
        "from your change, not from luck."
    )
    baseline = baseline_controls(model)
    changes = comparing.differences(baseline, model)
    st.subheader("What you changed")
    if not changes:
        st.info("Nothing yet. Change a formula or a number in the Design tab.")
        return
    st.table(
        pd.DataFrame(
            [
                {"where": where, "before": str(old), "after": str(new)}
                for where, old, new in changes
            ]
        )
    )
    result = comparing.compare(baseline, model, values, times, seed)
    st.subheader("What it does")
    for sentence in result["summary"]:
        st.markdown(f"- {sentence}")
    rows = pd.DataFrame(result["outcomes"])
    before_after_chart(rows)
    before_after_table(rows, result["amounts"])


def library_tab():
    """Try any formula on its own, to get a feel for its shape."""
    st.header("Formula library")
    kind = st.radio("Kind", ["Curve", "Distribution", "Softmax"], horizontal=True)
    if kind == "Curve":
        part = {"input": "x", "formula": "logistic", "params": {}}
        inputs = {"x": {"label": "x", "value": 0.0, "min": -10.0, "max": 10.0}}
        edit_curve(part, inputs, "lib-curve")
        curve_chart(part, inputs, {"x": 0.0}, "output")
    elif kind == "Distribution":
        item = {"formula": "gaussian", "params": {}}
        names = list(formulas.DISTRIBUTIONS)
        item["formula"] = st.selectbox(
            "Distribution", names, format_func=lambda n: formulas.DISTRIBUTIONS[n].label
        )
        spec = formulas.DISTRIBUTIONS[item["formula"]]
        st.caption(spec.explain)
        item["params"] = edit_params({}, spec.params, "lib-dist")
        density_chart(item)
    else:
        st.caption("Type a score for each outcome and see the odds softmax gives them.")
        temperature = st.number_input("Temperature", value=1.0, min_value=0.01)
        columns = st.columns(3)
        scores = {
            name: column.number_input(name, value=float(i))
            for i, (name, column) in enumerate(zip(["a", "b", "c"], columns))
        }
        odds = formulas.softmax(scores, temperature)
        st.bar_chart(pd.Series(odds, name="odds"))


def main():
    """Lay out the page."""
    st.set_page_config(page_title="Blob God sandbox", layout="wide")
    st.title("Blob God sandbox")
    st.caption("A design lab for the engine's rules. Nothing here changes the game.")
    model = current_model()
    seed = int(
        st.sidebar.number_input("Seed (same seed, same results)", value=1, step=1)
    )
    times = int(
        st.sidebar.number_input("How many runs", min_value=1, value=1000, step=100)
    )
    design_box = st.sidebar.expander("Design model inputs (tabs 1 to 3)")
    values = {}
    for name, spec in model["inputs"].items():
        values[name] = design_box.slider(
            spec["label"],
            float(spec["min"]),
            float(spec["max"]),
            float(spec["value"]),
            key=f"{model['name']}-input-{name}",
        )
    if design_box.button("Save model"):
        for name in model["inputs"]:
            model["inputs"][name]["value"] = values[name]
        path = models.save(model)
        design_box.success(f"Saved to {path.name}")

    tabs = st.tabs(
        [
            "1 · Design",
            "2 · Run",
            "3 · Compare",
            "Expeditions (engine)",
            "Time",
            "Formula library",
        ]
    )
    with tabs[0]:
        st.markdown(model.get("description", ""))
        for number, item in enumerate(model["steps"], start=1):
            step_card(number, item, model, values)
    with tabs[1]:
        run_section(model, values, seed, times)
    with tabs[2]:
        compare_tab(model, values, seed, times)
    with tabs[3]:
        expedition_tab(seed, times)
    with tabs[4]:
        time_tab(seed)
    with tabs[5]:
        library_tab()


main()
