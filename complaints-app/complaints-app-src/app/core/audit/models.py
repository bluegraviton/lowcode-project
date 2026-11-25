"""AuditEvent model (Core Spec Section 7)."""

from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import UTCDateTime, db


class AuditEvent(db.Model):
    """One append-only audit entry.

    complaint_id is a plain integer until S2b creates the complaints table;
    S2b adds the foreign key in a migration.
    """

    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    complaint_id: Mapped[int | None] = mapped_column(index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column()
    change_details: Mapped[dict] = mapped_column(db.JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
