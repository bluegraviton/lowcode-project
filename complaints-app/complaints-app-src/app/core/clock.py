"""The one place the current time comes from, so tests can set it."""

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from app.config import TIMEZONE_LOCAL


def now() -> datetime:
    """Return the current time as a UTC-aware datetime (Core Spec 9.1 rule 3)."""
    return datetime.now(timezone.utc)


def local_date(moment: datetime) -> date:
    """Return the Europe/Dublin calendar date of a timezone-aware moment (R-DATE-02).

    Stored timestamps are UTC, but deadlines are compared on the local date, so
    23:30 UTC in summer is already the next day in Dublin. A naive datetime is
    refused because its zone is unknown.
    """
    if moment.tzinfo is None:
        raise ValueError("Naive datetime: a timezone-aware moment is required")
    return moment.astimezone(ZoneInfo(TIMEZONE_LOCAL)).date()


def local_today() -> date:
    """Return today's Europe/Dublin date, from the module-level now() (R-DATE-02)."""
    return local_date(now())
