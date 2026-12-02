"""Tests for the pure working-day functions (Core Spec Section 5; SC-02).

Every expected date is a literal worked out by hand from a calendar, with a
one-line comment showing the count. No expected value is computed by calling
the function under test. Rule IDs: R-DATE-01 (what a working day is),
R-DATE-02 (day of receipt not counted; never assume outside the loaded years),
V-09 (the count-from-next-working-day convention).
"""

from datetime import date, datetime

import pytest

from app.config import (
    ACKNOWLEDGEMENT_WORKING_DAYS,
    FINAL_RESPONSE_WORKING_DAYS,
    PROGRESS_UPDATE_INTERVAL_WORKING_DAYS,
    UNRESOLVED_NOTIFICATION_WORKING_DAYS,
)
from app.deadlines.holiday_data import ie_holiday_dates
from app.deadlines.working_days import (
    HolidayRangeError,
    add_working_days,
    is_working_day,
    working_days_remaining,
)

HOLIDAYS = ie_holiday_dates()


# --- Milestone offsets (V-02, V-03, V-04, V-06) --------------------------------


def test_milestone_offsets_match_the_regulation_summary():
    # V-02 acknowledge 5, V-03 updates every 20, V-04/V-05 day 40, V-06 final 5.
    assert ACKNOWLEDGEMENT_WORKING_DAYS == 5
    assert PROGRESS_UPDATE_INTERVAL_WORKING_DAYS == 20
    assert UNRESOLVED_NOTIFICATION_WORKING_DAYS == 40
    assert FINAL_RESPONSE_WORKING_DAYS == 5


# --- A. Worked examples (SC-02 fixtures, Core Spec Section 5) --------------------


def test_worked_example_october_holiday_r_date_02():
    # Thu 22 Oct 2026. Fri 23 d1, Mon 26 holiday, Tue 27 d2, Wed 28 d3,
    # Thu 29 d4, Fri 30 d5.
    result = add_working_days(date(2026, 10, 22), ACKNOWLEDGEMENT_WORKING_DAYS, HOLIDAYS)
    assert result == date(2026, 10, 30)


def test_worked_example_good_friday_and_easter_monday_r_date_02():
    # Wed 24 Mar 2027. Thu 25 d1, Fri 26 Good Friday, Sat, Sun, Mon 29 Easter
    # Monday, Tue 30 d2, Wed 31 d3, Thu 1 Apr d4, Fri 2 Apr d5.
    result = add_working_days(date(2027, 3, 24), ACKNOWLEDGEMENT_WORKING_DAYS, HOLIDAYS)
    assert result == date(2027, 4, 2)


# --- B. is_working_day (R-DATE-01) -------------------------------------------------


@pytest.mark.parametrize(
    "day",
    [
        pytest.param(date(2026, 11, 14), id="saturday-14-nov-2026"),
        pytest.param(date(2026, 11, 15), id="sunday-15-nov-2026"),
        pytest.param(date(2026, 4, 3), id="good-friday-2026"),
        pytest.param(date(2027, 3, 26), id="good-friday-2027"),
        pytest.param(date(2026, 4, 6), id="easter-monday-2026"),
        pytest.param(date(2027, 3, 29), id="easter-monday-2027"),
        pytest.param(date(2026, 10, 26), id="october-holiday-2026"),
        pytest.param(date(2027, 10, 25), id="october-holiday-2027"),
        pytest.param(date(2027, 1, 1), id="new-years-day-2027"),
    ],
)
def test_non_working_days_r_date_01(day):
    assert is_working_day(day, HOLIDAYS) is False


@pytest.mark.parametrize(
    "day",
    [
        pytest.param(date(2026, 11, 11), id="ordinary-wednesday"),
        pytest.param(date(2026, 10, 27), id="tuesday-after-holiday-monday"),
        pytest.param(date(2026, 10, 30), id="friday-before-weekend"),
    ],
)
def test_working_days_r_date_01(day):
    assert is_working_day(day, HOLIDAYS) is True


# --- C. Day of receipt excluded (R-DATE-02, V-09) -----------------------------------


@pytest.mark.parametrize(
    ("received", "expected"),
    [
        pytest.param(date(2026, 11, 9), date(2026, 11, 10), id="monday-to-tuesday"),
        pytest.param(date(2026, 11, 6), date(2026, 11, 9), id="late-friday-to-monday"),
        pytest.param(date(2026, 11, 14), date(2026, 11, 16), id="saturday-to-monday"),
        pytest.param(date(2026, 11, 15), date(2026, 11, 16), id="sunday-to-monday"),
        pytest.param(date(2026, 10, 26), date(2026, 10, 27), id="received-on-holiday-monday"),
        pytest.param(date(2026, 10, 23), date(2026, 10, 27), id="friday-skips-holiday-monday"),
    ],
)
def test_day_one_is_the_next_working_day_after_receipt(received, expected):
    # Time of day is not an input: a late-Friday receipt is just Friday's date.
    assert add_working_days(received, 1, HOLIDAYS) == expected


