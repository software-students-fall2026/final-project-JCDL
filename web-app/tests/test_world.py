"""Each player asks for their own world and sees only that world."""

from datetime import datetime, timezone
from html.parser import HTMLParser

from bson import ObjectId

from app.world import love_refill, meadow_hud, stage_blobs


def make_world(db, user_id):
    """A world as the engine would store it, with the fields that must stay private."""
    world_id = db.worlds.insert_one(
        {
            "user_id": user_id,
            "status": "active",
            "created_at": datetime(2026, 1, 1, tzinfo=timezone.utc),
            "seed": 987654321,
            "step": 4242,
        }
    ).inserted_id
    for name in ["Pip", "Mo", "Bea", "Zed"]:
        db.blobs.insert_one(
            {
                "world_id": world_id,
                "name": name,
                "alive": True,
                "life_stage": "adult",
                "location": "home",
                "born_at": datetime(2026, 1, 1, tzinfo=timezone.utc),
                "hidden": {"luck": 31337},
            }
        )
    return world_id


def test_signup_requests_a_world(db, signup):
    """Signup requests a world."""
    signup()
    user = db.users.find_one({"username": "godzilla"})
    action = db.actions.find_one()
    assert db.actions.count_documents({}) == 1
    assert action["user_id"] == user["_id"]
    assert action["world_id"] is None
    assert action["type"] == "create_world"
    assert action["payload"] == {}
    assert action["status"] == "pending"
    assert action["reason"] is None
    assert action["handled_at"] is None
    assert action["created_at"] is not None


def test_web_app_never_writes_worlds(db, signup):
    """Web app never writes worlds."""
    signup()
    assert db.worlds.count_documents({}) == 0


def test_waiting_page_while_pending(client, signup):
    """Waiting page while pending."""
    signup()
    page = client.get("/").data
    assert b"Your world is being made" in page
    assert b"window.location.reload" in page  # looks again until the founders arrive


def test_start_world_does_not_duplicate_pending(client, db, signup):
    """Start world does not duplicate pending."""
    signup()
    client.post("/world/new")
    assert db.actions.count_documents({"type": "create_world"}) == 1


def test_start_world_after_rejection(client, db, signup):
    """Start world after rejection."""
    signup()
    db.actions.update_many({}, {"$set": {"status": "rejected"}})
    assert b"Start a world" in client.get("/").data
    response = client.post("/world/new")
    assert response.headers["Location"] == "/"
    assert db.actions.count_documents({"status": "pending"}) == 1


def test_no_request_when_world_active(client, db, signup):
    """No request when world active."""
    signup()
    user = db.users.find_one()
    db.actions.update_many({}, {"$set": {"status": "done"}})
    make_world(db, user["_id"])
    client.post("/world/new")
    assert db.actions.count_documents({"status": "pending"}) == 0


def test_shows_own_world_only(client, db, signup):
    """Shows own world only."""
    make_world(db, ObjectId())  # someone else's world
    db.blobs.update_many({}, {"$set": {"name": "Stranger"}})
    signup()
    user = db.users.find_one()
    make_world(db, user["_id"])
    page = client.get("/").data
    assert b"Your Meadow" in page
    for name in [b"Pip", b"Mo", b"Bea", b"Zed"]:
        assert name in page
    assert b"Stranger" not in page


def test_private_fields_never_reach_page(client, db, signup):
    """Private fields never reach page."""
    signup()
    user = db.users.find_one()
    make_world(db, user["_id"])
    page = client.get("/").data
    for secret in [user["password_hash"].encode(), b"987654321", b"4242", b"31337"]:
        assert secret not in page


def test_loading_world_updates_last_seen(client, db, signup):
    """Loading world updates last seen."""
    signup()
    user = db.users.find_one()
    old = datetime(2020, 1, 1, tzinfo=timezone.utc)
    db.users.update_one({"_id": user["_id"]}, {"$set": {"last_seen_at": old}})
    make_world(db, user["_id"])
    client.get("/")
    seen = db.users.find_one()["last_seen_at"]
    assert seen.replace(tzinfo=timezone.utc) > old


