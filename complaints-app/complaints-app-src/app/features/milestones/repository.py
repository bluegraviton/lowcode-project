"""Milestones repository: the only place this feature touches the Milestone table."""

import datetime as dt
from dataclasses import dataclass
from datetime import datetime

from app.core.db import db
from app.features.milestones.models import Milestone


@dataclass(frozen=True)
class MilestoneRecord:
    """One milestone. Field names follow Core Spec Section 7."""

    id: int
    complaint_id: int
    type: str
    sequence: int
    due_date: dt.date
    completed_at: datetime | None
    completed_correspondence_id: int | None
    waived_at: datetime | None
    waived_reason: str | None
    created_at: datetime


def _to_record(row: Milestone) -> MilestoneRecord:
    return MilestoneRecord(
        id=row.id,
        complaint_id=row.complaint_id,
        type=row.type,
        sequence=row.sequence,
        due_date=row.due_date,
        completed_at=row.completed_at,
        completed_correspondence_id=row.completed_correspondence_id,
        waived_at=row.waived_at,
        waived_reason=row.waived_reason,
        created_at=row.created_at,
    )


def add_milestone(
    complaint_id: int,
    type: str,
    sequence: int,
    due_date: dt.date,
    created_at: datetime,
    completed_at: datetime | None = None,
    waived_at: datetime | None = None,
    waived_reason: str | None = None,
) -> MilestoneRecord:
    """Add one milestone to the session and return it. The caller commits."""
    row = Milestone(
        complaint_id=complaint_id,
        type=type,
        sequence=sequence,
        due_date=due_date,
        created_at=created_at,
        completed_at=completed_at,
        waived_at=waived_at,
        waived_reason=waived_reason,
    )
    db.session.add(row)
    db.session.flush()
    return _to_record(row)


def list_for_complaint(complaint_id: int) -> list[MilestoneRecord]:
    """Return one complaint's milestones, earliest due date first."""
    rows = db.session.execute(
        db.select(Milestone)
        .where(Milestone.complaint_id == complaint_id)
        .order_by(Milestone.due_date, Milestone.type, Milestone.sequence)
    ).scalars()
    return [_to_record(r) for r in rows]


def list_for_complaints(complaint_ids: list[int]) -> list[MilestoneRecord]:
    """Return the milestones of several complaints in one query, earliest due first."""
    if not complaint_ids:
        return []
    rows = db.session.execute(
        db.select(Milestone)
        .where(Milestone.complaint_id.in_(complaint_ids))
        .order_by(Milestone.due_date, Milestone.type, Milestone.sequence)
    ).scalars()
    return [_to_record(r) for r in rows]
