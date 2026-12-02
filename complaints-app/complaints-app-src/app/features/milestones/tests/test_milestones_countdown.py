"""Countdown text (Core Spec 5.1 Display; R-DATE-02, D-12). Literals are hand-derived.

The test complaint is received Fri 6 Nov 2026, so the acknowledgement is due Fri
13 November 2026 (day 1 is Mon 9 Nov). The clock is patched in every test.
"""

from datetime import date, datetime, timezone

import pytest
from sqlalchemy import update

from app.config import (
    COUNTDOWN_DONE_LATE,
    COUNTDOWN_DONE_ON_TIME,
    COUNTDOWN_DUE_TODAY,
    COUNTDOWN_OPEN,
    COUNTDOWN_OVERDUE,
    COUNTDOWN_WAIVED,
    MILESTONE_NEXT_ACTIONS,
    MILESTONE_UNRESOLVED_NOTIFICATION,
)
from app.core import clock
from app.core.db import db
from app.core.holidays.models import PublicHoliday
from app.features.milestones import services
from app.features.milestones.models import Milestone

DUE = "13 November 2026"


def at(monkeypatch, year, month, day, hour=12, minute=0):
    moment = datetime(year, month, day, hour, minute, tzinfo=timezone.utc)
    monkeypatch.setattr(clock, "now", lambda: moment)


@pytest.fixture
def case(app, make_complaint, make_user):
    complaint = make_complaint(make_user().id, received_date=date(2026, 11, 6))
    return app, complaint


def rows(app, complaint):
    with app.app_context():
        return {r.type: r for r in services.countdown_for_complaint(complaint.id)}


def ack(app, complaint):
    return rows(app, complaint)["acknowledgement"]


@pytest.mark.parametrize(
    "day, text, status",
    [
        ((2026, 11, 11), f"Acknowledgement due in 2 working days \u2014 {DUE}", COUNTDOWN_OPEN),
        ((2026, 11, 12), f"Acknowledgement due in 1 working day \u2014 {DUE}", COUNTDOWN_OPEN),
        ((2026, 11, 13), f"Acknowledgement due today \u2014 {DUE}", COUNTDOWN_DUE_TODAY),
        (
            (2026, 11, 16),
            f"Acknowledgement overdue by 1 working day \u2014 was due {DUE}",
            COUNTDOWN_OVERDUE,
        ),
        (
            (2026, 11, 17),
            f"Acknowledgement overdue by 2 working days \u2014 was due {DUE}",
            COUNTDOWN_OVERDUE,
        ),
        # Saturday and Sunday: the working-day count is 0 but the deadline has passed (D-12).
        ((2026, 11, 14), f"Acknowledgement overdue \u2014 was due {DUE}", COUNTDOWN_OVERDUE),
        ((2026, 11, 15), f"Acknowledgement overdue \u2014 was due {DUE}", COUNTDOWN_OVERDUE),
    ],
)
def test_open_acknowledgement_text(case, monkeypatch, day, text, status):
    app, complaint = case
    at(monkeypatch, *day)
    row = ack(app, complaint)
    assert row.headline == text
    assert row.status_code == status


def test_the_weekend_never_says_by_0(case, monkeypatch):
    app, complaint = case
    at(monkeypatch, 2026, 11, 14)
    assert "by 0" not in ack(app, complaint).headline


def test_overdue_is_decided_by_comparing_dates_not_by_the_count(case, monkeypatch):  # D-12
    app, complaint = case
    at(monkeypatch, 2026, 11, 14)
    row = ack(app, complaint)
    assert row.status_code == COUNTDOWN_OVERDUE
    assert row.working_days_text == "Overdue"


def test_working_days_column_text(case, monkeypatch):
    app, complaint = case
    expected = {
        (2026, 11, 11): "2 working days left",
        (2026, 11, 12): "1 working day left",
        (2026, 11, 13): "Due today",
        (2026, 11, 16): "1 working day overdue",
        (2026, 11, 17): "2 working days overdue",
    }
    for day, text in expected.items():
        at(monkeypatch, *day)
        assert ack(app, complaint).working_days_text == text


def test_the_dublin_date_is_used_for_today(case, monkeypatch):  # R-DATE-02
    app, complaint = case
    at(monkeypatch, 2026, 11, 13, hour=23, minute=30)  # GMT: still Friday 13 November
    assert ack(app, complaint).status_code == COUNTDOWN_DUE_TODAY


def complete(app, complaint, kind, moment):
    with app.app_context():
        db.session.execute(
            update(Milestone)
            .where(Milestone.complaint_id == complaint.id, Milestone.type == kind)
            .values(completed_at=moment)
        )
        db.session.commit()


def test_completed_before_the_due_date_is_within_deadline(case, monkeypatch):
    app, complaint = case
    at(monkeypatch, 2026, 11, 20)
    complete(app, complaint, "acknowledgement", datetime(2026, 11, 12, 10, 0, tzinfo=timezone.utc))
    row = ack(app, complaint)
    assert row.headline == "Acknowledged 12 November 2026 \u2014 within deadline"
    assert row.status_code == COUNTDOWN_DONE_ON_TIME
    assert row.due_date == date(2026, 11, 13) and row.completed_date == date(2026, 11, 12)
    assert row.due_date_text == DUE and row.next_action is None