def test_stage_shows_real_genes_of_blobs_at_home(client, db, signup):
    """The stage draws the player's own blobs at home from their stored genes."""
    signup()
    user = db.users.find_one()
    make_world(db, user["_id"])
    genes = {
        "hue": 271,
        "eyes": 3,
        "legs": 4,
        "spikes": 7,
        "shape": "dome",
        "element": "frost",
    }
    db.blobs.update_one({"name": "Pip"}, {"$set": {"genes": genes}})
    db.blobs.update_one({"name": "Zed"}, {"$set": {"location": "quest"}})
    page = client.get("/").data.decode()
    assert '"hue": 271' in page and '"element": "frost"' in page
    assert "const real = null;" not in page
    real = page.split("const real = ")[1].split(";")[0]
    assert '"Pip"' in real and '"Zed"' not in real


def test_stage_blobs_sends_only_what_drawing_needs():
    """Only name, genes and life stage reach the stage, never hidden stats."""
    blobs = [
        {
            "_id": 1,
            "name": "Pip",
            "genes": {"hue": 5},
            "life_stage": "child",
            "location": "home",
            "hidden": {"luck": 1},
            "stats_now": {"strength": 3},
        },
        {"_id": 2, "name": "Mo", "life_stage": "adult", "location": "home"},
        {
            "_id": 3,
            "name": "Bea",
            "genes": {},
            "life_stage": "elder",
            "location": "quest",
        },
    ]
    assert stage_blobs(blobs) == [
        {"id": "1", "name": "Pip", "genes": {"hue": 5}, "life_stage": "child"},
        {"id": "2", "name": "Mo", "genes": {}, "life_stage": "adult"},
    ]


def test_no_world_means_no_stage_blobs(client, signup):
    """Before a world exists the home stage stays empty, without random blobs."""
    signup()
    assert "const real = [];" in client.get("/").data.decode()


def test_meadow_corners_show_the_worlds_numbers(client, db, signup):
    """The Meadow shows the love pool, the room taken, deity points and the profile."""
    signup()
    user = db.users.find_one()
    world_id = make_world(db, user["_id"])
    db.worlds.update_one(
        {"_id": world_id},
        {"$set": {"love_pool": 7.6, "love_cap": 20, "deity_points": 3, "capacity": 6}},
    )
    db.blobs.update_one({"name": "Zed"}, {"$set": {"location": "quest"}})
    page = client.get("/").data.decode()
    assert "Love pool: 7 of 20" in page  # 7.6 rounds down: only 7 can be spent
    assert "width: 38%" in page
    assert "Meadow room: 4 of 6" in page  # the blob away still has its place
    assert "3 deity points" in page
    assert "Playing as <strong>godzilla</strong>" in page


class _TopRight(HTMLParser):
    """Records, for each button in the top-right corner, its hook and the classes around it."""

    VOID = {
        "area",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "source",
        "wbr",
    }

    def __init__(self):
        super().__init__()
        self.stack = []  # class lists of the open elements inside the corner
        self.buttons = []  # (hook, own classes, enclosing classes), in page order

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get("class") or "").split()
        if not self.stack and "top-right" not in classes:
            return
        if tag == "button":
            hook = next(
                name
                for name in attrs
                if name.startswith("data-") and name != "data-open"
            )
            enclosing = [c for level in self.stack for c in level]
            self.buttons.append((hook, classes, enclosing))
        if tag not in self.VOID:
            self.stack.append(classes)

    def handle_startendtag(self, tag, attrs):
        """Self-closed tags such as the icons' <path/> open nothing."""

    def handle_endtag(self, tag):
        if self.stack and tag not in self.VOID:
            self.stack.pop()


