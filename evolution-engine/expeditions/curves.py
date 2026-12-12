"""Curves: one number in, one number out, with the shape read from config.

A curve is stored as a dictionary whose `shape` says how to read the rest
(docs/data-contract.md, "Curves"). Storing the shape lets the tuning sandbox
try another kind of curve without changing code. SHAPES is the one list of
shapes: to add one, write its function and add it here and to the contract's
Curve shape enum.
"""

import math


def _linear(curve, x):
    """A straight line from (x0, y0) to (x1, y1), flat outside them."""
    x0, x1 = curve["x0"], curve["x1"]
    if x <= x0:
        return curve["y0"]
    if x >= x1:
        return curve["y1"]
    share = (x - x0) / (x1 - x0)
    return curve["y0"] + share * (curve["y1"] - curve["y0"])


def _logistic(curve, x):
    """An S-shaped step from y0 far below the midpoint to y1 far above it."""
    exponent = -curve["steepness"] * (x - curve["midpoint"])
    # Keep math.exp in range for extreme inputs.
    exponent = max(-700.0, min(700.0, exponent))
    return curve["y0"] + (curve["y1"] - curve["y0"]) / (1 + math.exp(exponent))


def _exponential(curve, x):
    """Starts at y0 at zero and closes in on y1, quickly and then slowly."""
    # Keep math.exp in range, even for a negative rate tried in the sandbox.
    exponent = max(-700.0, min(700.0, -curve["rate"] * max(x, 0)))
    return curve["y1"] + (curve["y0"] - curve["y1"]) * math.exp(exponent)


SHAPES = {
    "linear": _linear,
    "logistic": _logistic,
    "exponential": _exponential,
}


def evaluate(curve, x):
    """The value of a curve at x. Raises ValueError for an unknown shape."""
    shape = curve.get("shape")
    if shape not in SHAPES:
        raise ValueError(f"Unknown curve shape: {shape!r}")
    return SHAPES[shape](curve, x)
