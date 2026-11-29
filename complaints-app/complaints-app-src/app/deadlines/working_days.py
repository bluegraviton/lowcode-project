"""Pure working-day arithmetic (Core Spec Section 5; R-DATE-01, R-DATE-02).

Dates and a holiday set go in; a date or a whole number comes out. There is no
clock, database or framework here (Build Plan 8.3.3). Callers convert a UTC
timestamp to a Europe/Dublin local date before calling (R-DATE-02, done in S2b).

The holiday set defines the years this module knows about. Examining a date in
any other year raises HolidayRangeError instead of assuming it is a working
day, and an empty set therefore always raises.
"""

from datetime import date, datetime, timedelta

_ONE_DAY = timedelta(days=1)
_SATURDAY = 5  # date.weekday(): Monday is 0, so 5 and 6 are the weekend


class HolidayRangeError(ValueError):
    """A date outside the years covered by the holiday set was examined (R-DATE-02)."""


def _require_date(value: date, name: str) -> None:
    # A datetime never equals a date, so it would silently miss every holiday.
    if not isinstance(value, date) or isinstance(value, datetime):
        raise TypeError(f"{name} must be a date, not {type(value).__name__}")


def _covered_years(holidays: frozenset[date]) -> frozenset[int]:
    return frozenset(holiday.year for holiday in holidays)


def _require_covered(day: date, years: frozenset[int]) -> None:
    if day.year not in years:
        raise HolidayRangeError(
            f"{day.isoformat()} is outside the loaded holiday years {sorted(years)}"
        )


def _is_working(day: date, holidays: frozenset[date], years: frozenset[int]) -> bool:
    _require_covered(day, years)
    return day.weekday() < _SATURDAY and day not in holidays


def is_working_day(day: date, holidays: frozenset[date]) -> bool:
    """Return True unless day is a weekend, Good Friday or a holiday (R-DATE-01)."""
    _require_date(day, "day")
    return _is_working(day, holidays, _covered_years(holidays))


def add_working_days(start: date, n: int, holidays: frozenset[date]) -> date:
    """Return the date n working days after start (R-DATE-02, V-09).

    Day 1 is the first working day after start, so the day of receipt is never
    counted. The result is always a working day. n must be at least 1, and start
    must fall in a year covered by the holiday set.
    """
    _require_date(start, "start")
    if n < 1:
        raise ValueError(f"n must be at least 1, got {n}")
    years = _covered_years(holidays)
    _require_covered(start, years)
    current = start
    counted = 0
    while counted < n:
        current += _ONE_DAY
        if _is_working(current, holidays, years):
            counted += 1
    return current


def working_days_remaining(today: date, due: date, holidays: frozenset[date]) -> int:
    """Return working days left until due, negative if overdue (R-DATE-02).

    Due after today: working days after today up to and including due.
    Due today: 0. Due before today: minus the working days after due up to and
    including today.

    A deadline missed on a Friday can still return 0 on Saturday and Sunday,
    because no working day has passed. Callers must determine overdue status
    by comparing the dates (today > due).
    """
    _require_date(today, "today")
    _require_date(due, "due")
    years = _covered_years(holidays)
    _require_covered(today, years)
    _require_covered(due, years)
    earlier, later = (today, due) if due >= today else (due, today)
    count = 0
    day = earlier
    while day < later:
        day += _ONE_DAY
        if _is_working(day, holidays, years):
            count += 1
    return count if due >= today else -count
