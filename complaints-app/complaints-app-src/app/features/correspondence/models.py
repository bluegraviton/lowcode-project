"""Correspondence model (Core Spec Sections 6 and 7). Holds no milestone or approval link."""

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.config import MESSAGE_STATUSES, MESSAGE_TYPES, RECIPIENT_TYPES, TRANSPORTS
from app.core.db import UTCDateTime, db


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Correspondence(db.Model):
    """One outgoing message to the complainant. Statuses are draft and sent."""

    __tablename__ = "correspondence"
    __table_args__ = (
        CheckConstraint(_in("message_type", MESSAGE_TYPES), name="message_type"),
        CheckConstraint(_in("recipient_type", RECIPIENT_TYPES), name="recipient_type"),
        CheckConstraint(_in("status", MESSAGE_STATUSES), name="status"),
        CheckConstraint(_in("transport", TRANSPORTS), name="transport"),  # NULL until sent
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    complaint_id: Mapped[int] = mapped_column(ForeignKey("complaints.id"), index=True)
    message_type: Mapped[str] = mapped_column()
    recipient_type: Mapped[str] = mapped_column()
    recipient_email: Mapped[str] = mapped_column()
    subject: Mapped[str] = mapped_column()
    body: Mapped[str] = mapped_column(db.Text)
    template_version: Mapped[str] = mapped_column()
    status: Mapped[str] = mapped_column()
    authorised_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    authorised_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    sent_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    sent_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    transport: Mapped[str | None] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
