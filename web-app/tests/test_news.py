"""The news: a sentence for each event since the player last opened News."""

from datetime import datetime, timedelta, timezone

import pytest
from bson import ObjectId

from app.news import SHOWN_TYPES, sentence, why

START = datetime(2026, 1, 1, tzinfo=timezone.utc)
PIP, FERN, MOSS, WILD = ObjectId(), ObjectId(), ObjectId(), ObjectId()
NAMES = {PIP: "Pip", FERN: "Fern", MOSS: "Moss", WILD: "Burr"}


def event(kind, ids=(), detail=None, minutes=0, world_id=None):
    """An event as the engine stores it, `minutes` after the start."""
    return {
        "world_id": world_id,
        "at": START + timedelta(minutes=minutes),
        "type": kind,
        "blob_ids": list(ids),
        "detail": detail,
    }


@pytest.mark.parametrize(
    "kind, ids, detail, expected",
    [
        ("born", [MOSS, PIP, FERN], None, "Moss was born to Pip and Fern."),
        ("born", [MOSS], None, "Moss was born."),
        ("grew_up", [MOSS], "adult", "Moss grew up."),
        ("grew_up", [PIP], "elder", "Pip is getting old."),
        ("died", [FERN], "old_age", "Fern died of old age."),
        ("died", [FERN], "expedition", "Fern died on an expedition."),
        ("died", [FERN], None, "Fern died."),
        ("befriended", [PIP, FERN], None, "Pip and Fern became acquaintances."),
        (
            "friendship_grew",
            [PIP, FERN],
            "close_friends",
            "Pip and Fern became close friends.",
        ),
        (
            "friendship_ended",
            [PIP, FERN],
            None,
            "The friendship between Pip and Fern has ended.",
        ),
        (
            "love_level_changed",
            [PIP],
            "cared_for",
            "Pip's love level is now Cared for.",
        ),
        (
            "expedition_left",
            [PIP],
            "whispering_woods",
            "Pip set off for the Whispering Woods.",
        ),
        (
            "expedition_returned",
            [PIP],
            "came_home",
            "Pip came home from its expedition.",
        ),
        (
            "expedition_returned",
            [PIP, WILD],
            "wild_mate",
            "Pip came home from its expedition with Burr, a wild mate.",
        ),
        (
            "expedition_returned",
            [PIP],
            "died",
            "Pip did not come back from its expedition.",
        ),
        ("rank_up", [PIP], "grandmaster", "Pip reached the rank of Grandmaster."),
        (
            "evolved_stat_gained",
            [PIP],
            "heat_resistance",
            "Pip gained a new stat: heat resistance.",
        ),
        (
            "achievement",
            [],
            "first_old_age_death",
            "You earned an achievement: The first death of old age.",
        ),
        ("world_ended", [], None, "Every blob has died, so your world has ended."),
    ],
)
def test_every_event_type_has_a_sentence(kind, ids, detail, expected):
    """Each of the contract's 13 types reads as a plain sentence with the blobs' names."""
    assert sentence(event(kind, ids, detail), NAMES) == expected


def test_a_blob_without_a_name_and_an_unknown_type_still_read():
    """A missing name is "A blob", and a type the page does not know never breaks it."""
    assert sentence(event("died", [ObjectId()], "old_age"), NAMES) == (
        "A blob died of old age."
    )
    assert sentence(event("befriended", [PIP]), NAMES) == (
        "Pip and A blob became acquaintances."
    )
    assert sentence(event("volcano", [PIP]), NAMES) == (
        "Something happened in your Meadow."
    )


TRIP_CASES = [
    ("checkpoint_reached", [PIP], "2:grew", "Pip reached checkpoint 2."),
    (
        "checkpoint_reached",
        [PIP],
        "3:breakthrough",
        "Pip reached checkpoint 3 and had a breakthrough.",
    ),
    ("checkpoint_reached", [PIP], "1:died", "Pip died at checkpoint 1."),
    ("checkpoint_reached", [PIP], None, "Pip reached a checkpoint."),
]


@pytest.mark.parametrize("kind, ids, detail, expected", TRIP_CASES)
def test_a_checkpoint_has_a_sentence(kind, ids, detail, expected):
    """The checkpoint's number and its result, from a detail such as `2:grew`."""
    assert sentence(event(kind, ids, detail), NAMES) == expected


