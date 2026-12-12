"""The Time tab: the world's time settings as knobs (issue #70).

Every knob changes a copy of the engine's default config. The page then
runs the engine's real clock (how far a world moves, when it pauses) and a
world over time with the real breeding and inheritance rules. Compare puts
the same world with the engine's defaults next to it.
"""

import altair as alt
import pandas as pd
import streamlit as st

from adapters import expeditions as trips
from adapters import world

HOUR, DAY = world.HOUR, world.DAY
# Steps a single simulation may take before the page asks for fewer days.
MOST_STEPS = 50_000


def _knobs():
    """The knobs, as a config built on the engine's defaults, plus the tick."""
    config = trips.default_config()
    time, life = config["time"], config["life"]
    columns = st.columns(3)
    time["speed"] = columns[0].number_input(
        "World speed (game seconds per real second)",
        min_value=0.1,
        value=float(time["speed"]),
        help="1 is real time. A demo uses about 300.",
        key="time-speed",
    )
    tick = columns[1].number_input(
        "Tick (real seconds between wake-ups)",
        min_value=0.1,
        value=2.0,
        help="TICK_SECONDS. The engine's default is 2.",
        key="time-tick",
    )
    config["meadow"]["start_capacity"] = columns[2].number_input(
        "Meadow capacity",
        min_value=2,
        value=config["meadow"]["start_capacity"],
        step=1,
        key="time-capacity",
    )
    columns = st.columns(3)
    for column, (key, label) in zip(
        columns,
        (
            ("child_seconds", "Childhood (game hours)"),
            ("adult_seconds", "Adulthood (game hours)"),
            ("elder_seconds", "Elder stage (game hours)"),
        ),
    ):
        life[key] = (
            column.number_input(
                label, min_value=1.0, value=life[key] / HOUR, key=f"time-{key}"
            )
            * HOUR
        )
    st.caption(f"Lifespan: {world.lifespan(config) / DAY:.1f} game days.")
    columns = st.columns(3)
    time["away_cap_seconds"] = (
        columns[0].number_input(
            "Cap on time away (hours)",
            min_value=0.0,
            value=time["away_cap_seconds"] / HOUR,
            key="time-cap",
        )
        * HOUR
    )
    mode = columns[1].selectbox(
        "The cap counts",
        list(world.CAP_MODES),
        format_func=world.CAP_MODES.get,
        help="Issue #82 leaves this open. The engine counts real time today.",
        key="time-mode",
    )
    game_cap = None
    if mode != "real":
        game_cap = (
            columns[2].number_input(
                "Game-time limit (game hours)",
                min_value=0.0,
                value=time["away_cap_seconds"] / HOUR,
                key="time-game-cap",
            )
            * HOUR
        )
    return config, tick, (mode, game_cap)


def _tick_section(config, tick):
    """What one wake-up does at this speed and tick."""
    load = world.tick_load(config, tick)
    columns = st.columns(3)
    columns[0].metric("Game time per wake-up", f"{load['game_seconds'] / 60:.1f} min")
    columns[1].metric("Steps per wake-up", load["steps"])
    columns[2].metric("Engine keeps up", "yes" if load["keeps_up"] else "no")
    if not load["keeps_up"]:
        st.warning(
            "One wake-up covers more game time than the engine's step limit allows, "
            "so worlds fall behind and catch up over later wake-ups."
        )


def _away_section(config, cap):
    """The player-away scenario, with the engine's own plan_advance."""
    days = st.slider("Player away (real days)", 0.0, 14.0, 3.0, 0.25, key="time-away")
    result = world.away(config, days * DAY, *cap)
    columns = st.columns(4)
    columns[0].metric("Cap (real hours)", f"{result['cap_real_seconds'] / HOUR:.1f}")
    columns[1].metric(
        "World lived (game days)", f"{result['lived_game_seconds'] / DAY:.1f}"
    )
    columns[2].metric(
        "Paused (real days)", f"{result['paused_real_seconds'] / DAY:.2f}"
    )
    lifespans = result["lived_game_seconds"] / world.lifespan(config)
    columns[3].metric("Lifespans lived", f"{lifespans:.2f}")
    st.caption(
        "While away, the world lives up to the cap, then pauses. When the player "
        "returns, the paused time is skipped and every waiting timer moves forward "
        "by it, as engine/clock.py does."
    )
    return days


