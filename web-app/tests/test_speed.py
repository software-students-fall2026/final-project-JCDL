"""The speed button: the chip, its menu, the request, and the pace it sets."""

from app.speed import label, speed_menu, world_speed
from app.world import love_refill
from tests.test_expedition import CONFIG, WOODS
from tests.test_expedition import own_world as world_with_trips
from tests.test_world import make_world


def own_world(db, signup, **fields):
    """Sign up and give the new player a world with the given fields."""
    signup()
    user = db.users.find_one({"username": "godzilla"})
    world_id = make_world(db, user["_id"])
    if fields:
        db.worlds.update_one({"_id": world_id}, {"$set": fields})
    return world_id


def test_labels_read_like_a_multiplier():
    """Whole speeds have no decimals; others keep theirs."""
    assert label(300) == "300x"
    assert label(1.5) == "1.5x"


def test_a_world_with_no_speed_runs_at_the_config_default(app, db):
    """Null means config time.speed, and 1 before the engine stores its config."""
    with app.app_context():
        assert world_speed({}) == 1
        db.config.insert_one({"_id": "config", "time": {"speed": 4}})
        assert world_speed({"speed": None}) == 4
        assert world_speed({"speed": 60}) == 60


def test_the_menu_marks_the_current_speed(app, db):
    """Choices come from config, with the world's own speed pressed."""
    db.config.insert_one(
        {"_id": "config", "time": {"speed": 1, "speed_choices": [1, 10, 100]}}
    )
    with app.app_context():
        menu = speed_menu({"speed": 10})
    assert menu["label"] == "10x"
    assert [(c["label"], c["current"]) for c in menu["choices"]] == [
        ("1x", False),
        ("10x", True),
        ("100x", False),
    ]


def test_the_meadow_shows_the_chip_and_menu(client, db, signup):
    """The chip in the top right shows the speed; the menu lists the defaults."""
    own_world(db, signup, speed=300)
    page = client.get("/").get_data(as_text=True)
    assert "data-speed-chip" in page
    assert "Game speed: 300x" in page
    for speed in (1, 4, 60, 300):
        assert f'data-speed="{speed}"' in page
    assert 'data-speed="300" aria-pressed="true"' in page
    assert "speed.js" in page


def test_picking_a_speed_queues_a_set_speed_action(client, db, signup):
    """The web app only adds the action; the engine judges and applies it."""
    world_id = own_world(db, signup)
    response = client.post("/world/speed", json={"speed": 60})
    assert response.status_code == 202
    action = db.actions.find_one({"type": "set_speed"})
    assert str(action["_id"]) == response.get_json()["action_id"]
    assert action["world_id"] == world_id
    assert action["payload"] == {"speed": 60}
    assert action["status"] == "pending"
    assert "speed" not in db.worlds.find_one({"_id": world_id})


def test_a_speed_that_is_not_offered_is_refused(client, db, signup):
    """Anything but one of the choices never reaches the engine."""
    own_world(db, signup)
    for body in ({"speed": 2}, {"speed": "60"}, {"speed": True}, {}, None):
        assert client.post("/world/speed", json=body).status_code == 400
    assert db.actions.count_documents({"type": "set_speed"}) == 0


def test_no_world_means_no_speed(client, signup):
    """A player with no world yet has nothing to speed up."""
    signup()
    assert client.post("/world/speed", json={"speed": 60}).status_code == 404


def test_the_speed_needs_a_login(client):
    """Only a signed-in player can change a speed."""
    response = client.post("/world/speed", json={"speed": 60})
    assert response.status_code in (302, 401)


def test_the_love_bar_fills_at_the_worlds_speed(app, db):
    """The world's own speed wins over the config default."""
    db.config.insert_one(
        {"_id": "config", "love": {"refill_per_hour": 60}, "time": {"speed": 1}}
    )
    with app.app_context():
        slow = love_refill({"love_pool": 0, "love_cap": 60})
        fast = love_refill({"love_pool": 0, "love_cap": 60, "speed": 60})
    assert slow["per_minute"] == 1.0
    assert fast["per_minute"] == 60.0
    assert fast["seconds_to_full"] == 60


def test_trip_times_read_at_the_worlds_speed(client, db, signup):
    """The stats check's times shrink with the world's own speed."""
    world_id, pip = world_with_trips(db, signup, checkpoint_visits={WOODS: [1, 0, 0]})
    url = f"/expeditions/plan/{pip['_id']}?biome={WOODS}"
    default = client.get(url).get_json()["destinations"][1]["about_seconds"]
    db.worlds.update_one({"_id": world_id}, {"$set": {"speed": 20}})
    fast = client.get(url).get_json()["destinations"][1]["about_seconds"]
    # CONFIG runs at speed 2, so speed 20 is ten times as fast.
    assert CONFIG["time"]["speed"] == 2
    assert fast == round(default / 10)
