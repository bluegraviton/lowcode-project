"""Intake milestones (A-2, R-DATE-01, R-DATE-02, SC-02).

Expected dates are hand-derived literals. Holidays: Mon 26 Oct 2026, Fri 26 Mar
2027 (Good Friday), Mon 29 Mar 2027 (Easter Monday) and Mon 3 May 2027.
"""

from datetime import date, datetime, timezone

import pytest

from app.config import (
    MILESTONE_ACKNOWLEDGEMENT,
    MILESTONE_FINAL_RESPONSE,
    MILESTONE_PROGRESS_UPDATE,
    MILESTONE_UNRESOLVED_NOTIFICATION,
    WAIVER_MISSED,
    WAIVER_NOT_APPLICABLE,
)
from app.core.db import db, transaction
from app.core.holidays import services as holiday_services
from app.deadlines.working_days import HolidayRangeError
from app.features.milestones import repository, services


@pytest.fixture
def complaint_id(holidays_loaded, make_complaint, make_user):
    handler = make_user()
    return make_complaint(handler.id, with_milestones=False).id


def create(app, complaint_id, received):
    with app.app_context():
        with transaction():
            services.create_intake_milestones(
                complaint_id, received, holiday_services.holiday_dates()
            )
        return {(m.type, m.sequence): m for m in repository.list_for_complaint(complaint_id)}


def test_october_2026_complaint_has_the_three_intake_deadlines(app, complaint_id):
    # Received Thu 22 Oct 2026; Mon 26 Oct is a holiday.
    milestones = create(app, complaint_id, date(2026, 10, 22))
    assert set(milestones) == {
        (MILESTONE_ACKNOWLEDGEMENT, 1),
        (MILESTONE_PROGRESS_UPDATE, 1),
        (MILESTONE_UNRESOLVED_NOTIFICATION, 1),
    }
    assert milestones[(MILESTONE_ACKNOWLEDGEMENT, 1)].due_date == date(2026, 10, 30)
    assert milestones[(MILESTONE_PROGRESS_UPDATE, 1)].due_date == date(2026, 11, 20)
    assert milestones[(MILESTONE_UNRESOLVED_NOTIFICATION, 1)].due_date == date(2026, 12, 18)


def test_easter_2027_complaint_has_the_three_intake_deadlines(app, complaint_id):
    # Received Wed 24 Mar 2027; Good Friday 26 Mar and Easter Monday 29 Mar are
    # skipped; Mon 3 May 2027 is a holiday.
    milestones = create(app, complaint_id, date(2027, 3, 24))
    assert milestones[(MILESTONE_ACKNOWLEDGEMENT, 1)].due_date == date(2027, 4, 2)
    assert milestones[(MILESTONE_PROGRESS_UPDATE, 1)].due_date == date(2027, 4, 23)
    assert milestones[(MILESTONE_UNRESOLVED_NOTIFICATION, 1)].due_date == date(2027, 5, 24)


def test_late_friday_receipt_counts_from_the_next_working_day(app, complaint_id):
    # Received Fri 6 Nov 2026 at any hour: day 1 is Mon 9 Nov; day 5 is Fri 13 Nov.
    milestones = create(app, complaint_id, date(2026, 11, 6))
    assert milestones[(MILESTONE_ACKNOWLEDGEMENT, 1)].due_date == date(2026, 11, 13)


def test_new_milestones_are_open_and_not_waived(app, complaint_id):
    for milestone in create(app, complaint_id, date(2026, 10, 22)).values():
        assert milestone.completed_at is None
        assert milestone.completed_correspondence_id is None
        assert milestone.waived_at is None and milestone.waived_reason is None
        assert milestone.created_at.tzinfo is not None


def test_creating_milestones_does_not_commit(app, complaint_id):  # A-2
    with app.app_context():
        services.create_intake_milestones(
            complaint_id, date(2026, 10, 22), holiday_services.holiday_dates()
        )
        db.session.rollback()
        assert repository.list_for_complaint(complaint_id) == []


def test_a_receipt_date_outside_the_calendar_raises(app, complaint_id):  # R-DATE-02
    with app.app_context():
        with pytest.raises(HolidayRangeError):
            services.create_intake_milestones(
                complaint_id, date(2028, 1, 4), holiday_services.holiday_dates()
            )


