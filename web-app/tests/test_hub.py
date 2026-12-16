"""The Meadow as the hub (#111): every page is reachable from it, and nothing in data
contract section 5 reaches the browser on any route the hub's buttons call.

One player's world is stored with every field section 5 forbids, filled with values
that appear nowhere else, and a second player's world sits next to it. Every route is
then read whole and searched for those values.
"""

import json
from html.parser import HTMLParser
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from bson import ObjectId

from tests.test_expedition import CONFIG, WOODS, running_trip

START = datetime(2026, 1, 1, tzinfo=timezone.utc)

# Values the browser must never see. Each is unlikely to turn up by chance.
HIDDEN = {"luck": 731337, "talent": 731338, "fertility": 731339}
SEED, STEP = 987654321, 8642097
LIFE = {"child_seconds": 5551231, "adult_seconds": 5551232, "elder_seconds": 5551233}
ROLLED = "breakthrough"  # as running_trip() stores it, with doomed_at 2031-03-04
OTHER_NAME = "Strangerblob"
OTHER_POINTS = 8675309
# The other player's trip: its own doom and roll.
OTHER_DOOMED_AT = datetime(2047, 7, 9)
OTHER_ROLLED = "wipeout-of-the-stranger"
# A date as JSON (HTTP date) or as text (ISO) would show it. Neither form can be
# part of a random ObjectId, as "2031" alone could.
DATE_FORMS = ["Mar 2031", "2031-03-04", "Jul 2047", "2047-07-09"]

SECRET_KEYS = ["hidden", "seed", "step", "doomed_at", "rolled", "password_hash"]
SECRET_VALUES = [
    *(str(value) for value in HIDDEN.values()),
    str(SEED),
    str(STEP),
    *(str(value) for value in LIFE.values()),
    *DATE_FORMS,
    ROLLED,
    OTHER_ROLLED,
    OTHER_NAME,
    str(OTHER_POINTS),
]
HIDDEN_STATS = set(HIDDEN)


def secret_blob(world_id, name, **fields):
    """A blob as the engine stores it, with every field the browser must not get."""
    return {
        "name": name,
        "hidden": dict(HIDDEN),
        "life": dict(LIFE),
        "mutations": ["luck", "speed", "talent", "hue", "fertility"],
        "world_id": world_id,
        "genes": {"hue": 120},
        "life_stage": "adult",
        "alive": True,
        "born_at": START,
        "location": "home",
        "stats_now": {"strength": 12, "speed": 10, "health": 10, "stamina": 10},
        "health_now": 10,
        "fatigue": 0,
        "stats_history": [
            {
                "at": START,
                "expedition_id": ObjectId(),
                "stats": {"strength": 11, **HIDDEN},
            }
        ],
        "friends": [],
        **fields,
    }


def other_player(db):
    """A second player with a world, a blob, a running trip and an action of their own."""
    user_id = db.users.insert_one(
        {"username": "stranger", "password_hash": "other-hash-5f2b9c"}
    ).inserted_id
    world_id = db.worlds.insert_one(
        {
            "user_id": user_id,
            "status": "active",
            "seed": SEED,
            "step": STEP,
            "deity_points": OTHER_POINTS,
            "love_pool": 3,
            "love_cap": 5,
        }
    ).inserted_id
    blob_id = db.blobs.insert_one(secret_blob(world_id, OTHER_NAME)).inserted_id
    running_trip(
        db,
        world_id,
        {"_id": blob_id},
        doomed_at=OTHER_DOOMED_AT,
        rolled=OTHER_ROLLED,
    )
    action_id = db.actions.insert_one(
        {
            "user_id": user_id,
            "world_id": world_id,
            "type": "give_love",
            "payload": {"blob_id": blob_id, "amount": 1},
            "created_at": START,
            "status": "done",
            "reason": None,
            "handled_at": START,
        }
    ).inserted_id
    db.events.insert_one(
        {
            "world_id": world_id,
            "at": START + timedelta(minutes=1),
            "type": "born",
            "blob_ids": [blob_id],
            "detail": None,
        }
    )
    return {"user": user_id, "world": world_id, "blob": blob_id, "action": action_id}


