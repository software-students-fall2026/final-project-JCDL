"""Steps 6 to 8: the pace of a life, the long game and what god points buy."""

from adapters.expeditions import evaluate
from walk import founders, pictures
from walk.blob_steps import number
from walk.decisions import DEFAULTS, build, with_values
from walk.pictures import ENGINE, YOURS, chart, line, note
from walk.words import DAY, HOUR, duration, one

MOST_BREEDINGS = build(DEFAULTS)["breeding"]["max_times_bred"]
FOUNDERS = build(DEFAULTS)["blobs"]["founders"]
# What a new generation pays: by its place in its five, lowest to highest.
GENERATION_POINTS = build(DEFAULTS)["deity"]["achievements"]["new_generation"]

# ---- Step 6: pace ----


def _real(decisions, game_seconds):
    """Game time as real time on the player's clock."""
    return game_seconds / decisions["p_speed"]


def _pair_wait_hours(decisions):
    """Game hours a free pair waits, on average, before it breeds."""
    chance = decisions["p_pair"]
    return 100 / chance if chance > 0 else float("inf")


def generation_seconds(decisions):
    """Real seconds from one generation to the next: a childhood, then a pairing."""
    wait = _pair_wait_hours(decisions) if decisions["p_pair"] > 0 else 0
    return _real(decisions, decisions["p_child"] * DAY + wait * HOUR)


def _woods_trip_hours(decisions):
    """Game hours to walk to the last Woods checkpoint and back, without waiting."""
    checkpoints = build(decisions)["expeditions"]["biomes"]["whispering_woods"]
    travel = sum(each["travel_seconds"] for each in checkpoints["checkpoints"])
    return 2 * travel / HOUR


def _pace_fields(_biome):
    return [
        number("p_child", "Childhood, game days", step=0.25),
        number("p_adult", "Adulthood, game days", step=0.25),
        number("p_elder", "Old age, game days", step=0.25),
        number("p_speed", "Game seconds per real second", step=0.5),
        number("p_rest", "Rest after breeding, game hours"),
        number("p_pair", "Chance a free pair breeds each game hour, %", most=100),
    ]


def _pace_picture(decisions, _biome):
    stages = (
        ("Child", "p_child", "child"),
        ("Adult, the only stage that breeds", "p_adult", "gold"),
        ("Elder", "p_elder", "elder"),
    )
    whole = sum(decisions[key] for _, key, _ in stages)
    return [
        {
            "type": "life",
            "label": "One blob's life, split into its three stages",
            "parts": [
                {
                    "label": name,
                    "share": decisions[key] / whole,
                    "color": color,
                    "value": duration(_real(decisions, decisions[key] * DAY)),
                }
                for name, key, color in stages
            ],
            "legend": [
                note(
                    "Bar length: share of one blob's life. Times are real time "
                    "on the player's clock."
                )
            ],
        }
    ]


def _pace_means(decisions, _biome):
    wait = _pair_wait_hours(decisions)
    life = sum(decisions[key] for key in ("p_child", "p_adult", "p_elder")) * DAY
    trip = _woods_trip_hours(decisions)
    adult_hours = decisions["p_adult"] * 24
    rounds = 0
    if decisions["p_pair"] > 0:
        rounds = min(
            MOST_BREEDINGS, int(adult_hours / (decisions["p_rest"] + wait)) + 1
        )
    return [
        f"A whole life takes {duration(_real(decisions, life))} of real time.",
        "A new generation arrives about every "
        f"{duration(generation_seconds(decisions))} of real time: a childhood, "
        + (
            f"plus about {one(wait)} game hours for an adult pair to breed."
            if decisions["p_pair"] > 0
            else "and then no pairing at all, because the chance is 0."
        ),
        "Walking to the last Woods checkpoint and back takes about "
        f"{duration(_real(decisions, trip * HOUR))} of real time at a typical "
        f"pace, so there is time for roughly {int(adult_hours / trip)} such "
        "trips in an adult life.",
        f"An adult can fit in about {rounds} "
        f"{'round' if rounds == 1 else 'rounds'} of breeding. The engine caps "
        f"it at {MOST_BREEDINGS}.",
    ]