def test_meadow_top_right_follows_the_canvas(client, db, signup):
    """Speed first, then a column: love on top, the blobs chip beside deity points, and
    the Achievements tile under deity points."""
    signup()
    make_world(db, db.users.find_one()["_id"])
    parser = _TopRight()
    parser.feed(client.get("/").data.decode())
    hooks = [hook for hook, _, _ in parser.buttons]
    assert hooks == [
        "data-speed-chip",
        "data-love-chip",
        "data-room-chip",
        "data-deity-chip",
        "data-achievements",
    ]
    found = {hook: (own, enclosing) for hook, own, enclosing in parser.buttons}
    assert "hud-stack" not in found["data-speed-chip"][1]
    assert "hud-row" not in found["data-love-chip"][1]
    assert "hud-row" in found["data-room-chip"][1]
    assert "hud-col" not in found["data-room-chip"][1]
    assert "hud-col" in found["data-deity-chip"][1]
    assert "hud-col" in found["data-achievements"][1]
    assert "tile" in found["data-achievements"][0]  # a square tile now, not a pill chip


def test_meadow_room_count_has_its_own_span(client, db, signup):
    """meadow.js rewrites only the count, so the blobs chip keeps its icon."""
    signup()
    make_world(db, db.users.find_one()["_id"])
    page = client.get("/").data.decode()
    assert "<span data-room-text>4 / " in page


def test_meadow_loads_the_activities_after_the_blobs(client, db, signup):
    """activities.js finds the blobs roam() put down, so it must load after that runs,
    and it acts only on a stage marked as the Meadow."""
    signup()
    make_world(db, db.users.find_one()["_id"])
    page = client.get("/").data.decode()
    assert "/static/activities.css" in page
    assert page.index("BlobGod.roam(") < page.index("/static/activities.js")
    assert 'class="stage meadow"' in page
    for name in ["activities.js", "activities.css"]:
        assert client.get(f"/static/{name}").status_code == 200


def test_login_page_is_not_the_meadow(client):
    """Login's decorative blobs get no activities: its stage is not marked as the Meadow."""
    page = client.get("/login").data.decode()
    assert 'class="stage"' in page
    assert "meadow" not in page.split('class="stage', 1)[1].split('"', 1)[0]


def test_meadow_hud_handles_missing_numbers():
    """A world stored before these fields existed still shows a Meadow, not an error."""
    assert meadow_hud({}, []) == {
        "love_pool": 0,
        "love_cap": 0,
        "love_share": 0,
        "deity_points": 0,
        "living": 0,
        "capacity": 0,
    }


def test_love_bar_never_overflows():
    """A pool above its cap still draws a full bar, not a longer one."""
    assert meadow_hud({"love_pool": 30, "love_cap": 20}, [])["love_share"] == 100


def test_note_when_every_blob_is_away(client, db, signup):
    """With nobody at home the Meadow says so instead of looking broken."""
    signup()
    user = db.users.find_one()
    make_world(db, user["_id"])
    db.blobs.update_many({}, {"$set": {"location": "quest"}})
    assert b"Your blobs are all away from home." in client.get("/").data


def test_meadow_stops_refreshing_once_the_world_exists(client, db, signup):
    """The page only reloads itself while it waits for the founders."""
    signup()
    user = db.users.find_one()
    db.actions.update_many({}, {"$set": {"status": "done"}})
    make_world(db, user["_id"])
    assert b"window.location.reload" not in client.get("/").data


def test_room_chip_opens_the_list_of_every_blob(client, db, signup):
    """The room chip is a button that opens the list of the player's blobs."""
    signup()
    user = db.users.find_one({"username": "godzilla"})
    make_world(db, user["_id"])
    page = client.get("/").data
    assert b'data-open="blob-list"' in page
    assert b'<dialog class="popup blob-list" id="blob-list"' in page
    assert b"Click a blob to open its card." in page


def test_love_refill_uses_the_engines_pace(app, db):
    """Love refill uses the engines pace."""
    with app.app_context():
        world = {"love_pool": 2, "love_cap": 5}
        assert love_refill(world) == {"per_minute": 0.0208, "seconds_to_full": 8640}
        db.config.insert_one(
            {"_id": "config", "love": {"refill_per_hour": 12}, "time": {"speed": 300}}
        )
        assert love_refill(world) == {"per_minute": 60.0, "seconds_to_full": 3}
        assert love_refill({"love_pool": 5, "love_cap": 5})["seconds_to_full"] == 0
        db.config.update_one({}, {"$set": {"love.refill_per_hour": 0}})
        assert love_refill(world) == {"per_minute": 0.0, "seconds_to_full": None}


