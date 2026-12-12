"""The engine's one way of reading the time.

MongoDB stores times in UTC and pymongo reads them back without a time zone.
So the engine works in UTC without a time zone everywhere, and two times can
always be compared or subtracted.
"""

from datetime import datetime, timezone


def utc_now():
    """The current time in UTC, without a time zone, as MongoDB returns it."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