def test_a_due_date_outside_the_calendar_raises_and_writes_nothing(app, complaint_id):
    # Received Wed 15 Dec 2027: the 40-working-day date falls in 2028.
    with app.app_context():
        with pytest.raises(HolidayRangeError):
            services.create_intake_milestones(
                complaint_id, date(2027, 12, 15), holiday_services.holiday_dates()
            )
        db.session.rollback()
        assert repository.list_for_complaint(complaint_id) == []


def test_waiver_reason_follows_r_close_03():
    sent = date(2026, 4, 9)
    assert services.waiver_reason(date(2026, 4, 8), sent) == WAIVER_MISSED
    assert services.waiver_reason(date(2026, 4, 9), sent) == WAIVER_NOT_APPLICABLE
    assert services.waiver_reason(date(2026, 4, 10), sent) == WAIVER_NOT_APPLICABLE


def test_seed_milestones_for_a_closed_complaint(app, complaint_id):
    # Case of CMP-2026-0001: received Tue 3 Mar 2026, created 3 Mar 10:00 UTC,
    # completed 1 Apr, closed 9 Apr 2026.
    created = datetime(2026, 3, 3, 10, 0, tzinfo=timezone.utc)
    completed = datetime(2026, 4, 1, 9, 0, tzinfo=timezone.utc)
    closed = datetime(2026, 4, 9, 9, 0, tzinfo=timezone.utc)
    with app.app_context():
        with transaction():
            services.create_seed_milestones(
                complaint_id,
                date(2026, 3, 3),
                created,
                acknowledged_at=created,
                investigation_completed_at=completed,
                closed_at=closed,
                holidays=holiday_services.holiday_dates(),
            )
        found = {(m.type, m.sequence): m for m in repository.list_for_complaint(complaint_id)}
    assert set(found) == {
        (MILESTONE_ACKNOWLEDGEMENT, 1),
        (MILESTONE_PROGRESS_UPDATE, 1),
        (MILESTONE_UNRESOLVED_NOTIFICATION, 1),
        (MILESTONE_FINAL_RESPONSE, 1),
    }
    assert found[(MILESTONE_ACKNOWLEDGEMENT, 1)].due_date == date(2026, 3, 10)
    assert found[(MILESTONE_ACKNOWLEDGEMENT, 1)].completed_at == created
    progress = found[(MILESTONE_PROGRESS_UPDATE, 1)]
    assert progress.due_date == date(2026, 4, 1)  # due before 9 Apr
    assert (progress.waived_reason, progress.waived_at) == (WAIVER_MISSED, closed)
    notice = found[(MILESTONE_UNRESOLVED_NOTIFICATION, 1)]
    assert notice.due_date == date(2026, 5, 1)  # due after 9 Apr
    assert (notice.waived_reason, notice.waived_at) == (WAIVER_NOT_APPLICABLE, closed)
    final = found[(MILESTONE_FINAL_RESPONSE, 1)]
    assert final.due_date == date(2026, 4, 10)  # 1 Apr + 5 WD; 3 and 6 Apr skipped
    assert final.completed_at == closed and final.waived_at is None


def test_seed_milestones_for_a_logged_complaint(app, complaint_id):
    # CMP-2026-0008: received Mon 9 Nov 2026, nothing completed.
    created = datetime(2026, 11, 9, 10, 0, tzinfo=timezone.utc)
    with app.app_context():
        with transaction():
            services.create_seed_milestones(
                complaint_id,
                date(2026, 11, 9),
                created,
                acknowledged_at=None,
                investigation_completed_at=None,
                closed_at=None,
                holidays=holiday_services.holiday_dates(),
            )
        found = {(m.type, m.sequence): m for m in repository.list_for_complaint(complaint_id)}
    assert set(found) == {
        (MILESTONE_ACKNOWLEDGEMENT, 1),
        (MILESTONE_PROGRESS_UPDATE, 1),
        (MILESTONE_UNRESOLVED_NOTIFICATION, 1),
    }
    assert found[(MILESTONE_ACKNOWLEDGEMENT, 1)].due_date == date(2026, 11, 16)
    assert found[(MILESTONE_ACKNOWLEDGEMENT, 1)].completed_at is None
    assert found[(MILESTONE_UNRESOLVED_NOTIFICATION, 1)].due_date == date(2027, 1, 6)
