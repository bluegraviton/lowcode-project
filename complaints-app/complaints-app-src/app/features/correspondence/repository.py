"""Correspondence repository: the only place this feature touches the Correspondence table."""

from dataclasses import dataclass
from datetime import datetime

from app.core.db import db
from app.features.correspondence.models import Correspondence


@dataclass(frozen=True)
class CorrespondenceRecord:
    """One outgoing message. Field names follow Core Spec Section 7."""

    id: int
    complaint_id: int
    message_type: str
    recipient_type: str
    recipient_email: str
    subject: str
    body: str
    template_version: str
    status: str
    authorised_by_id: int | None
    authorised_at: datetime | None
    sent_by_id: int | None
    sent_at: datetime | None
    transport: str | None
    created_at: datetime


_FIELDS = tuple(CorrespondenceRecord.__dataclass_fields__)


def _to_record(row: Correspondence) -> CorrespondenceRecord:
    return CorrespondenceRecord(**{name: getattr(row, name) for name in _FIELDS})


def add_draft(
    complaint_id: int,
    message_type: str,
    recipient_type: str,
    recipient_email: str,
    subject: str,
    body: str,
    template_version: str,
    status: str,
    created_at: datetime,
) -> CorrespondenceRecord:
    """Add one message with no authorisation or send data to the session. The caller commits."""
    row = Correspondence(
        complaint_id=complaint_id,
        message_type=message_type,
        recipient_type=recipient_type,
        recipient_email=recipient_email,
        subject=subject,
        body=body,
        template_version=template_version,
        status=status,
        created_at=created_at,
    )
    db.session.add(row)
    db.session.flush()
    return _to_record(row)


def list_for_complaint(complaint_id: int) -> list[CorrespondenceRecord]:
    """Return one complaint's messages, oldest first."""
    rows = db.session.execute(
        db.select(Correspondence)
        .where(Correspondence.complaint_id == complaint_id)
        .order_by(Correspondence.id)
    ).scalars()
    return [_to_record(r) for r in rows]
