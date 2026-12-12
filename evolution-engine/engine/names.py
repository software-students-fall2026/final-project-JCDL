"""Automatic names for blobs. The player can rename a blob while it is a child."""

FIRST = ("Blo", "Glu", "Squi", "Mo", "Plo", "Wib", "Jel", "Bub", "Goo", "Fli")
MIDDLE = ("b", "bb", "m", "p", "l", "g", "z", "sh")
LAST = ("a", "o", "y", "ie", "le", "ble", "kin", "bo", "ster")


def auto_name(rng):
    """Make up a short, silly name with the given random generator."""
    return rng.choice(FIRST) + rng.choice(MIDDLE) + rng.choice(LAST)
