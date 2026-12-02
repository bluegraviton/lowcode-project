"""PublicHoliday model (Core Spec Section 7)."""

import datetime as dt

from sqlalchemy import UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import db


class PublicHoliday(db.Model):
    """One non-working day in a named calendar. Unique on (date, calendar)."""

    __tablename__ = "public_holidays"
    __table_args__ = (
        UniqueConstraint("date", "calendar", name="uq_public_holidays_date_calendar"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[dt.date] = mapped_column()
    name: Mapped[str] = mapped_column()
    calendar: Mapped[str] = mapped_column()