def _pace_recommend(_decisions, _biome):
    keys = ("p_child", "p_adult", "p_elder")
    days = [f"{DEFAULTS[key]:g}" for key in keys]
    return {
        "text": f"Keep the life at {days[0]}, {days[1]} and {days[2]} game days "
        "and decide speed by how often you expect people to open the game. At "
        "speed 1 a generation takes about a real day and a half, which suits a "
        "check-in-daily game. For the class demo that is far too slow to show "
        "anything, so demo at a much higher speed and keep 1 for real play. "
        "The numbers in the earlier steps do not depend on speed, so this "
        "choice is safe to change late.",
        "set": {key: DEFAULTS[key] for key in keys},
    }


# ---- Step 7: the long game ----

GENERATIONS_SHOWN = 30
GENERATIONS_RUN = 200


def _levels(decisions):
    """Every checkpoint level in order, with any extra places tried out."""
    found = [(f"Woods {index}", decisions[f"w{index}"]) for index in (1, 2, 3)]
    found += [(f"Desert {index}", decisions[f"d{index}"]) for index in (1, 2, 3)]
    last = decisions["d3"]
    for place in range(decisions["l_places"]):
        for index in (1, 2, 3):
            last *= decisions["l_ratio"] ** (1 / 3)
            found.append((f"Place {place + 3}, {index}", int(last + 0.5)))
    return found


def _target(stat, levels, late):
    """The checkpoint level a family blob trains at: the hardest it is near.

    It moves up once it is at 90% of the next level, and late in its life it
    reaches for the next one from 75%.
    """
    target = levels[0][1]
    for _, level in levels:
        if stat >= 0.9 * level or (late and stat >= 0.75 * level):
            target = level
        else:
            break
    return target


def long_game(decisions, generations):
    """One family line's Strength, generation by generation.

    A straight-line projection: every blob starts at its parent's Strength
    and gets past the same number of checkpoints, with no deaths and no luck.
    Returns the points, the levels, the generation each level is reached
    (None if never) and the gain the last level still gives at the end.
    """
    curve = build(decisions)["expeditions"]["growth"]["curve"]
    levels = _levels(decisions)
    stat, clears = founders.typical(decisions), decisions["l_clears"]
    points, reached = [[0, stat]], [None] * len(levels)
    for generation in range(1, generations + 1):
        for clear in range(clears):
            target = _target(stat, levels, clear >= clears / 2)
            stat += target * evaluate(curve, stat / target) if target > 0 else 0
        for index, (_, level) in enumerate(levels):
            if reached[index] is None and stat >= level:
                reached[index] = generation
        points.append([generation, stat])
    top = levels[-1][1]
    last_gain = top * evaluate(curve, stat / top) if top > 0 else 0
    return {
        "points": points,
        "levels": levels,
        "reached": reached,
        "last_gain": last_gain,
    }


def _long_fields(_biome):
    return [
        number("l_clears", "Checkpoints a blob gets past in its life", most=40),
        number("l_places", "Extra places after the Desert, to try out", most=6),
        number(
            "l_ratio",
            "How many times harder each extra place is than the one before",
            step=0.1,
            most=4,
        ),
    ]


def _long_picture(decisions, _biome):
    yours = long_game(decisions, GENERATIONS_SHOWN)
    keep = ("l_clears", "l_places", "l_ratio")
    before = long_game(
        with_values(DEFAULTS, **{key: decisions[key] for key in keep}),
        GENERATIONS_SHOWN,
    )
    levels = yours["levels"]
    top = max(yours["points"][-1][1], levels[-1][1]) * 1.12
    shown = [levels[0]] + levels[2::3]
    return [
        chart(
            "Strength of a family line over generations against every checkpoint level",
            "Across: generations (one generation is about "
            f"{duration(generation_seconds(decisions))} of real time)",
            "Up: Strength of a typical blob in the family",
            GENERATIONS_SHOWN,
            top,
            x_ticks=list(range(0, GENERATIONS_SHOWN + 1, 5)),
            lines=[line(before["points"], "was"), line(yours["points"])],
            hlines=[{"y": level, "label": f"{name}: {level}"} for name, level in shown],
            legend=[
                YOURS,
                ENGINE,
                note(
                    "Green lines: checkpoint levels. Where the gold line goes "
                    "flat, there is nothing harder left to learn from."
                ),
            ],
        )
    ]


