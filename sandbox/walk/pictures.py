"""The pictures a step shows, as plain data the page draws.

Every chart names both of its axes. Colours are names the page maps to its
palette: gold is your numbers, was is the engine today.
"""

from adapters.expeditions import evaluate

YOURS = {"mark": "gold", "text": "yours"}
ENGINE = {"mark": "dash", "text": "the engine today"}


def note(text):
    """A legend line with no colour mark."""
    return {"mark": None, "text": text}


def heading(text):
    """A small title above a picture."""
    return {"type": "heading", "text": text}


def curve_points(curve, most, steps=80):
    """Points along an engine curve from 0 to `most`."""
    return [
        [most * index / steps, evaluate(curve, most * index / steps)]
        for index in range(steps + 1)
    ]


def line(points, color="gold"):
    """A line on a chart. The engine's line is drawn dashed."""
    return {"color": color, "dash": color == "was", "points": points}


def chart(label, x_title, y_title, x_max, y_max, **more):
    """A chart. `more` takes x_min, x_ticks, y_ticks, x_format, y_format,
    bars, lines, dots, vlines, hlines and legend."""
    ticks = [0, y_max / 2, y_max]
    return {
        "type": "chart",
        "label": label,
        "x_title": x_title,
        "y_title": y_title,
        "x_min": 0,
        "x_max": x_max,
        "y_max": y_max,
        "y_ticks": ticks,
        **more,
    }


def bars(label, rows, legend):
    """Rows of horizontal bars. Each row has a label, one or more bars made
    of coloured segments (shares from 0 to 1), a value and maybe a detail."""
    return {"type": "bars", "label": label, "rows": rows, "legend": legend}