def test_love_bar_opens_the_refill_pop_up(client, db, signup):
    """Love bar opens the refill pop up."""
    signup()
    user = db.users.find_one({"username": "godzilla"})
    world_id = make_world(db, user["_id"])
    db.worlds.update_one({"_id": world_id}, {"$set": {"love_pool": 0, "love_cap": 5}})
    page = client.get("/").data
    assert b'data-open="love-info"' in page and b'id="love-info"' in page
    # An empty pool of the default 5 fills in 4 hours at the default pace.
    assert b'"refill": {"per_minute": 0.0208, "seconds_to_full": 14400}' in page


def end_world(db, world_id):
    """The engine's write when the last blob dies: every blob dead, the world ended."""
    db.blobs.update_many({"world_id": world_id}, {"$set": {"alive": False}})
    db.worlds.update_one(
        {"_id": world_id},
        {
            "$set": {
                "status": "ended",
                "ended_at": datetime(2026, 2, 1, tzinfo=timezone.utc),
            }
        },
    )


def test_ended_world_offers_to_start_again(client, db, signup):
    """When every blob has died the page says the world ended and offers a new one."""
    signup()
    user = db.users.find_one()
    db.actions.update_many({}, {"$set": {"status": "done"}})
    end_world(db, make_world(db, user["_id"]))
    page = client.get("/").data.decode()
    assert "Your world has ended" in page
    assert "Every blob has died, so your world has ended." in page
    assert ">Start again</button>" in page
    assert 'action="/world/new"' in page
    assert "No world yet" not in page
    assert "Your world is being made" not in page


def test_start_again_asks_for_one_new_world(client, db, signup):
    """Start again adds one create_world action, and pressing it twice adds no second."""
    signup()
    user = db.users.find_one()
    db.actions.update_many({}, {"$set": {"status": "done"}})
    end_world(db, make_world(db, user["_id"]))
    response = client.post("/world/new")
    assert response.headers["Location"] == "/"
    client.post("/world/new")
    pending = list(db.actions.find({"type": "create_world", "status": "pending"}))
    assert len(pending) == 1
    assert pending[0]["user_id"] == user["_id"]
    assert db.worlds.count_documents({}) == 1  # the web app still never writes worlds
    assert b"Your world is being made" in client.get("/").data


def test_player_who_never_had_a_world_is_not_told_it_ended(client, db, signup):
    """No world and no ended world: the first-time page, not the ended one."""
    signup()
    db.actions.update_many({}, {"$set": {"status": "rejected"}})
    page = client.get("/").data.decode()
    assert "No world yet" in page and ">Start a world</button>" in page
    assert "Your world has ended" not in page


def test_someone_elses_ended_world_is_not_the_players(client, db, signup):
    """Another player's ended world never makes this player's page say theirs ended."""
    end_world(db, make_world(db, ObjectId()))
    signup()
    db.actions.update_many({}, {"$set": {"status": "rejected"}})
    assert b"Your world has ended" not in client.get("/").data


def test_new_world_after_an_ended_one_shows_the_meadow(client, db, signup):
    """Once the new world exists, the old ended one no longer shows."""
    signup()
    user = db.users.find_one()
    db.actions.update_many({}, {"$set": {"status": "done"}})
    end_world(db, make_world(db, user["_id"]))
    make_world(db, user["_id"])
    page = client.get("/").data.decode()
    assert "Your Meadow" in page
    assert "Your world has ended" not in page


def test_meadow_state_is_gone_once_the_world_ends(client, db, signup):
    """The Meadow's poll is told not found, which makes the page draw itself again."""
    signup()
    user = db.users.find_one()
    world_id = make_world(db, user["_id"])
    assert client.get("/meadow/state").status_code == 200
    end_world(db, world_id)
    assert client.get("/meadow/state").status_code == 404
