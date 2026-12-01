"""Milestone model (Core Spec Sections 5.1 and 7). Milestones are never overwritten."""

import datetime as dt
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.config import MILESTONE_TYPES, WAIVER_REASONS
from app.core.db import UTCDateTime, db


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Milestone(db.Model):
    """One deadline of a complaint. Unique on (complaint_id, type, sequence)."""

    __tablename__ = "milestones"
    __table_args__ = (
        UniqueConstraint(
            "complaint_id", "type", "sequence", name="uq_milestones_complaint_type_sequence"
        ),
        CheckConstraint(_in("type", MILESTONE_TYPES), name="type"),
        CheckConstraint(_in("waived_reason", WAIVER_REASONS), name="waived_reason"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    complaint_id: Mapped[int] = mapped_column(ForeignKey("complaints.id"))
    type: Mapped[str] = mapped_column()
    sequence: Mapped[int] = mapped_column()
    due_date: Mapped[dt.date] = mapped_column()
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    completed_correspondence_id: Mapped[int | None] = mapped_column(ForeignKey("correspondence.id"))
    waived_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    waived_reason: Mapped[str | None] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
