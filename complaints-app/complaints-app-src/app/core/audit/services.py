"""Audit service: records events, never changes or removes them (SC-06)."""

from typing import Optional

from app.config import AUDIT_DETAIL_KEYS, AUDIT_LIST_MAX_ITEMS, AUDIT_VALUE_MAX_LENGTH
from app.core import clock
from app.core.audit import repository


def _is_simple(value: object) -> bool:
    """A bool, an int or a short string (bool is an int subclass)."""
    if isinstance(value, str):
        return len(value) <= AUDIT_VALUE_MAX_LENGTH
    return isinstance(value, int)


def _is_allowed_value(value: object) -> bool:
    if isinstance(value, list):
        return len(value) <= AUDIT_LIST_MAX_ITEMS and all(_is_simple(v) for v in value)
    return _is_simple(value)


def record_event(
    action: str,
    actor_id: Optional[int],
    complaint_id: Optional[int],
    change_details: dict,
) -> None:
    """Record one audit event inside the caller's transaction (SC-06).

    change_details may only use the keys allowed for the action in
    config.AUDIT_DETAIL_KEYS, and each value must be a bool, an int, a string of
    at most AUDIT_VALUE_MAX_LENGTH characters, or a list of at most
    AUDIT_LIST_MAX_ITEMS such values. A rejected key is named in the error; its
    value never is. Only type and length are checked (limitation L-25).
    """
    if action not in AUDIT_DETAIL_KEYS:
        raise ValueError(f"Unknown audit action: {action}")
    unexpected = sorted(set(change_details) - set(AUDIT_DETAIL_KEYS[action]))
    if unexpected:
        raise ValueError(f"Audit details not allowed for {action}: {', '.join(unexpected)}")
    bad_values = sorted(k for k, v in change_details.items() if not _is_allowed_value(v))
    if bad_values:
        raise ValueError(
            f"Audit detail values not allowed for {action} (type or length): "
            f"{', '.join(bad_values)}"
        )
    repository.add_event(action, actor_id, complaint_id, change_details, clock.now())