def hub_world(db, signup):
    """The signed-in player's world with every forbidden field, and the other player's.

    Pip is at home, Mo waits at a checkpoint on a running trip, and the player has a
    handled give_love action for Pip. One news event names the other player's blob.
    """
    signup()
    user = db.users.find_one({"username": "godzilla"})
    db.actions.update_many({}, {"$set": {"status": "done"}})
    db.config.insert_one(CONFIG)
    world_id = db.worlds.insert_one(
        {
            "user_id": user["_id"],
            "status": "active",
            "created_at": START,
            "seed": SEED,
            "step": STEP,
            "love_pool": 4,
            "love_cap": 5,
            "deity_points": 2,
            "capacity": 8,
        }
    ).inserted_id
    other = other_player(db)
    pip = db.blobs.insert_one(secret_blob(world_id, "Pip")).inserted_id
    mo = db.blobs.insert_one(secret_blob(world_id, "Mo")).inserted_id
    running_trip(db, world_id, {"_id": mo})  # its doom and roll: 2031, breakthrough
    action = db.actions.insert_one(
        {
            "user_id": user["_id"],
            "world_id": world_id,
            "type": "give_love",
            "payload": {"blob_id": pip, "amount": 1},
            "created_at": START,
            "status": "done",
            "reason": None,
            "handled_at": START,
        }
    ).inserted_id
    db.events.insert_many(
        [
            {
                "world_id": world_id,
                "at": START + timedelta(minutes=minute),
                "type": kind,
                "blob_ids": ids,
                "detail": detail,
            }
            for minute, kind, ids, detail in [
                (1, "born", [pip], None),
                (2, "befriended", [pip, mo], None),
                (3, "expedition_left", [mo], WOODS),
                # Never written by the engine, but if it were, the other player's
                # blob must still not be looked up from this world.
                (4, "befriended", [pip, other["blob"]], None),
            ]
        ]
    )
    return {
        "user": user,
        "world": world_id,
        "pip": pip,
        "mo": mo,
        "action": action,
        "other": other,
    }


def hub_routes(ids):
    """Every route the Meadow page or its buttons read, for this player's world."""
    return [
        "/",
        "/meadow/state",
        "/family",
        "/news",
        f"/news/earlier?before={quote((START + timedelta(minutes=5)).isoformat())}",
        "/expeditions/map",
        f"/expeditions/plan/{ids['pip']}?biome={WOODS}",
        f"/expeditions/plan/{ids['mo']}",
        "/deity",
        f"/blobs/{ids['pip']}/stats-history",
        f"/actions/{ids['action']}",
    ]