def _when(decisions, generation):
    if generation is None:
        return f"not within {GENERATIONS_RUN} generations"
    seconds = generation * generation_seconds(decisions)
    real = (
        f"{int(seconds / DAY + 0.5)} days"
        if seconds >= 2 * DAY
        else f"{int(seconds / HOUR + 0.5)} hours"
    )
    return f"generation {generation}, about {real} of real play"


def _long_means(decisions, _biome):
    run = long_game(decisions, GENERATIONS_RUN)
    reached, levels = run["reached"], run["levels"]
    found = [
        "A family reaches the level of the last Woods checkpoint at "
        f"{_when(decisions, reached[2])}, and the last Desert checkpoint at "
        f"{_when(decisions, reached[5])}."
    ]
    places = decisions["l_places"]
    if places:
        found.append(
            f"With {places} extra {'place' if places == 1 else 'places'}, the "
            f"hardest checkpoint (level {levels[-1][1]}) is reached at "
            f"{_when(decisions, reached[-1])}."
        )
    found.append(
        "The family never outgrows the content in this run, so there is always "
        "something ahead."
        if reached[-1] is None
        else "After that the game has little left to teach. Each checkpoint "
        f"adds only about +{one(run['last_gain'])} Strength to a blob that is "
        "already past every level, so there is no new goal and little reason "
        "to keep playing."
    )
    ends = reached[2::3]
    gaps = [
        str(later - earlier)
        for earlier, later in zip(ends, ends[1:])
        if earlier is not None and later is not None
    ]
    if gaps:
        found.append(
            "Generations needed for each place after the Woods: "
            f"{', '.join(gaps)}. If these stay the same, the game keeps one pace "
            "forever. For it to slow down as it goes, they should rise."
        )
    found.append(
        "This is a straight-line projection of an average family with no deaths "
        "and no lucky breakthroughs. Real play is bumpier, and a careful "
        "player will be a bit faster."
    )
    return found


def _long_recommend(decisions, _biome):
    done = long_game(decisions, GENERATIONS_RUN)["reached"][5]
    when = (
        "no point in this run"
        if done is None
        else f"about generation {done}, roughly "
        f"{int(done * generation_seconds(decisions) / DAY + 0.5)} days of real play"
    )
    return {
        "text": "Two things, and both are judgment calls. First, the content "
        f"ends early: with two places a family outgrows everything at {when}. "
        "For a class project that may be plenty. For a game people return to "
        "for weeks, the real lever is more places, not slower numbers. Second, "
        "on slowing down: growth is a share of the level, so if every place is "
        "the same number of times harder than the last, every place takes "
        "about the same number of generations. To make the game slow down as "
        "it goes, make each new place harder by a bigger factor than the one "
        "before, for example 1.8 times, then 2.2, then 2.6. Try it with the "
        "extra places above and watch the gaps between checkpoints.",
        "set": {"l_places": 3, "l_ratio": 2},
    }


# ---- Step 8: rewards ----


def meadow_rows(decisions, expansions=5):
    """Meadow room and points spent after each expansion: (count, room, cost)."""
    room, cost, rows = decisions["m_start"], 0, [(0, decisions["m_start"], 0)]
    for count in range(1, expansions + 1):
        room += decisions["m_first"] + (count - 1) * decisions["m_step"]
        cost += decisions["m_cost"] + (count - 1) * decisions["m_coststep"]
        rows.append((count, room, cost))
    return rows


def _reward_fields(_biome):
    return [
        number("m_start", "Meadow room at the start, blobs"),
        number("m_first", "Room added by the first expansion"),
        number("m_step", "Extra room each later expansion adds"),
        number("m_cost", "Cost of the first expansion, points"),
        number("m_coststep", "Extra cost of each later expansion, points"),
        number("m_biome", "Cost to open the next place, points"),
        number("m_cp1", "Points for clearing checkpoint 1 the first time"),
        number("m_cp2", "Points for clearing checkpoint 2 the first time"),
        number("m_cp3", "Points for clearing checkpoint 3 the first time"),
        number("m_bio", "Points for clearing a whole place"),
    ]


