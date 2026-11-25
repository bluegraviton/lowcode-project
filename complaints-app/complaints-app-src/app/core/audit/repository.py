"""Audit repository. It can only add events (Core Spec 9.1 rule 4).

Do not add update, delete or merge functions here. A test enforces this.
"""

from datetime import datetime
from typing import Optional

from app.core.audit.models import AuditEvent
from app.core.db import db


def add_event(
    action: str,
    actor_id: Optional[int],
    complaint_id: Optional[int],
    change_details: dict,
    created_at: datetime,
) -> None:
    """Add one audit event to the session. The caller's transaction commits it."""
    db.session.add(
        AuditEvent(
            action=action,
            actor_id=actor_id,
            complaint_id=complaint_id,
            change_details=change_details,
            created_at=created_at,
        )
    )
    db.session.flush()
