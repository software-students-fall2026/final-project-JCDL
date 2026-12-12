"""The formulas a sandbox step can use.

There are three kinds:

- A curve turns one number into another, such as a stat gap into a chance of
  death. Linear, exponential, logistic and step.
- A distribution draws a random number, such as how much a stat grows.
  Uniform and Gaussian.
- Softmax turns several scores into odds that add up to 1.

Every curve and distribution is listed in CURVES or DISTRIBUTIONS with its
parameters and their defaults, so the page can offer them in a dropdown.
"""

import math
from typing import Callable, NamedTuple


class Formula(NamedTuple):
    """A formula the page can offer: what it does, its numbers and its maths."""

    label: str
    explain: str
    params: dict
    func: Callable


def linear(x, slope=1.0, intercept=0.0):
    """A straight line: the output changes by the same amount for every step in x."""
    return intercept + slope * x


def exponential(x, scale=1.0, rate=1.0):
    """Grows (or shrinks, with a negative rate) faster and faster as x grows."""
    return scale * math.exp(rate * x)


def logistic(x, midpoint=0.0, steepness=1.0, low=0.0, high=1.0):
    """An S-curve from low to high, halfway at the midpoint.

    Flat at both ends and steep in the middle, so small changes matter most
    near the midpoint. The usual shape for a chance that must stay between
    two limits.
    """
    z = steepness * (x - midpoint)
    # Split the two signs so a very large or small z never overflows exp().
    if z >= 0:
        share = 1.0 / (1.0 + math.exp(-z))
    else:
        share = math.exp(z) / (1.0 + math.exp(z))
    return low + (high - low) * share


def step(x, threshold=0.0, below=0.0, above=1.0):
    """One value below the threshold and another from the threshold up."""
    return above if x >= threshold else below


def clamp(value, low=0.0, high=1.0):
    """Keep a value between two limits, for a chance that must stay in 0 to 1."""
    return max(low, min(high, value))


def softmax(scores, temperature=1.0):
    """Turn scores into odds that add up to 1.

    A higher score gets more of the odds. A low temperature makes the top
    score win almost every time; a high one makes the odds more even.
    """
    if temperature <= 0:
        raise ValueError("temperature must be above 0")
    if not scores:
        return {}
    top = max(scores.values())
    weights = {
        key: math.exp((value - top) / temperature) for key, value in scores.items()
    }
    total = sum(weights.values())
    return {key: weight / total for key, weight in weights.items()}


def uniform_sample(rng, low=0.0, high=1.0):
    """Any value between low and high is equally likely."""
    return rng.uniform(low, high)


def uniform_density(x, low=0.0, high=1.0):
    """How likely each value is under a uniform draw, for the chart."""
    if high <= low:
        return 0.0
    return 1.0 / (high - low) if low <= x <= high else 0.0


def gaussian_sample(rng, mean=0.0, spread=1.0):
    """A bell curve: values near the mean are likeliest, far ones are rare.

    About two thirds of draws land within one spread of the mean.
    """
    return rng.gauss(mean, spread)


def gaussian_density(x, mean=0.0, spread=1.0):
    """How likely each value is under a Gaussian draw, for the chart."""
    if spread <= 0:
        return 0.0
    z = (x - mean) / spread
    return math.exp(-0.5 * z * z) / (spread * math.sqrt(2 * math.pi))


CURVES = {
    "linear": Formula(
        "Linear",
        "A straight line. Every step in the input adds the same amount.",
        {"slope": 1.0, "intercept": 0.0},
        linear,
    ),
    "exponential": Formula(
        "Exponential",
        "Speeds up as the input grows. Small inputs barely matter, large ones a lot.",
        {"scale": 1.0, "rate": 1.0},
        exponential,
    ),
    "logistic": Formula(
        "Logistic (S-curve)",
        "Flat, then steep around the midpoint, then flat again. Stays between low and high.",
        {"midpoint": 0.0, "steepness": 1.0, "low": 0.0, "high": 1.0},
        logistic,
    ),
    "step": Formula(
        "Step",
        "One value below the threshold, another from it up. No in-between.",
        {"threshold": 0.0, "below": 0.0, "above": 1.0},
        step,
    ),
}

DISTRIBUTIONS = {
    "uniform": Formula(
        "Uniform",
        "Every value between low and high is equally likely.",
        {"low": 0.0, "high": 1.0},
        (uniform_sample, uniform_density),
    ),
    "gaussian": Formula(
        "Gaussian (bell curve)",
        "Values near the mean are likeliest. About 2 in 3 land within one spread of it.",
        {"mean": 0.0, "spread": 1.0},
        (gaussian_sample, gaussian_density),
    ),
}


def curve(name, x, params):
    """Run the curve called name on x, with the given parameters."""
    return CURVES[name].func(x, **params)


def sample(name, rng, params):
    """Draw one value from the distribution called name."""
    return DISTRIBUTIONS[name].func[0](rng, **params)


def density(name, x, params):
    """How likely x is under the distribution called name."""
    return DISTRIBUTIONS[name].func[1](x, **params)


def pick(odds, roll):
    """Choose one key from odds (adding up to 1) using a roll in 0 to 1.

    The keys are walked in order and the first whose running total passes
    the roll wins, so the page can draw the same bar the pick used.
    """
    total = 0.0
    last = None
    for key, chance in odds.items():
        total += chance
        last = key
        if roll < total:
            return key
    return last
