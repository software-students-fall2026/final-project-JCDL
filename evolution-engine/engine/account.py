"""Deleting an account (data contract, `actions`).

`delete_account`: the web app has already deleted the `users` document, so
the player is logged out. The engine then deletes every world, blob,
expedition, event and action of that user. It is never rejected.
"""

from engine.registry import action_handler


def wipe_user(db, user_id):
    """Delete every world, blob, expedition, event and action of one user."""
    world_ids = [
        world["_id"] for world in db.worlds.find({"user_id": user_id}, {"_id": 1})
    ]
    if world_ids:
        owned = {"world_id": {"$in": world_ids}}
        db.blobs.delete_many(owned)
        db.expeditions.delete_many(owned)
        db.events.delete_many(owned)
        db.worlds.delete_many({"_id": {"$in": world_ids}})
    db.actions.delete_many({"user_id": user_id})


@action_handler("delete_account")
def delete_account(ctx):
    """Delete everything that belonged to the user."""
    wipe_user(ctx.db, ctx.action["user_id"])