def test_five_days_from_friday_before_holiday_monday():
    # Fri 23 Oct 2026. Tue 27 d1, Wed 28 d2, Thu 29 d3, Fri 30 d4, Mon 2 Nov d5.
    result = add_working_days(date(2026, 10, 23), ACKNOWLEDGEMENT_WORKING_DAYS, HOLIDAYS)
    assert result == date(2026, 11, 2)


def test_display_example_final_response_five_days():
    # Fri 6 Nov 2026. Mon 9 d1, Tue 10 d2, Wed 11 d3, Thu 12 d4, Fri 13 d5.
    result = add_working_days(date(2026, 11, 6), FINAL_RESPONSE_WORKING_DAYS, HOLIDAYS)
    assert result == date(2026, 11, 13)


# --- D. Year boundary (SC-02) ----------------------------------------------------------


def test_year_boundary_with_new_years_day():
    # Tue 29 Dec 2026. Wed 30 d1, Thu 31 d2, Fri 1 Jan holiday, Mon 4 d3,
    # Tue 5 d4, Wed 6 Jan d5. Monday 28 December 2026 is treated as a working day.
    # This example starts on 29 December.
    result = add_working_days(date(2026, 12, 29), ACKNOWLEDGEMENT_WORKING_DAYS, HOLIDAYS)
    assert result == date(2027, 1, 6)


def test_year_boundary_starting_on_new_years_eve():
    # Thu 31 Dec 2026. Fri 1 Jan holiday, Mon 4 d1, Tue 5 d2, Wed 6 d3,
    # Thu 7 d4, Fri 8 Jan d5.
    result = add_working_days(date(2026, 12, 31), ACKNOWLEDGEMENT_WORKING_DAYS, HOLIDAYS)
    assert result == date(2027, 1, 8)


# --- E. Day-40 boundary (SC-02; R-CLOSE-02 depends on this) ----------------------------

RECEIVED_DAY_40_FIXTURE = date(2026, 10, 22)  # Thursday; Mon 26 Oct is a holiday


def test_day_20_progress_update_due_date():
    # Working days after Thu 22 Oct: 23 (d1), 27-30 Oct (d2-d5), 2-6 Nov (d6-d10),
    # 9-13 Nov (d11-d15), 16-20 Nov (d16-d20). So d20 is Fri 20 Nov 2026.
    result = add_working_days(
        RECEIVED_DAY_40_FIXTURE, PROGRESS_UPDATE_INTERVAL_WORKING_DAYS, HOLIDAYS
    )
    assert result == date(2026, 11, 20)


def test_day_40_is_friday_18_december_2026():
    # d20 is Fri 20 Nov; 23-27 Nov (d21-d25), 30 Nov-4 Dec (d26-d30),
    # 7-11 Dec (d31-d35), 14-18 Dec (d36-d40). So d40 is Fri 18 Dec 2026.
    result = add_working_days(
        RECEIVED_DAY_40_FIXTURE, UNRESOLVED_NOTIFICATION_WORKING_DAYS, HOLIDAYS
    )
    assert result == date(2026, 12, 18)


def test_day_39_and_day_41_either_side_of_the_boundary():
    # d39 is Thu 17 Dec; d41 is the next working day after Fri 18 Dec, Mon 21 Dec.
    day_before = add_working_days(
        RECEIVED_DAY_40_FIXTURE, UNRESOLVED_NOTIFICATION_WORKING_DAYS - 1, HOLIDAYS
    )
    day_after = add_working_days(
        RECEIVED_DAY_40_FIXTURE, UNRESOLVED_NOTIFICATION_WORKING_DAYS + 1, HOLIDAYS
    )
    assert day_before == date(2026, 12, 17)
    assert day_after == date(2026, 12, 21)


@pytest.mark.parametrize(
    ("today", "expected"),
    [
        pytest.param(date(2026, 12, 17), 1, id="day-before-due"),
        pytest.param(date(2026, 12, 18), 0, id="due-day"),
        pytest.param(date(2026, 12, 21), -1, id="first-working-day-overdue"),
    ],
)
def test_remaining_around_the_day_40_due_date(today, expected):
    assert working_days_remaining(today, date(2026, 12, 18), HOLIDAYS) == expected


# --- F. working_days_remaining (feeds the S2b countdown text) ---------------------------


