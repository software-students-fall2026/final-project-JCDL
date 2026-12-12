"""Adding to a world's news (data contract, `events`).

The engine adds an entry each time something worth telling the player
happens, and never changes one. The web app writes the sentence the player
reads, so an entry stores only what happened.
"""


def add_event(ctx, event_type, blob_ids=(), detail=None):
    """Add one entry to the news of the world a tick step or handler is on.

    ctx is the step's or the handler's context: the entry is for `ctx.world`
    and is dated `ctx.now`. blob_ids are the blobs it is about, in the order
    the contract gives for that event type.
    """
    ctx.db.events.insert_one(
        {
            "world_id": ctx.world["_id"],
            "at": ctx.now,
            "type": event_type,
            "blob_ids": list(blob_ids),
            "detail": detail,
        }
    )
