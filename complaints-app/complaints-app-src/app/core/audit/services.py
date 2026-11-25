"""Audit service: records events, never changes or removes them (SC-06)."""

from typing import Optional

from app.config import AUDIT_ACTIONS
from app.core import clock
from app.core.audit import repository


def record_event(
    action: str,
    actor_id: Optional[int],
    complaint_id: Optional[int],
    change_details: dict,
) -> None:
    """Record one audit event inside the caller's transaction (SC-06).

    change_details must hold no password, no hash and no narrative text.
    """
    if action not in AUDIT_ACTIONS:
        raise ValueError(f"Unknown audit action: {action}")
    repository.add_event(action, actor_id, complaint_id, change_details, clock.now())