def _reward_picture(decisions, _biome):
    rows = meadow_rows(decisions)
    most = max(1, rows[-1][1])
    names = ["At the start", "1 expansion"] + [f"{n} expansions" for n in range(2, 6)]
    return [
        pictures.bars(
            "Meadow room after each expansion",
            [
                {
                    "label": names[count],
                    "bars": [{"segments": [{"share": room / most, "color": "gold"}]}],
                    "value": f"{room:g} blobs, {cost:g} points so far",
                }
                for count, room, cost in rows
            ],
            [note("Bar length: how many blobs fit in the Meadow.")],
        )
    ]


def _reward_means(decisions, _biome):
    checkpoints = [decisions[f"m_cp{number}"] for number in (1, 2, 3)]
    woods = sum(checkpoints) + decisions["m_bio"]
    left, cost, bought = woods, decisions["m_cost"], 0
    while left >= cost and bought < 20:
        left -= cost
        cost += decisions["m_coststep"]
        bought += 1
    opening = decisions["m_biome"]
    return [
        f"Clearing all of the Woods for the first time earns {woods:g} points: "
        f"{', '.join(f'{points:g}' for points in checkpoints)} for its three "
        "checkpoints and "
        f"{decisions['m_bio']:g} for the place.",
        "That pays for "
        + (
            f"opening the Desert ({opening:g} points) with {woods - opening:g} left over"
            if woods >= opening
            else f"only part of opening the Desert, which costs {opening:g}"
        )
        + f", or for {bought} Meadow {'expansion' if bought == 1 else 'expansions'}.",
        f"The Meadow starts with room for {decisions['m_start']:g} and the world "
        f"starts with {FOUNDERS} founders, so there is room for "
        f"{max(0, decisions['m_start'] - FOUNDERS):g} children. After that no "
        "more are born until the player expands the Meadow.",
        f"New generations also earn {min(GENERATION_POINTS)} to "
        f"{max(GENERATION_POINTS)} points each, so a player who only breeds "
        "still earns slowly.",
    ]


def _reward_recommend(_decisions, _biome):
    return {
        "text": "Keep these as the engine has them. Clearing the Woods earns a "
        "little more than the Desert costs, so finishing one place is what "
        "opens the next, which is the progression you want. The one to watch "
        "is Meadow room: with four founders it fills after one round of "
        "breeding. That squeeze is a good early goal, as long as checkpoint 1 "
        "is clearable by founders, which steps 3 to 5 make sure of.",
        "set": {},
    }


PACE = {
    "id": "pace",
    "nav": "Pace",
    "q": "How long does a generation take?",
    "how": "A blob is a child, then an adult, then an elder, then it dies of old "
    "age. Only adults breed, and a blob of any age can go on an expedition. "
    "After breeding a blob rests before it can breed again. The game clock "
    "can run faster or slower than the real clock.",
    "biome": False,
    "fields": _pace_fields,
    "picture": _pace_picture,
    "means": _pace_means,
    "recommend": _pace_recommend,
}

LONG = {
    "id": "long",
    "nav": "The long game",
    "q": "How long does the game stay interesting?",
    "how": "Put the earlier steps together and follow one family line for many "
    "generations. Children start near their parents' stats, and each blob "
    "adds to them on its trips. Growth depends on the gap to a checkpoint's "
    "level, so a family grows fast while there is a harder checkpoint ahead "
    "and almost stops once it has outgrown the last one. That point is where "
    "the game runs out. This step uses assumptions about play, which you can "
    "change, and lets you try adding places that do not exist yet.",
    "biome": False,
    "fields": _long_fields,
    "picture": _long_picture,
    "means": _long_means,
    "recommend": _long_recommend,
}

REWARDS = {
    "id": "rewards",
    "nav": "Rewards",
    "q": "What do god points buy, and how fast?",
    "how": "The player earns god points for firsts: a checkpoint cleared for the "
    "first time, a place cleared, a new generation, and so on. Points buy "
    "Meadow room and open the next place. Each Meadow expansion costs more "
    "than the last and adds more room than the last.",
    "biome": False,
    "fields": _reward_fields,
    "picture": _reward_picture,
    "means": _reward_means,
    "recommend": _reward_recommend,
}
