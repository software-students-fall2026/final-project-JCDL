"""The speed button: how fast the player's own world runs.

Each world has its own speed, `worlds.speed`, or the config's `time.speed`
while that is null (data contract, `worlds` and "Changing speed"). The player
picks one of `time.speed_choices`. Like every move, that is an action: the web
app checks the request is well formed and the engine judges it, stores the
speed and rescales the world's waiting times. The page follows it through
GET /actions/<id>.

The speed changes game time only. Nothing here touches how the blobs move on
screen, which never reads it.
"""

from flask import Blueprint, abort, g, jsonify, request

from app.auth import login_required
from app.db import active_world, get_db, request_action

bp = Blueprint("speed", __name__)

# Used only until the engine has stored its config, and match its defaults.
DEFAULT_SPEED = 1
DEFAULT_CHOICES = (1, 4, 60, 300)


def time_config():
    """The engine's `time` group, or an empty one."""
    config = get_db().config.find_one({"_id": "config"}, {"time": 1}) or {}
    return config.get("time") or {}


def world_speed(world, time=None):
    """Game seconds per real second in this world: its own, or the default."""
    if world.get("speed") is not None:
        return world["speed"]
    time = time_config() if time is None else time
    speed = time.get("speed")
    return DEFAULT_SPEED if speed is None else speed


def speed_choices(time=None):
    """The speeds the player can pick, in order."""
    time = time_config() if time is None else time
    return list(time.get("speed_choices") or DEFAULT_CHOICES)


def label(speed):
    """How a speed reads on the button: 300x, or 1.5x."""
    return f"{speed:g}x"


def speed_menu(world):
    """What the speed button and its menu show."""
    time = time_config()
    now = world_speed(world, time)
    return {
        "now": now,
        "label": label(now),
        "choices": [
            {"speed": choice, "label": label(choice), "current": choice == now}
            for choice in speed_choices(time)
        ],
    }


@bp.route("/world/speed", methods=("POST",))
@login_required
def set_speed():
    """Ask the engine to run the player's world at another speed."""
    world = active_world(g.user["_id"])
    if world is None:
        abort(404)
    body = request.get_json(silent=True) or {}
    speed = body.get("speed")
    if isinstance(speed, bool) or not isinstance(speed, (int, float)):
        abort(400)
    if speed not in speed_choices():
        abort(400)
    action_id = request_action(
        g.user["_id"], world["_id"], "set_speed", {"speed": speed}
    )
    return jsonify({"action_id": str(action_id)}), 202