def test_completed_on_the_due_date_is_within_deadline(case, monkeypatch):
    app, complaint = case
    at(monkeypatch, 2026, 11, 20)
    complete(app, complaint, "acknowledgement", datetime(2026, 11, 13, 16, 0, tzinfo=timezone.utc))
    assert ack(app, complaint).headline == "Acknowledged 13 November 2026 \u2014 within deadline"


def test_completed_after_the_due_date_is_late_and_keeps_both_dates(case, monkeypatch):
    app, complaint = case
    at(monkeypatch, 2026, 11, 20)
    complete(app, complaint, "acknowledgement", datetime(2026, 11, 16, 10, 0, tzinfo=timezone.utc))
    row = ack(app, complaint)
    assert row.headline == "Acknowledged 16 November 2026 \u2014 late"
    assert row.status_code == COUNTDOWN_DONE_LATE
    assert (row.due_date_text, row.completed_date_text) == (DUE, "16 November 2026")


def test_lateness_uses_the_dublin_date_of_completion(
    app, make_complaint, make_user, monkeypatch
):  # R-DATE-02
    # Received Tue 23 Jun 2026: acknowledgement due Tue 30 Jun. Completed at
    # 23:30 UTC on 30 June, which is 00:30 BST on 1 July: late.
    complaint = make_complaint(make_user().id, received_date=date(2026, 6, 23))
    at(monkeypatch, 2026, 7, 10)
    complete(app, complaint, "acknowledgement", datetime(2026, 6, 30, 23, 30, tzinfo=timezone.utc))
    row = ack(app, complaint)
    assert row.due_date == date(2026, 6, 30)
    assert row.headline == "Acknowledged 1 July 2026 \u2014 late"


def test_waived_shows_the_reason_and_date(case, monkeypatch):
    app, complaint = case
    at(monkeypatch, 2026, 11, 20)
    with app.app_context():
        db.session.execute(
            update(Milestone)
            .where(Milestone.complaint_id == complaint.id, Milestone.type == "progress_update")
            .values(
                waived_at=datetime(2026, 11, 19, 9, 0, tzinfo=timezone.utc), waived_reason="missed"
            )
        )
        db.session.commit()
    row = rows(app, complaint)["progress_update"]
    assert row.status_code == COUNTDOWN_WAIVED
    assert row.headline == (
        "Progress update waived on 19 November 2026 \u2014 "
        "Missed: this was due before the final response was sent"
    )
    assert row.next_action is None


def test_each_open_row_shows_label_due_date_count_status_and_next_action(case, monkeypatch):
    app, complaint = case
    at(monkeypatch, 2026, 11, 11)
    found = rows(app, complaint)
    ack_row, progress, notice = (
        found["acknowledgement"],
        found["progress_update"],
        found["unresolved_notification"],
    )
    assert (ack_row.label, ack_row.due_date_text) == ("Acknowledgement", DUE)
    assert ack_row.status_label == "Open" and ack_row.next_action == "Send the acknowledgement."
    # Received Fri 6 Nov: progress update Fri 4 Dec 2026, day 40 Tue 5 Jan 2027.
    assert progress.due_date == date(2026, 12, 4)
    assert progress.headline == "Progress update due in 17 working days \u2014 4 December 2026"
    assert notice.due_date == date(2027, 1, 5)
    assert notice.next_action == MILESTONE_NEXT_ACTIONS[MILESTONE_UNRESOLVED_NOTIFICATION]
    assert "unless the final response is sent by day 40" in notice.next_action


def test_rows_are_in_due_date_order(case, monkeypatch):
    app, complaint = case
    at(monkeypatch, 2026, 11, 11)
    with app.app_context():
        due = [r.due_date for r in services.countdown_for_complaint(complaint.id)]
    assert due == sorted(due)


def test_without_a_usable_holiday_calendar_the_text_drops_the_count(case, monkeypatch):
    app, complaint = case
    with app.app_context():
        db.session.query(PublicHoliday).delete()
        db.session.commit()
    at(monkeypatch, 2026, 11, 16)
    assert ack(app, complaint).headline == f"Acknowledgement overdue \u2014 was due {DUE}"
    at(monkeypatch, 2026, 11, 11)
    assert ack(app, complaint).headline == f"Acknowledgement due \u2014 {DUE}"
    at(monkeypatch, 2026, 11, 13)
    assert ack(app, complaint).headline == f"Acknowledgement due today \u2014 {DUE}"


def test_today_outside_the_calendar_drops_the_count(case, monkeypatch):
    app, complaint = case
    at(monkeypatch, 2028, 3, 1)
    assert ack(app, complaint).headline == f"Acknowledgement overdue \u2014 was due {DUE}"
