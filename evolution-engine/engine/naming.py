"""Naming a blob (data contract, `actions`, `name_blob`).

Every blob starts with an automatic name. The player can name or rename a
blob only while it is a child (game spec, section 3).
"""

from engine.actions import Rejected
from engine.registry import action_handler

LONGEST_NAME = 14

NOT_A_CHILD = "Only a child can be named."
NO_NAME = "A name needs at least one letter."
TOO_LONG = f"A name can be at most {LONGEST_NAME} characters."


def clean_name(name):
    """The name as it is stored: one line, with single spaces. None if it is not text."""
    if not isinstance(name, str):
        return None
    return " ".join(name.split())


@action_handler("name_blob")
def name_blob(ctx):
    """Give a living child the name the player chose."""
    blob = ctx.db.blobs.find_one(
        {"_id": ctx.payload.get("blob_id"), "world_id": ctx.world["_id"]},
        {"life_stage": 1, "alive": 1},
    )
    if blob is None or not blob.get("alive") or blob.get("life_stage") != "child":
        raise Rejected(NOT_A_CHILD)
    name = clean_name(ctx.payload.get("name"))
    if not name:
        raise Rejected(NO_NAME)
    if len(name) > LONGEST_NAME:
        raise Rejected(TOO_LONG)
    ctx.db.blobs.update_one(
        {"_id": blob["_id"]}, {"$set": {"name": name, "named_by_player": True}}
    )
