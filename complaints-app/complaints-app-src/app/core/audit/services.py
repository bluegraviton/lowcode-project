"""Audit service: records events, never changes or removes them (SC-06)."""

from typing import Optional

from app.config import AUDIT_DETAIL_KEYS
from app.core import clock
from app.core.audit import repository


def record_event(
    action: str,
    actor_id: Optional[int],
    complaint_id: Optional[int],
    change_details: dict,
) -> None:
    """Record one audit event inside the caller's transaction (SC-06).

    change_details may only use the keys allowed for the action in
    config.AUDIT_DETAIL_KEYS, so no password, hash or narrative text can be
    stored. A rejected key is named in the error; its value never is.
    """
    if action not in AUDIT_DETAIL_KEYS:
        raise ValueError(f"Unknown audit action: {action}")
    unexpected = sorted(set(change_details) - set(AUDIT_DETAIL_KEYS[action]))
    if unexpected:
        raise ValueError(f"Audit details not allowed for {action}: {', '.join(unexpected)}")
    repository.add_event(action, actor_id, complaint_id, change_details, clock.now())