def _timeline_charts(timeline):
    """Population by stage, births and deaths, and average base stats."""
    data = pd.DataFrame(timeline).fillna(0)
    stages = data.melt("day", ["child", "adult", "elder"], "stage", "blobs")
    st.markdown("**Population by life stage**")
    st.altair_chart(
        alt.Chart(stages)
        .mark_area()
        .encode(
            x=alt.X("day", title="real days"),
            y=alt.Y("blobs", title="living blobs"),
            color=alt.Color("stage", sort=["child", "adult", "elder"]),
        ),
        width="stretch",
    )
    left, right = st.columns(2)
    with left:
        st.markdown("**Births and deaths so far**")
        counts = data.melt("day", ["births", "old age"], "what", "blobs")
        st.altair_chart(
            alt.Chart(counts)
            .mark_line()
            .encode(x=alt.X("day", title="real days"), y="blobs", color="what"),
            width="stretch",
        )
    with right:
        st.markdown("**Average base stats of the living**")
        stats = data.melt(
            "day", ["strength", "speed", "health", "stamina"], "stat", "value"
        )
        st.altair_chart(
            alt.Chart(stats)
            .mark_line()
            .encode(x=alt.X("day", title="real days"), y="value", color="stat"),
            width="stretch",
        )


def _ending(timeline):
    """The numbers Compare puts side by side."""
    last = timeline[-1]
    extinct = next((row["day"] for row in timeline if row["alive"] == 0), None)
    return {
        "alive at the end": last["alive"],
        "births": last.get("births", 0),
        "deaths of old age": last.get("old age", 0),
        "day the world died out": extinct,
    }


def time_tab(seed):
    """Lay out the tab."""
    st.markdown(
        "The world's time settings as knobs. The clock, breeding and inheritance "
        "are the engine's real code; ageing and how pairs form are the sandbox's "
        "stand-in until the engine has them. Uses the sidebar's **Seed** only."
    )
    config, tick, cap = _knobs()
    st.subheader("One wake-up")
    _tick_section(config, tick)
    st.subheader("The player goes away")
    days_away = _away_section(config, cap)
    st.subheader("A world over time")
    columns = st.columns(2)
    real_days = columns[0].number_input(
        "Real days to run", min_value=0.1, value=14.0, key="time-days"
    )
    leave = columns[1].number_input(
        "Player leaves on day", min_value=0.0, value=7.0, key="time-leave"
    )
    steps = (
        real_days * DAY * config["time"]["speed"] / config["time"]["max_step_seconds"]
    )
    if steps > MOST_STEPS:
        st.warning(
            f"That is {steps:,.0f} engine steps. Run fewer real days at this speed "
            f"(at most {MOST_STEPS:,})."
        )
        return
    window = (leave, days_away) if days_away else None
    timeline = world.simulate(config, real_days, seed, window, cap)
    _timeline_charts(timeline)
    st.subheader("Compare with the engine's defaults")
    default = trips.default_config()
    default_steps = real_days * DAY * default["time"]["speed"] / HOUR
    if default_steps > MOST_STEPS:
        st.info("Too many days for the defaults' speed to compare here.")
        return
    before = _ending(world.simulate(default, real_days, seed, window, ("real", None)))
    after = _ending(timeline)
    st.dataframe(
        pd.DataFrame({"defaults": before, "these knobs": after})
        .rename_axis("what")
        .reset_index(),
        hide_index=True,
    )