def test_a_trip_shows_only_its_latest_line(client, db, signup):
    """Setting off and every checkpoint fold into the newest line of that trip."""
    _, world_id = news_world(db, signup)
    db.events.delete_many({})
    db.events.insert_many(
        [
            event("expedition_left", [PIP], "whispering_woods", 1, world_id),
            event("checkpoint_reached", [PIP], "1:grew", 2, world_id),
            event("expedition_returned", [PIP], "came_home", 3, world_id),
            event("expedition_left", [PIP], "whispering_woods", 4, world_id),
            event("checkpoint_reached", [PIP], "1:grew", 5, world_id),
            event("rank_up", [PIP], "veteran", 6, world_id),
            event("checkpoint_reached", [PIP], "2:grew", 7, world_id),
        ]
    )
    fresh = client.get("/news").get_json()["fresh"]
    assert [(item["group"], item["text"]) for item in fresh] == [
        ("expeditions", "Pip reached checkpoint 2."),
        ("growth", "Pip reached the rank of Veteran."),
        ("expeditions", "Pip came home from its expedition."),
    ]
    assert client.get("/meadow/state").get_json()["news_new"] == 3


def test_a_trip_that_ended_in_death_shows_only_the_death(client, db, signup):
    """The death is under Births and deaths. Expeditions has no line for that trip."""
    _, world_id = news_world(db, signup)
    db.events.delete_many({})
    db.events.insert_many(
        [
            event("expedition_left", [FERN], "whispering_woods", 1, world_id),
            event("checkpoint_reached", [FERN], "1:grew", 2, world_id),
            event("died", [FERN], "expedition", 3, world_id),
            event("expedition_returned", [FERN], "died", 3.5, world_id),
            event("expedition_left", [PIP], "sunscorch_desert", 4, world_id),
            event("checkpoint_reached", [PIP], "1:died", 5, world_id),
            event("died", [PIP], "expedition", 5.5, world_id),
        ]
    )
    fresh = client.get("/news").get_json()["fresh"]
    assert [(item["group"], item["text"]) for item in fresh] == [
        ("family", "Pip died on an expedition."),
        ("family", "Fern died on an expedition."),
    ]


def test_every_line_names_its_group_and_the_groups_come_in_order(client, db, signup):
    """Five groups, and each kind of news lands in the right one."""
    _, world_id = news_world(db, signup)
    db.events.insert_one(event("evolved_stat_gained", [PIP], "regen", 5, world_id))
    news = client.get("/news").get_json()
    assert [group["title"] for group in news["groups"]] == [
        "Expeditions",
        "Births and deaths",
        "Friendships",
        "Ranks and stats",
        "Achievements and deity points",
    ]
    assert [item["group"] for item in news["fresh"]] == [
        "growth",
        "deity",
        "family",
        "friends",
    ]
    keys = {group["key"] for group in news["groups"]}
    assert all(item["group"] in keys for item in news["fresh"])


def test_earlier_news_goes_back_from_a_given_time(client, db, signup):
    """Only lines before the time asked for, newest first, and never growing up."""
    news_world(db, signup)
    before = (START + timedelta(minutes=4)).isoformat()
    older = client.get("/news/earlier", query_string={"before": before}).get_json()
    assert [item["text"] for item in older["earlier"]] == [
        "Fern died of old age.",
        "Pip and Fern became acquaintances.",
    ]
    everything = client.get("/news/earlier").get_json()["earlier"]
    assert len(everything) == 3
    assert client.get("/news/earlier?before=soon").status_code == 400


def test_earlier_news_needs_a_login_and_a_world(client, signup):
    """A visitor goes to the login page. A player with no world gets not found."""
    assert client.get("/news/earlier").status_code == 302
    signup()
    assert client.get("/news/earlier").status_code == 404


