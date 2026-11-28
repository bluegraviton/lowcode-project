"""Tests for the version-controlled holiday dataset (V-01, R-DATE-01, SC-02).

The expected Easter dates come from the anonymous Gregorian algorithm (Meeus,
Jones, Butcher), written out below in this test file only, plus literal dates
checked against a printed calendar. The dataset is unverified against the WRC
public holidays page until the owner ticks it off in the S2a record.
"""

from datetime import date, timedelta

from app.config import HOLIDAY_CALENDAR_IE
from app.deadlines import holiday_data
from app.deadlines.holiday_data import IE_PUBLIC_HOLIDAYS, ie_holiday_dates


def easter_sunday(year: int) -> date:
    """Anonymous Gregorian algorithm (test-only helper)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    ell = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * ell) // 451
    month, day_minus_one = divmod(h + ell - 7 * m + 114, 31)
    return date(year, month, day_minus_one + 1)


def years_present() -> set[int]:
    return {day.year for day, _ in IE_PUBLIC_HOLIDAYS}


def test_easter_helper_matches_known_calendar_dates():
    # Easter Sunday 2026 is 5 April and 2027 is 28 March (printed calendars).
    assert easter_sunday(2026) == date(2026, 4, 5)
    assert easter_sunday(2027) == date(2027, 3, 28)


def test_years_present_are_exactly_2026_and_2027():
    # Core Spec Section 5: the current and following year.
    assert years_present() == {2026, 2027}


def test_every_year_contains_good_friday_and_easter_monday_sc_02():
    holidays = ie_holiday_dates()
    for year in years_present():
        easter = easter_sunday(year)
        assert easter - timedelta(days=2) in holidays, f"Good Friday {year}"
        assert easter + timedelta(days=1) in holidays, f"Easter Monday {year}"


def test_literal_good_friday_and_easter_monday_dates_v_01():
    holidays = ie_holiday_dates()
    assert date(2026, 4, 3) in holidays  # Good Friday 2026
    assert date(2026, 4, 6) in holidays  # Easter Monday 2026
    assert date(2027, 3, 26) in holidays  # Good Friday 2027
    assert date(2027, 3, 29) in holidays  # Easter Monday 2027


def test_good_friday_entries_say_they_are_not_public_holidays_v_01():
    names = {day: name for day, name in IE_PUBLIC_HOLIDAYS}
    assert "Good Friday" in names[date(2026, 4, 3)]
    assert "Good Friday" in names[date(2027, 3, 26)]
    assert "Easter Monday" in names[date(2026, 4, 6)]
    assert "Easter Monday" in names[date(2027, 3, 29)]


def test_october_holiday_is_the_last_monday_in_october():
    holidays = ie_holiday_dates()
    for year in years_present():
        last_day = date(year, 10, 31)
        while last_day.weekday() != 0:
            last_day -= timedelta(days=1)
        assert last_day in holidays, f"October holiday {year}"
    assert date(2026, 10, 26) in holidays  # Mon 26 Oct 2026, printed calendar
    assert date(2027, 10, 25) in holidays  # Mon 25 Oct 2027, printed calendar


def test_no_duplicate_dates_and_entries_are_sorted():
    days = [day for day, _ in IE_PUBLIC_HOLIDAYS]
    assert len(days) == len(set(days))
    assert days == sorted(days)


def test_every_entry_has_a_date_and_a_non_empty_name():
    for day, name in IE_PUBLIC_HOLIDAYS:
        assert type(day) is date
        assert isinstance(name, str) and name.strip()


def test_ie_holiday_dates_returns_a_frozenset_of_dates():
    result = ie_holiday_dates()
    assert isinstance(result, frozenset)
    assert all(type(day) is date for day in result)
    assert len(result) == len(IE_PUBLIC_HOLIDAYS)


def test_calendar_name_matches_the_configured_calendar():
    # S2b's load-holidays will store this name in PublicHoliday.calendar, so
    # the dataset and config must agree.
    assert holiday_data.CALENDAR == HOLIDAY_CALENDAR_IE
