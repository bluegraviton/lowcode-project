"""Next-deadline summary for the list page (Core Spec 5.1, D-12)."""

from datetime import date, datetime, timezone

from sqlalchemy import event, update

from app.core import clock
from app.core.db import db
from app.features.milestones import services
from app.features.milestones.models import Milestone


def at(monkeypatch, y, m, d):
    moment = datetime(y, m, d, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(clock, "now", lambda: moment)


def test_the_earliest_open_milestone_is_reported(app, make_complaint, make_user, monkeypatch):
    complaint = make_complaint(make_user().id, received_date=date(2026, 11, 6))
    at(monkeypatch, 2026, 11, 11)
    with app.app_context():
        found = services.next_deadlines([complaint.id])[complaint.id]
    assert (found.label, found.due_date, found.due_date_text, found.overdue) == (
        "Acknowledgement",
        date(2026, 11, 13),
        "13 November 2026",
        False,
    )


def test_overdue_is_by_date_so_a_weekend_after_a_friday_is_overdue(
    app, make_complaint, make_user, monkeypatch
):
    complaint = make_complaint(make_user().id, received_date=date(2026, 11, 6))
    at(monkeypatch, 2026, 11, 14)  # Saturday after the Friday deadline
    with app.app_context():
        assert services.next_deadlines([complaint.id])[complaint.id].overdue is True
    at(monkeypatch, 2026, 11, 13)  # due today is not overdue
    with app.app_context():
        assert services.next_deadlines([complaint.id])[complaint.id].overdue is False


def test_completed_and_waived_milestones_are_skipped(app, make_complaint, make_user, monkeypatch):
    complaint = make_complaint(make_user().id, received_date=date(2026, 11, 6))
    at(monkeypatch, 2026, 11, 20)
    with app.app_context():
        db.session.execute(
            update(Milestone)
            .where(Milestone.type == "acknowledgement")
            .values(completed_at=datetime(2026, 11, 12, 9, 0, tzinfo=timezone.utc))
        )
        db.session.commit()
        found = services.next_deadlines([complaint.id])[complaint.id]
    assert (found.label, found.due_date) == ("Progress update", date(2026, 12, 4))


def test_no_open_milestone_gives_none(app, make_complaint, make_user, monkeypatch):
    complaint = make_complaint(make_user().id, received_date=date(2026, 11, 6))
    at(monkeypatch, 2026, 11, 20)
    with app.app_context():
        db.session.execute(
            update(Milestone).values(
                waived_at=datetime(2026, 11, 19, 9, 0, tzinfo=timezone.utc), waived_reason="missed"
            )
        )
        db.session.commit()
        assert services.next_deadlines([complaint.id]) == {complaint.id: None}


def test_a_complaint_without_milestones_gives_none_and_empty_input_is_empty(
    app, make_complaint, make_user
):
    complaint = make_complaint(make_user().id, with_milestones=False)
    with app.app_context():
        assert services.next_deadlines([complaint.id]) == {complaint.id: None}
        assert services.next_deadlines([]) == {}


def test_all_complaints_are_loaded_in_one_query(seeded):
    from app.features.complaints import repository

    statements = []

    def record(conn, cursor, statement, *rest):
        if "FROM milestones" in statement:
            statements.append(statement)

    with seeded.app_context():
        ids = [c.id for c in repository.list_complaints()]
        event.listen(db.engine, "before_cursor_execute", record)
        try:
            result = services.next_deadlines(ids)
        finally:
            event.remove(db.engine, "before_cursor_execute", record)
    assert len(ids) == 8 and set(result) == set(ids)
    assert len(statements) == 1