def every_mutations_list(value):
    """Each `mutations` list anywhere in a JSON answer."""
    if isinstance(value, dict):
        for key, inner in value.items():
            if key == "mutations":
                yield inner
            else:
                yield from every_mutations_list(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from every_mutations_list(inner)


def json_of(response):
    """A route's JSON, or for the Meadow page the JSON it hands its scripts."""
    if response.is_json:
        return response.get_json()
    page = response.get_data(as_text=True)
    return json.loads(page.split('id="meadow-data">')[1].split("</script>")[0])


class _Buttons(HTMLParser):
    """Every attribute of every button on the page, as (name, value) pairs."""

    def __init__(self):
        super().__init__()
        self.found = set()

    def handle_starttag(self, tag, attrs):
        if tag == "button":
            self.found.update(attrs)


# The hub


def test_the_meadow_has_a_button_for_every_page(client, db, signup):
    """Profile, speed, love, the blob list, deity points and Achievements; Map, Family,
    Matchmake and News. Each pop-up's script is loaded, and the page says how to open a
    blob's card."""
    hub_world(db, signup)
    page = client.get("/").get_data(as_text=True)
    buttons = _Buttons()
    buttons.feed(page)
    for opens in ["profile", "speed-menu", "love-info", "blob-list"]:
        assert ("data-open", opens) in buttons.found, opens
        assert f'id="{opens}"' in page, opens
    for hook in [
        "data-deity-chip",
        "data-achievements",
        "data-map",
        "data-family-tree",
        "data-matchmake",
        "data-news",
    ]:
        assert (hook, None) in buttons.found or (hook, "") in buttons.found, hook
    for script in [
        "blob-card.js",
        "family-tree.js",
        "news.js",
        "deity.js",
        "map.js",
        "meadow.js",
        "speed.js",
    ]:
        assert f"/static/{script}" in page, script
        assert client.get(f"/static/{script}").status_code == 200
    assert "Right-click it to see its stats." in page
    assert "Click a blob to open its card." in page  # the blob list


def test_every_route_the_hub_reads_answers_for_the_players_world(client, db, signup):
    """No button of the hub opens a broken pop-up: every route it reads answers. The
    requests it sends are checked below for blobs, and in test_speed, test_news and
    test_deity for the rest."""
    ids = hub_world(db, signup)
    for path in hub_routes(ids):
        assert client.get(path).status_code == 200, path


# Data contract section 5


def test_no_route_sends_a_field_section_5_forbids(client, db, signup):
    """Hidden stats, the seed, the step, the life lengths, a trip's doom and roll, the
    password hash and the other player's world reach no route, whole or in part."""
    ids = hub_world(db, signup)
    secrets = SECRET_VALUES + [
        ids["user"]["password_hash"],
        "other-hash-5f2b9c",
        str(ids["other"]["world"]),
        str(ids["other"]["blob"]),
    ]
    for path in hub_routes(ids):
        body = client.get(path).get_data(as_text=True)
        for secret in secrets:
            assert secret not in body, (path, secret)
        answer = json_of(client.get(path))
        text = json.dumps(answer)
        for key in SECRET_KEYS + ["life"]:
            assert f'"{key}":' not in text, (path, key)


def test_no_route_sends_a_hidden_stat_in_mutations(client, db, signup):
    """A big mutation of a hidden stat stays on the server; a visible one is shown."""
    ids = hub_world(db, signup)
    shown = []
    for path in hub_routes(ids):
        for mutations in every_mutations_list(json_of(client.get(path))):
            assert not HIDDEN_STATS & set(mutations), path
            shown.append(mutations)
    assert ["speed", "hue"] in shown  # the cards do carry the visible ones


def test_stats_history_never_carries_a_hidden_stat(client, db, signup):
    """The bio's graphs get the stats the player may see, and no hidden one."""
    ids = hub_world(db, signup)
    history = client.get(f"/blobs/{ids['pip']}/stats-history").get_json()["history"]
    text = json.dumps(history)
    assert "strength" in text
    for stat in HIDDEN_STATS:
        assert stat not in text


# The other player's world


def snapshot(db):
    """Everything stored, to show a refused request changed nothing.

    Except `users.last_seen_at`: every request from a logged-in player updates it
    (data contract, `users`), a refused one too. Every other field is compared.
    """
    stored = {
        name: sorted(db[name].find(), key=lambda doc: str(doc["_id"]))
        for name in ["users", "worlds", "blobs", "actions", "expeditions", "events"]
    }
    for user in stored["users"]:
        user.pop("last_seen_at", None)
    return stored


def test_another_players_blob_or_action_is_not_found_and_nothing_changes(
    client, db, signup
):
    """Every route that takes an id answers 404 for the other player's blob or action,
    and stores nothing."""
    ids = hub_world(db, signup)
    blob, action = ids["other"]["blob"], ids["other"]["action"]
    before = snapshot(db)
    requests = [
        client.post(f"/blobs/{blob}/love"),
        client.post(f"/blobs/{blob}/name", json={"name": "Mine"}),
        client.get(f"/blobs/{blob}/stats-history"),
        client.get(f"/expeditions/plan/{blob}?biome={WOODS}"),
        client.get(f"/actions/{action}"),
    ]
    for response in requests:
        assert response.status_code == 404, response.request.path
        for secret in [OTHER_NAME, str(OTHER_POINTS), "731337"]:
            assert secret not in response.get_data(as_text=True)
    assert snapshot(db) == before


def test_another_players_blob_in_a_request_body_is_refused(client, db, signup):
    """The requests that name a blob in their body refuse the other player's blob."""
    ids = hub_world(db, signup)
    blob = str(ids["other"]["blob"])
    own = str(ids["pip"])
    before = snapshot(db)
    requests = [
        client.post(
            "/expeditions/send", json={"blob_id": blob, "biome": WOODS, "checkpoint": 1}
        ),
        client.post(
            "/expeditions/choice", json={"blob_id": blob, "choice": "come_home"}
        ),
        client.post("/deity/matchmake", json={"blob_a": own, "blob_b": blob}),
        client.post("/deity/matchmake", json={"blob_a": blob, "blob_b": own}),
        client.post("/deity/make_beloved", json={"blob_id": blob}),
    ]
    for response in requests:
        assert response.status_code == 400, response.request.path
    assert snapshot(db) == before


def test_the_same_requests_work_for_the_players_own_blob(client, db, signup):
    """The refusals above come from whose blob it is, not from a broken request."""
    ids = hub_world(db, signup)
    pip, mo = ids["pip"], ids["mo"]
    answers = {
        "love": client.post(f"/blobs/{pip}/love"),
        "name": client.post(f"/blobs/{pip}/name", json={"name": "Mine"}),
        "stats-history": client.get(f"/blobs/{pip}/stats-history"),
        "plan": client.get(f"/expeditions/plan/{pip}?biome={WOODS}"),
        "action": client.get(f"/actions/{ids['action']}"),
        "send": client.post(
            "/expeditions/send",
            json={"blob_id": str(pip), "biome": WOODS, "checkpoint": 1},
        ),
        "choice": client.post(
            "/expeditions/choice", json={"blob_id": str(mo), "choice": "come_home"}
        ),
        "matchmake": client.post(
            "/deity/matchmake", json={"blob_a": str(pip), "blob_b": str(mo)}
        ),
        "beloved": client.post("/deity/make_beloved", json={"blob_id": str(pip)}),
    }
    reads = {"stats-history", "plan", "action"}
    for name, response in answers.items():
        assert response.status_code == (200 if name in reads else 202), name
    asked = db.actions.count_documents(
        {"user_id": ids["user"]["_id"], "status": "pending"}
    )
    assert asked == len(answers) - len(reads)
