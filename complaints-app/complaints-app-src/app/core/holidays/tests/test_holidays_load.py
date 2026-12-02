"""Holiday loader and calendar checks (SC-02, R-DATE-01, R-DATE-02, D-4)."""

from datetime import date

import pytest
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.config import ACTION_HOLIDAYS_LOADED, HOLIDAY_CALENDAR_IE
from app.core.audit.models import AuditEvent
from app.core.db import db
from app.core.errors import HolidayCalendarEmpty, HolidayCalendarIncomplete
from app.core.holidays import services
from app.core.holidays.models import PublicHoliday

GOOD_FRIDAYS = {2026: date(2026, 4, 3), 2027: date(2027, 3, 26)}
EASTER_MONDAYS = {2026: date(2026, 4, 6), 2027: date(2027, 3, 29)}


def row_dates():
    return {r.date for r in db.session.execute(select(PublicHoliday)).scalars()}


def test_first_load_inserts_the_22_dataset_rows(app):  # SC-02
    with app.app_context():
        result = services.load_holidays()
        assert (result.inserted, result.already_present) == (22, 0)
        assert len(row_dates()) == 22


def test_second_load_inserts_nothing(app):  # idempotent
    with app.app_context():
        services.load_holidays()
        result = services.load_holidays()
        assert (result.inserted, result.already_present) == (0, 22)
        assert db.session.execute(select(PublicHoliday)).scalars().all().__len__() == 22


def test_a_partial_table_is_topped_up_not_duplicated(app):
    with app.app_context():
        services.load_holidays()
        db.session.execute(delete(PublicHoliday).where(PublicHoliday.date == date(2026, 12, 25)))
        db.session.commit()
        result = services.load_holidays()
        assert (result.inserted, result.already_present) == (1, 21)


def test_rows_carry_the_ie_calendar_name(app):
    with app.app_context():
        services.load_holidays()
        calendars = {r.calendar for r in db.session.execute(select(PublicHoliday)).scalars()}
        assert calendars == {HOLIDAY_CALENDAR_IE}


def test_every_loaded_year_has_good_friday_and_easter_monday(app):  # SC-02
    with app.app_context():
        services.load_holidays()
        loaded = row_dates()
        assert {d.year for d in loaded} == {2026, 2027}
        for year in (2026, 2027):
            assert GOOD_FRIDAYS[year] in loaded
            assert EASTER_MONDAYS[year] in loaded


def test_holiday_dates_returns_a_frozenset_of_the_loaded_dates(app):
    with app.app_context():
        services.load_holidays()
        dates = services.holiday_dates()
        assert isinstance(dates, frozenset)
        assert len(dates) == 22
        assert date(2026, 10, 26) in dates


def test_an_empty_table_raises_and_names_the_command(app):  # R-DATE-02
    with app.app_context():
        with pytest.raises(HolidayCalendarEmpty) as error:
            services.holiday_dates()
        assert "load-holidays" in str(error.value)


def test_a_missing_dataset_row_in_a_present_year_raises_incomplete(app):  # SC-02
    with app.app_context():
        services.load_holidays()
        # Remove Easter Monday 2027: the year 2027 is still present in the table.
        db.session.execute(delete(PublicHoliday).where(PublicHoliday.date == date(2027, 3, 29)))
        db.session.commit()
        with pytest.raises(HolidayCalendarIncomplete) as error:
            services.holiday_dates()
        assert "2027-03-29" in str(error.value)
        assert "load-holidays" in str(error.value)


def test_a_missing_good_friday_is_detected(app):  # SC-02 / V-01
    with app.app_context():
        services.load_holidays()
        db.session.execute(delete(PublicHoliday).where(PublicHoliday.date == date(2026, 4, 3)))
        db.session.commit()
        with pytest.raises(HolidayCalendarIncomplete):
            services.holiday_dates()


def test_a_year_missing_entirely_is_left_to_the_date_functions(app):
    # D-4: incomplete means a present year lacks a dataset row. A year with no
    # rows is not "present"; app.deadlines raises HolidayRangeError for it.
    with app.app_context():
        services.load_holidays()
        db.session.execute(delete(PublicHoliday).where(PublicHoliday.date >= date(2027, 1, 1)))
        db.session.commit()
        assert {d.year for d in services.holiday_dates()} == {2026}


def test_load_writes_one_audit_event_with_counts(app):
    with app.app_context():
        services.load_holidays()
        services.load_holidays()
        events = db.session.execute(select(AuditEvent).order_by(AuditEvent.id)).scalars().all()
        assert [(e.action, e.actor_id, e.complaint_id) for e in events] == [
            (ACTION_HOLIDAYS_LOADED, None, None)
        ] * 2
        assert events[0].change_details == {
            "calendar": HOLIDAY_CALENDAR_IE,
            "inserted": 22,
            "already_present": 0,
        }
        assert events[1].change_details == {
            "calendar": HOLIDAY_CALENDAR_IE,
            "inserted": 0,
            "already_present": 22,
        }


def test_date_and_calendar_are_unique_in_the_database(app):  # SC-02
    with app.app_context():
        services.load_holidays()
        db.session.add(
            PublicHoliday(date=date(2026, 12, 25), name="Duplicate", calendar=HOLIDAY_CALENDAR_IE)
        )
        with pytest.raises(IntegrityError):
            db.session.flush()
        db.session.rollback()


def test_the_same_date_in_another_calendar_is_allowed(app):
    with app.app_context():
        services.load_holidays()
        db.session.add(PublicHoliday(date=date(2026, 12, 25), name="Other", calendar="XX"))
        db.session.flush()
        db.session.rollback()