@pytest.mark.parametrize(
    ("today", "due", "expected"),
    [
        pytest.param(date(2026, 11, 11), date(2026, 11, 13), 2, id="due-in-2-working-days"),
        pytest.param(date(2026, 11, 17), date(2026, 11, 13), -2, id="overdue-by-2"),
        pytest.param(date(2026, 11, 14), date(2026, 11, 16), 1, id="from-saturday-to-monday"),
        pytest.param(date(2026, 10, 23), date(2026, 10, 27), 1, id="skips-holiday-monday"),
        pytest.param(date(2026, 11, 14), date(2026, 11, 14), 0, id="same-non-working-day"),
        pytest.param(date(2026, 11, 13), date(2026, 11, 16), 1, id="friday-to-monday"),
    ],
)
def test_working_days_remaining_examples(today, due, expected):
    assert working_days_remaining(today, due, HOLIDAYS) == expected


def test_round_trip_consistency_check_not_an_independent_check():
    """Consistency only: remaining(start, add(start, n)) must equal n.

    The independent checks are the literal-date tests above; this one catches
    the two functions drifting apart across every weekday and holiday pattern.
    """
    day = date(2026, 1, 5)
    while day <= date(2026, 8, 31):
        for n in range(1, 41):
            due = add_working_days(day, n, HOLIDAYS)
            assert is_working_day(due, HOLIDAYS), (day, n)
            assert working_days_remaining(day, due, HOLIDAYS) == n, (day, n)
        day = date.fromordinal(day.toordinal() + 1)


# --- G. Range errors and bad input (R-DATE-02) --------------------------------------------


def test_add_beyond_loaded_years_raises_not_guesses():
    # Thu 30 Dec 2027: the next day to examine after Fri 31 Dec is in 2028,
    # which is not loaded.
    with pytest.raises(HolidayRangeError):
        add_working_days(date(2027, 12, 30), 5, HOLIDAYS)


@pytest.mark.parametrize(
    "day",
    [
        pytest.param(date(2028, 1, 3), id="year-after-range"),
        pytest.param(date(2025, 12, 31), id="year-before-range"),
    ],
)
def test_is_working_day_outside_loaded_years_raises(day):
    with pytest.raises(HolidayRangeError):
        is_working_day(day, HOLIDAYS)


def test_empty_holiday_set_never_means_no_holidays():
    empty = frozenset()
    with pytest.raises(HolidayRangeError):
        is_working_day(date(2026, 11, 11), empty)
    with pytest.raises(HolidayRangeError):
        add_working_days(date(2026, 11, 11), 5, empty)
    with pytest.raises(HolidayRangeError):
        working_days_remaining(date(2026, 11, 11), date(2026, 11, 13), empty)


def test_remaining_raises_when_an_endpoint_is_out_of_range():
    with pytest.raises(HolidayRangeError):
        working_days_remaining(date(2027, 12, 30), date(2028, 1, 3), HOLIDAYS)
    with pytest.raises(HolidayRangeError):
        working_days_remaining(date(2028, 1, 3), date(2027, 12, 30), HOLIDAYS)


def test_remaining_raises_when_a_day_between_the_endpoints_is_uncovered():
    # Years 2026 and 2028 are loaded but 2027 is not; both endpoints are covered
    # yet the count must walk through 2027, so it has to raise.
    gappy = frozenset({date(2026, 1, 1), date(2028, 1, 1)})
    with pytest.raises(HolidayRangeError):
        working_days_remaining(date(2026, 12, 30), date(2028, 1, 4), gappy)


@pytest.mark.parametrize("n", [0, -1])
def test_add_working_days_requires_a_positive_count(n):
    with pytest.raises(ValueError):
        add_working_days(date(2026, 11, 11), n, HOLIDAYS)


def test_datetime_is_rejected_because_it_never_matches_a_holiday_date():
    # datetime(2026, 10, 26) != date(2026, 10, 26), so a datetime would silently
    # look like a working day. R-DATE-02 compares local dates, never timestamps.
    stamp = datetime(2026, 10, 26, 9, 30)
    with pytest.raises(TypeError):
        is_working_day(stamp, HOLIDAYS)
    with pytest.raises(TypeError):
        add_working_days(stamp, 1, HOLIDAYS)
    with pytest.raises(TypeError):
        working_days_remaining(stamp, date(2026, 10, 30), HOLIDAYS)
    with pytest.raises(TypeError):
        working_days_remaining(date(2026, 10, 30), stamp, HOLIDAYS)


def test_zero_remaining_does_not_mean_due_today_on_a_weekend():
    # The S2b countdown must use today > due to determine overdue status.
    due = date(2026, 11, 20)
    assert working_days_remaining(date(2026, 11, 20), due, HOLIDAYS) == 0
    assert working_days_remaining(date(2026, 11, 21), due, HOLIDAYS) == 0
    assert working_days_remaining(date(2026, 11, 22), due, HOLIDAYS) == 0
    assert working_days_remaining(date(2026, 11, 23), due, HOLIDAYS) == -1


def test_add_working_days_rejects_a_start_date_outside_loaded_years():
    # R-DATE-02: check the start even when the result would fall in range.
    with pytest.raises(HolidayRangeError):
        add_working_days(date(2025, 12, 31), 1, HOLIDAYS)
