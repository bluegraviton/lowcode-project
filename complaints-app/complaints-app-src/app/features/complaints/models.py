"""Complaint model (Core Spec Section 7)."""

import datetime as dt
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, text
from sqlalchemy.orm import Mapped, mapped_column

from app.config import (
    CATEGORIES,
    CHANNELS,
    DAY40_OUTCOMES,
    OUTCOMES,
    PRODUCTS,
    ROOT_CAUSES,
    STATUSES,
)
from app.core.db import UTCDateTime, db


def _in(column: str, values: tuple[str, ...]) -> str:
    """CHECK text for an enumeration. A NULL passes, so nullable columns may be empty."""
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Complaint(db.Model):
    """One complaint, with its investigation fields (a deliberate merge, Core Spec 7).

    received_date has no update path anywhere in the application (SC-03).
    """

    __tablename__ = "complaints"
    __table_args__ = (
        CheckConstraint(_in("status", STATUSES), name="status"),
        CheckConstraint(_in("received_channel", CHANNELS), name="received_channel"),
        CheckConstraint(_in("product", PRODUCTS), name="product"),
        CheckConstraint(_in("category", CATEGORIES), name="category"),
        CheckConstraint(_in("outcome", OUTCOMES), name="outcome"),
        CheckConstraint(_in("root_cause_category", ROOT_CAUSES), name="root_cause_category"),
        CheckConstraint(_in("day40_outcome", DAY40_OUTCOMES), name="day40_outcome"),
        CheckConstraint("redress_amount >= 0", name="redress_amount"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(unique=True)
    handler_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    complainant_name: Mapped[str] = mapped_column()
    complainant_email: Mapped[str] = mapped_column()
    complainant_phone: Mapped[str | None] = mapped_column()
    received_date: Mapped[dt.date] = mapped_column()
    received_channel: Mapped[str] = mapped_column()
    receipt_note: Mapped[str | None] = mapped_column(db.Text)
    product: Mapped[str] = mapped_column()
    category: Mapped[str] = mapped_column()
    description: Mapped[str] = mapped_column(db.Text)
    status: Mapped[str] = mapped_column()
    findings: Mapped[str | None] = mapped_column(db.Text)
    root_cause_category: Mapped[str | None] = mapped_column()
    outcome: Mapped[str | None] = mapped_column()
    outcome_rationale: Mapped[str | None] = mapped_column(db.Text)
    redress_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), server_default=text("0")
    )
    revision: Mapped[int] = mapped_column(default=1, server_default=text("1"))
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    day40_outcome: Mapped[str | None] = mapped_column()
    closed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime)
