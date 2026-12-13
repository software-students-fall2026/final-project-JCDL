"""Numbers written the way the page shows them."""

HOUR = 3600
DAY = 86400


def pct(value):
    """A share as a whole percentage, such as 0.333 as 33%."""
    return f"{int(value * 100 + 0.5)}%"


def one(value):
    """A number to one decimal place, without a trailing .0."""
    return f"{round(value + 1e-9, 1):g}"


def pct1(value):
    """A percentage with one decimal while it is under 10%."""
    if value < 0.1:
        return f"{round(value * 100 + 1e-9, 1):g}%"
    return pct(value)


def shown(value):
    """A decision as text: at most two decimals for a number."""
    if isinstance(value, (int, float)):
        return f"{round(value, 2):g}"
    return str(value)


def duration(seconds):
    """A length of real time in the largest unit that reads well."""
    for size, unit in ((DAY, "days"), (HOUR, "hours"), (60, "minutes")):
        if seconds >= 2 * size:
            return f"{seconds / size:.3g} {unit}"
    return f"{seconds:.3g} seconds"