def news_world(db, signup):
    """A signed-up player with a world, its blobs, and some news over five minutes."""
    signup()
    user = db.users.find_one()
    world_id = db.worlds.insert_one(
        {"user_id": user["_id"], "status": "active", "seed": 987654321}
    ).inserted_id
    for blob_id, name, alive in [(PIP, "Pip", True), (FERN, "Fern", False)]:
        db.blobs.insert_one(
            {
                "_id": blob_id,
                "world_id": world_id,
                "name": name,
                "alive": alive,
                "life_stage": "adult",
                "genes": {"hue": 120},
                "hidden": {"luck": 31337},
                "stats_now": {"strength": 4242},
            }
        )
    db.events.insert_many(
        [
            event("befriended", [PIP, FERN], minutes=1, world_id=world_id),
            event("grew_up", [PIP], "elder", minutes=2, world_id=world_id),
            event("died", [FERN], "old_age", minutes=3, world_id=world_id),
            event("achievement", [], "new_generation", minutes=4, world_id=world_id),
        ]
    )
    return user, world_id


def test_news_is_newest_first_and_leaves_out_growing_up(client, db, signup):
    """Everything is new before News is first opened. Growing up is not news."""
    news_world(db, signup)
    news = client.get("/news").get_json()
    assert [item["text"] for item in news["fresh"]] == [
        "You earned an achievement: A new generation.",
        "Fern died of old age.",
        "Pip and Fern became acquaintances.",
    ]
    assert news["earlier"] == []
    assert news["seen_until"] == (START + timedelta(minutes=4)).isoformat()


def test_each_line_draws_the_blobs_it_is_about(client, db, signup):
    """A friendship draws both blobs, a death draws one, an achievement none.

    A dead blob is marked gone, so the page can grey it out.
    """
    news_world(db, signup)
    fresh = client.get("/news").get_json()["fresh"]
    assert fresh[0]["blobs"] == []
    assert fresh[1]["blobs"] == [{"genes": {"hue": 120}, "gone": True}]
    assert [blob["gone"] for blob in fresh[2]["blobs"]] == [False, True]


def test_news_sends_nothing_private(client, db, signup):
    """Hidden stats, other stats and the seed stay on the server."""
    news_world(db, signup)
    body = client.get("/news").get_data(as_text=True)
    for secret in ["31337", "4242", "987654321", "hidden", "stats_now"]:
        assert secret not in body


def test_only_the_players_own_world(client, db, signup):
    """Another world's events, and its blobs' names, never appear."""
    other = db.worlds.insert_one({"user_id": ObjectId(), "status": "active"})
    stranger = db.blobs.insert_one({"world_id": other.inserted_id, "name": "Zed"})
    _, world_id = news_world(db, signup)
    db.events.insert_many(
        [
            event("died", [stranger.inserted_id], "old_age", 9, other.inserted_id),
            event("rank_up", [stranger.inserted_id], "master", 9, world_id),
        ]
    )
    texts = [item["text"] for item in client.get("/news").get_json()["fresh"]]
    assert "Zed" not in " ".join(texts)
    assert texts[0] == "A blob reached the rank of Master."
    assert len(texts) == 4


def test_opening_news_marks_it_seen_and_clears_the_badge(client, db, signup):
    """After marking, the count is 0 and the pop-up shows the older lines instead."""
    user, _ = news_world(db, signup)
    assert client.get("/meadow/state").get_json()["news_new"] == 3
    until = client.get("/news").get_json()["seen_until"]
    assert client.post("/news/seen", json={"until": until}).status_code == 204
    stored = db.users.find_one({"_id": user["_id"]})["news_seen_at"]
    assert stored.replace(tzinfo=timezone.utc) == START + timedelta(minutes=4)
    assert client.get("/meadow/state").get_json()["news_new"] == 0
    news = client.get("/news").get_json()
    assert news["fresh"] == []
    assert news["seen_until"] is None
    assert len(news["earlier"]) == 3


def test_only_events_after_news_seen_at_are_new(client, db, signup):
    """An event the engine adds after the player looked is new again."""
    user, world_id = news_world(db, signup)
    db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {"news_seen_at": START + timedelta(minutes=3)}},
    )
    db.events.insert_one(event("rank_up", [PIP], "veteran", 5, world_id))
    news = client.get("/news").get_json()
    assert [item["text"] for item in news["fresh"]] == [
        "Pip reached the rank of Veteran.",
        "You earned an achievement: A new generation.",
    ]
    assert client.get("/meadow/state").get_json()["news_new"] == 2


