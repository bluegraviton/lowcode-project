"""The one place the current time comes from, so tests can set it."""

from datetime import datetime, timezone


def now() -> datetime:
    """Return the current time as a UTC-aware datetime (Core Spec 9.1 rule 3)."""
    return datetime.now(timezone.utc)
