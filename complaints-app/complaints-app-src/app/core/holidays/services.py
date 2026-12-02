"""Holiday service: loads the dataset and supplies the dates (R-DATE-01, R-DATE-02, SC-02)."""

from dataclasses import dataclass
from datetime import date

from app.config import ACTION_HOLIDAYS_LOADED, HOLIDAY_CALENDAR_IE
from app.core.audit import services as audit
from app.core.db import transaction
from app.core.errors import HolidayCalendarEmpty, HolidayCalendarIncomplete
from app.core.holidays import repository
from app.core.holidays.repository import HolidayRecord
from app.deadlines.holiday_data import IE_PUBLIC_HOLIDAYS

_FIX = "Run: flask --app app load-holidays"


@dataclass(frozen=True)
class LoadResult:
    """How many dataset rows were added and how many were already stored."""

    inserted: int
    already_present: int


def load_holidays() -> LoadResult:
    """Insert the dataset rows that are missing, in one transaction (D-4).

    Safe to run again: stored rows are left alone, so a second run inserts
    nothing. Each run is audited with its counts (actor: none, an operator
    command).
    """
    with transaction():
        stored = {r.date for r in repository.list_holidays(HOLIDAY_CALENDAR_IE)}
        missing = [
            HolidayRecord(day, name, HOLIDAY_CALENDAR_IE)
            for day, name in IE_PUBLIC_HOLIDAYS
            if day not in stored
        ]
        repository.add_holidays(missing)
        result = LoadResult(len(missing), len(IE_PUBLIC_HOLIDAYS) - len(missing))
        audit.record_event(
            ACTION_HOLIDAYS_LOADED,
            None,
            None,
            {
                "calendar": HOLIDAY_CALENDAR_IE,
                "inserted": result.inserted,
                "already_present": result.already_present,
            },
        )
    return result


def holiday_dates() -> frozenset[date]:
    """Return the stored holiday dates, or raise if the calendar is unusable (SC-02).

    An empty table raises HolidayCalendarEmpty. For any year present in the
    table, a dataset row for that year that is missing raises
    HolidayCalendarIncomplete, so a partial import cannot make a holiday, Good
    Friday or Easter Monday count as a working day. A year with no rows at all
    is left to the date functions, which raise HolidayRangeError (R-DATE-02).
    """
    stored = {r.date for r in repository.list_holidays(HOLIDAY_CALENDAR_IE)}
    if not stored:
        raise HolidayCalendarEmpty(f"The holiday calendar is empty. {_FIX}")
    years = {day.year for day in stored}
    missing = sorted(
        day for day, _ in IE_PUBLIC_HOLIDAYS if day.year in years and day not in stored
    )
    if missing:
        listed = ", ".join(day.isoformat() for day in missing)
        raise HolidayCalendarIncomplete(f"The holiday calendar is missing: {listed}. {_FIX}")
    return frozenset(stored)