def test_seen_never_moves_back_or_past_now(client, db, signup):
    """An older time changes nothing, and a time in the future is cut to now."""
    user, _ = news_world(db, signup)
    later = START + timedelta(minutes=4)
    db.users.update_one({"_id": user["_id"]}, {"$set": {"news_seen_at": later}})
    client.post("/news/seen", json={"until": START.isoformat()})
    stored = db.users.find_one({"_id": user["_id"]})["news_seen_at"]
    assert stored.replace(tzinfo=timezone.utc) == later
    future = datetime.now(timezone.utc) + timedelta(days=365)
    client.post("/news/seen", json={"until": future.isoformat()})
    stored = db.users.find_one({"_id": user["_id"]})["news_seen_at"]
    assert stored.replace(tzinfo=timezone.utc) < future - timedelta(days=300)


def test_seen_needs_a_time(client, db, signup):
    """A missing or broken time is refused and changes nothing."""
    user, _ = news_world(db, signup)
    assert client.post("/news/seen", json={}).status_code == 400
    assert client.post("/news/seen", json={"until": "soon"}).status_code == 400
    assert db.users.find_one({"_id": user["_id"]}).get("news_seen_at") is None


def test_marking_seen_touches_only_the_players_own_account(client, db, signup):
    """Another player's news_seen_at stays as it was."""
    other = db.users.insert_one({"username": "other", "news_seen_at": None})
    news_world(db, signup)
    client.post("/news/seen", json={"until": START.isoformat()})
    assert db.users.find_one({"_id": other.inserted_id})["news_seen_at"] is None


def test_home_page_shows_the_count_on_the_news_button(client, db, signup):
    """The badge starts with the number of new events."""
    news_world(db, signup)
    page = client.get("/").get_data(as_text=True)
    assert 'aria-label="News, 3 new"' in page
    assert "news.js" in page


def test_news_needs_a_login_and_a_world(client, signup):
    """A visitor goes to the login page. A player with no world gets not found."""
    assert client.get("/news").status_code == 302
    assert client.post("/news/seen", json={}).status_code == 302
    signup()
    assert client.get("/news").status_code == 404


def test_every_shown_type_is_a_contract_event_type():
    """The shown list only names types the contract has, and leaves out two."""
    contract = set(
        "born grew_up died befriended friendship_grew friendship_ended "
        "love_level_changed expedition_left expedition_returned "
        "checkpoint_reached rank_up evolved_stat_gained achievement "
        "world_ended".split()
    )
    assert set(SHOWN_TYPES) == contract - {"grew_up", "love_level_changed"}


def test_a_mishap_says_the_blob_died_and_gives_a_silly_reason_under_it():
    """ "Pip died.", then the reason as its own sentence, the same every time."""
    died = {**event("died", [PIP], "mishap"), "_id": ObjectId("0" * 24)}
    assert sentence(died, NAMES) == "Pip died."
    assert why(died) == "Dared a frog to a jumping contest and jumped off a cliff."
    assert why(died) == why(dict(died))


def test_a_mishap_of_an_unknown_blob_still_reads():
    """A blob with no name is "A blob" here too."""
    died = {**event("died", [ObjectId()], "mishap"), "_id": ObjectId()}
    assert sentence(died, NAMES) == "A blob died."
    assert why(died)


def test_only_a_mishap_gets_a_reason():
    """Old age and expedition deaths read as before, with nothing under them."""
    assert sentence(event("died", [PIP], "old_age"), NAMES) == "Pip died of old age."
    assert sentence(event("died", [PIP], "expedition"), NAMES) == (
        "Pip died on an expedition."
    )
    for kind, detail in [("died", "old_age"), ("died", "expedition"), ("born", None)]:
        assert why(event(kind, [PIP], detail)) is None


def test_the_news_sends_the_reason_with_a_mishap_line(client, db, signup):
    """GET /news gives a mishap death its `why`, and every other line None."""
    _, world_id = news_world(db, signup)
    db.events.insert_one(
        {
            **event("died", [PIP], "mishap", minutes=5, world_id=world_id),
            "_id": ObjectId("0" * 24),
        }
    )
    fresh = client.get("/news").get_json()["fresh"]
    assert fresh[0]["text"] == "Pip died."
    assert fresh[0]["why"] == (
        "Dared a frog to a jumping contest and jumped off a cliff."
    )
    assert fresh[0]["group"] == "family"
    assert all(item["why"] is None for item in fresh[1:])
