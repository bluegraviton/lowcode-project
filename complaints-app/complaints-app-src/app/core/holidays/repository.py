"""Holiday repository: the only place the PublicHoliday table is touched."""

import datetime as dt
from dataclasses import dataclass

from app.core.db import db
from app.core.holidays.models import PublicHoliday


@dataclass(frozen=True)
class HolidayRecord:
    """One holiday row."""

    date: dt.date
    name: str
    calendar: str


def list_holidays(calendar: str) -> list[HolidayRecord]:
    """Return every stored holiday of a calendar, earliest first."""
    rows = db.session.execute(
        db.select(PublicHoliday)
        .where(PublicHoliday.calendar == calendar)
        .order_by(PublicHoliday.date)
    ).scalars()
    return [HolidayRecord(r.date, r.name, r.calendar) for r in rows]


def add_holidays(records: list[HolidayRecord]) -> None:
    """Add holiday rows to the session. The caller's transaction commits them."""
    db.session.add_all(
        PublicHoliday(date=r.date, name=r.name, calendar=r.calendar) for r in records
    )
    db.session.flush()
