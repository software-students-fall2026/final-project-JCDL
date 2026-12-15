"""Deleting an account and restarting a world (data contract, `actions`).

`delete_account`: the web app has already deleted the `users` document, so
the player is logged out. The engine then deletes every world, blob,
expedition, event and action of that user. It is never rejected.

`restart_world`: a helper for demos and for teammates whose local database
was made with older numbers. It deletes everything of the user's, as above,
then puts back the default `config` (so the numbers in the code are the ones
played by) and starts a new world with four founders. The config is shared
by every world in the database, so every other world plays by the new
numbers from its next step too.
"""

from engine.config import CONFIG_ID, ensure_config, load_config
from engine.create_world import create_world
from engine.registry import action_handler


def wipe_user(db, user_id, keep=None):
    """Delete every world, blob, expedition, event and action of one user.

    `keep` is an id to leave alone: the action being handled, which is also
    the id of the world a restart makes. So the action can still be marked
    done, and a restart that is tried again keeps the world it already made.
    """
    worlds = {"user_id": user_id}
    actions = {"user_id": user_id}
    if keep is not None:
        worlds["_id"] = {"$ne": keep}
        actions["_id"] = {"$ne": keep}
    world_ids = [world["_id"] for world in db.worlds.find(worlds, {"_id": 1})]
    if world_ids:
        owned = {"world_id": {"$in": world_ids}}
        db.blobs.delete_many(owned)
        db.expeditions.delete_many(owned)
        db.events.delete_many(owned)
        db.worlds.delete_many({"_id": {"$in": world_ids}})
    db.actions.delete_many(actions)


@action_handler("delete_account")
def delete_account(ctx):
    """Delete everything that belonged to the user."""
    wipe_user(ctx.db, ctx.action["user_id"])


@action_handler("restart_world")
def restart_world(ctx):
    """Start the user over: a new world, played by the config in the code.

    The new world takes this action's `_id`, as create_world does. Returns
    the new world's id.
    """
    wipe_user(ctx.db, ctx.action["user_id"], keep=ctx.action["_id"])
    ctx.db.config.delete_one({"_id": CONFIG_ID})
    ensure_config(ctx.db)
    return create_world(ctx._replace(config=load_config(ctx.db)))
