"""The limits on breeding: who can have children, and how many.

These are the rules of docs/game-spec.md, section 9. Nothing here reads the
clock or the database. The caller passes in the blobs, the time and the random
generator.

Every tuning number is read from config["breeding"]: max_times_bred,
rest_seconds, max_children, child_chance and fertility_bonus.
"""

from datetime import timedelta


def can_breed(blob, now, config, matchmake=False):
    """Say whether a blob is able to have children at the time `now`.

    Only a living adult at home can, and only a few times in its life, with a
    rest between. A Matchmake skips the rest, but nothing else.
    """
    settings = config["breeding"]
    if not blob["alive"]:
        return False
    if blob["life_stage"] != "adult" or blob["location"] != "home":
        return False
    if blob["times_bred"] >= settings["max_times_bred"]:
        return False
    if matchmake or blob["last_bred_at"] is None:
        return True
    speed = config["time"]["speed"]
    if speed <= 0:
        # A frozen world (engine/clock.py): no game time passes, so the rest
        # never ends.
        return False
    # rest_seconds is game time; `now` and last_bred_at are real times.
    rest = timedelta(seconds=settings["rest_seconds"] / speed)
    return now - blob["last_bred_at"] >= rest


def pair_can_breed(pair, room, now, config, matchmake=False):
    """Say whether two blobs can have children together at the time `now`.

    room is how many more blobs the Meadow can hold: its capacity minus the
    living blobs, counting those away on expeditions.
    """
    first, second = pair
    if first["_id"] == second["_id"]:
        return False
    if room <= 0:
        return False
    return all(can_breed(blob, now, config, matchmake) for blob in pair)


def count_children(pair, room, config, rng):
    """Roll how many children one breeding gives: none, one or several.

    Higher Fertility in the pair makes more children likelier. The number is
    never more than the room left in the Meadow.
    """
    settings = config["breeding"]
    fertility = sum(blob["hidden"]["fertility"] for blob in pair) / len(pair)
    chance = settings["child_chance"] + settings["fertility_bonus"] * fertility
    # Always make every roll, so the next roll from the same seed does not
    # depend on how much room there was.
    born = sum(rng.random() < chance for _ in range(settings["max_children"]))
    return max(0, min(born, room))
