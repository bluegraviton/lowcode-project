"""Intake service (A-2, SC-03, R-SEC-01, R-DATE-01, R-DATE-02, SC-07).

Expected dates are hand-derived literals (see test_milestones_intake.py for the
calendar notes). The clock is patched so every test is date-independent.
"""

from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.config import (
    ACTION_COMPLAINT_CREATED,
    ACTION_PERMISSION_DENIED,
    MESSAGE_STATUS_DRAFT,
    ROLE_COMPLIANCE,
    STATUS_LOGGED,
)
from app.core import clock
from app.core.audit.models import AuditEvent
from app.core.db import db
from app.core.errors import PermissionDenied, ValidationFailed
from app.core.holidays.models import PublicHoliday
from app.features.complaints import repository, services
from app.features.complaints.services import ComplaintData
from app.features.correspondence import services as correspondence_services
from app.features.correspondence.models import Correspondence
from app.features.milestones import repository as milestone_repository
from app.features.milestones import services as milestone_services


def at(monkeypatch, year, month, day, hour=12, minute=0):
    """Fix the clock (UTC)."""
    moment = datetime(year, month, day, hour, minute, tzinfo=timezone.utc)
    monkeypatch.setattr(clock, "now", lambda: moment)
    return moment


GOOD = ComplaintData(
    complainant_name="  Test Person ",
    complainant_email="  Person@Example.COM ",
    complainant_phone="0870000000",
    received_date=date(2026, 10, 22),
    received_channel="phone",
    product="motor",
    category="claims_handling",
    description="Synthetic: the windscreen claim was refused.",
    receipt_note="Phoned the desk",
)


@pytest.fixture
def handler(holidays_loaded, make_user, actor_for, monkeypatch):
    make_user(email="handler.one@example.com", name="Hannah Handler")
    at(monkeypatch, 2026, 11, 2)
    with holidays_loaded.app_context():
        return actor_for("handler.one@example.com")


def counts(app):
    with app.app_context():
        return {
            "complaints": len(repository.list_complaints()),
            "milestones": sum(
                len(milestone_repository.list_for_complaint(c.id))
                for c in repository.list_complaints()
            ),
            "correspondence": db.session.query(Correspondence).count(),
            "created_events": db.session.query(AuditEvent)
            .filter(AuditEvent.action == ACTION_COMPLAINT_CREATED)
            .count(),
            "all_events": db.session.query(AuditEvent).count(),
        }


def create(app, actor, data=GOOD):
    with app.app_context():
        return services.create_complaint(actor, data)


# --- success --------------------------------------------------------------------


def test_success_stores_one_complaint_three_milestones_one_draft_one_audit_event(
    app, handler
):  # A-2
    complaint = create(app, handler)
    assert counts(app) == {
        "complaints": 1,
        "milestones": 3,
        "correspondence": 1,
        "created_events": 1,
        "all_events": counts(app)["all_events"],
    }
    with app.app_context():
        event = db.session.execute(
            select(AuditEvent).where(AuditEvent.action == ACTION_COMPLAINT_CREATED)
        ).scalar_one()
        assert (event.actor_id, event.complaint_id) == (handler.id, complaint.id)
        assert event.change_details == {"reference": complaint.reference}


def test_the_created_complaint_has_the_initial_values(app, handler):
    complaint = create(app, handler)
    assert complaint.reference == "CMP-2026-0001"
    assert complaint.status == STATUS_LOGGED and complaint.revision == 1
    assert complaint.redress_amount == Decimal("0.00")
    assert complaint.handler_id == handler.id
    assert (
        complaint.created_at
        == complaint.updated_at
        == datetime(2026, 11, 2, 12, 0, tzinfo=timezone.utc)
    )
    assert (complaint.findings, complaint.outcome, complaint.completed_at, complaint.closed_at) == (
        None,
    ) * 4
    assert (complaint.root_cause_category, complaint.day40_outcome) == (None, None)


def test_fields_are_stripped_and_the_email_is_normalised(app, handler):
    complaint = create(app, handler)
    assert complaint.complainant_name == "Test Person"
    assert complaint.complainant_email == "person@example.com"
    assert complaint.complainant_phone == "0870000000"
    assert complaint.receipt_note == "Phoned the desk"
    assert complaint.received_date == date(2026, 10, 22)
    assert (complaint.received_channel, complaint.product) == ("phone", "motor")


def test_optional_fields_may_be_empty(app, handler):
    complaint = create(app, handler, replace(GOOD, complainant_phone="  ", receipt_note=""))
    assert (complaint.complainant_phone, complaint.receipt_note) == (None, None)


def test_the_acknowledgement_draft_goes_to_the_normalised_email(app, handler):
    complaint = create(app, handler)
    with app.app_context():
        draft = db.session.execute(select(Correspondence)).scalar_one()
    assert draft.complaint_id == complaint.id
    assert draft.recipient_email == "person@example.com"
    assert draft.status == MESSAGE_STATUS_DRAFT
    assert "Hannah Handler" in draft.body and "CMP-2026-0001" in draft.body
    assert "22 October 2026" in draft.body


def test_deadlines_for_a_thursday_in_october_2026(app, handler):  # SC-02, R-DATE-01
    complaint = create(app, handler)
    with app.app_context():
        due = {m.type: m.due_date for m in milestone_repository.list_for_complaint(complaint.id)}
    assert due == {
        "acknowledgement": date(2026, 10, 30),
        "progress_update": date(2026, 11, 20),
        "unresolved_notification": date(2026, 12, 18),
    }


def test_deadlines_across_easter_2027(app, handler, monkeypatch):  # SC-02
    at(monkeypatch, 2027, 3, 25)
    complaint = create(app, handler, replace(GOOD, received_date=date(2027, 3, 24)))
    with app.app_context():
        due = {m.type: m.due_date for m in milestone_repository.list_for_complaint(complaint.id)}
    assert due == {
        "acknowledgement": date(2027, 4, 2),
        "progress_update": date(2027, 4, 23),
        "unresolved_notification": date(2027, 5, 24),
    }


def test_a_late_friday_receipt_counts_from_monday(app, handler, monkeypatch):  # R-DATE-02
    at(monkeypatch, 2026, 11, 6, hour=23, minute=30)  # Friday 23:30 in Dublin (GMT)
    complaint = create(app, handler, replace(GOOD, received_date=date(2026, 11, 6)))
    with app.app_context():
        due = {m.type: m.due_date for m in milestone_repository.list_for_complaint(complaint.id)}
    assert due == {
        "acknowledgement": date(2026, 11, 13),
        "progress_update": date(2026, 12, 4),
        "unresolved_notification": date(2027, 1, 5),
    }


# --- received date (SC-03) ------------------------------------------------------


def test_today_is_accepted(app, handler):
    assert create(
        app, handler, replace(GOOD, received_date=date(2026, 11, 2))
    ).received_date == date(2026, 11, 2)


def test_tomorrow_is_rejected_and_nothing_is_stored(app, handler):
    before = counts(app)
    with pytest.raises(ValidationFailed) as error:
        create(app, handler, replace(GOOD, received_date=date(2026, 11, 3)))
    assert "future" in str(error.value).lower()
    assert counts(app) == before


def test_the_dublin_date_decides_not_the_utc_date(app, handler, monkeypatch):  # R-DATE-02
    at(monkeypatch, 2026, 6, 30, hour=23, minute=30)  # 00:30 on 1 July in Dublin
    assert create(
        app, handler, replace(GOOD, received_date=date(2026, 7, 1))
    ).received_date == date(2026, 7, 1)
    with pytest.raises(ValidationFailed):
        create(app, handler, replace(GOOD, received_date=date(2026, 7, 2)))


def test_the_dublin_date_in_winter_is_the_utc_date(app, handler, monkeypatch):
    at(monkeypatch, 2026, 12, 15, hour=23, minute=30)  # still 15 December in Dublin
    with pytest.raises(ValidationFailed):
        create(app, handler, replace(GOOD, received_date=date(2026, 12, 16)))
    create(app, handler, replace(GOOD, received_date=date(2026, 12, 15)))


@pytest.mark.parametrize("bad", [None, "2026-10-22", datetime(2026, 10, 22, 9, 0)])
def test_the_received_date_must_be_a_date(app, handler, bad):
    with pytest.raises(ValidationFailed):
        create(app, handler, replace(GOOD, received_date=bad))


def test_an_old_date_is_accepted_if_the_calendar_covers_it(app, handler):
    create(app, handler, replace(GOOD, received_date=date(2026, 1, 5)))


# --- field validation (R-SEC-01) -------------------------------------------------


@pytest.mark.parametrize(
    "field, value",
    [
        ("complainant_name", ""),
        ("complainant_name", "   "),
        ("complainant_name", "n" * 121),
        ("complainant_email", ""),
        ("complainant_email", "not-an-email"),
        ("complainant_email", "a@b"),
        ("complainant_email", "a b@example.com"),
        ("complainant_email", "a" * 250 + "@example.com"),
        ("complainant_phone", "1" * 31),
        ("received_channel", "fax"),
        ("received_channel", ""),
        ("product", "boat"),
        ("category", "complaints"),
        ("description", ""),
        ("description", "  "),
        ("description", "d" * 2001),
        ("receipt_note", "n" * 501),
    ],
)
def test_invalid_fields_are_refused_and_nothing_is_stored(app, handler, field, value):
    before = counts(app)
    with pytest.raises(ValidationFailed):
        create(app, handler, replace(GOOD, **{field: value}))
    assert counts(app) == before


def test_values_at_the_limits_are_accepted(app, handler):
    create(
        app,
        handler,
        replace(
            GOOD,
            complainant_name="n" * 120,
            complainant_phone="1" * 30,
            description="d" * 2000,
            receipt_note="r" * 500,
            complainant_email="a" * 242 + "@example.com",
        ),
    )


def test_every_problem_is_reported_together(app, handler):
    with pytest.raises(ValidationFailed) as error:
        create(app, handler, replace(GOOD, complainant_name="", description="", product="boat"))
    assert len(error.value.problems) == 3


def test_every_channel_product_and_category_in_config_is_accepted(app, handler):
    from app.config import CATEGORIES, CHANNELS, PRODUCTS

    for field, values in (
        ("received_channel", CHANNELS),
        ("product", PRODUCTS),
        ("category", CATEGORIES),
    ):
        for value in values:
            create(app, handler, replace(GOOD, **{field: value}))


# --- roles (D-2, SC-07) -----------------------------------------------------------


def test_a_reviewer_cannot_create_a_complaint_and_the_denial_is_audited(
    app, holidays_loaded, make_user, actor_for, monkeypatch
):
    make_user(role=ROLE_COMPLIANCE, email="reviewer.one@example.com")
    at(monkeypatch, 2026, 11, 2)
    with holidays_loaded.app_context():
        reviewer = actor_for("reviewer.one@example.com")
    before = counts(app)
    with pytest.raises(PermissionDenied):
        create(app, reviewer)
    after = counts(app)
    assert {k: v for k, v in after.items() if k != "all_events"} == {
        k: v for k, v in before.items() if k != "all_events"
    }
    with app.app_context():
        denied = db.session.execute(
            select(AuditEvent).where(AuditEvent.action == ACTION_PERMISSION_DENIED)
        ).scalar_one()
        assert denied.actor_id == reviewer.id
        assert denied.change_details == {"required_roles": ["handler"], "actor_role": "compliance"}


# --- holiday calendar -------------------------------------------------------------


def test_an_empty_holiday_table_refuses_and_names_the_command(
    app, make_user, actor_for, monkeypatch
):
    make_user(email="h@example.com")
    at(monkeypatch, 2026, 11, 2)
    with app.app_context():
        actor = actor_for("h@example.com")
    with pytest.raises(ValidationFailed) as error:
        create(app, actor)
    assert "load-holidays" in str(error.value)
    assert counts(app)["complaints"] == 0


def test_an_incomplete_holiday_table_refuses(app, handler):  # SC-02
    with app.app_context():
        db.session.execute(db.delete(PublicHoliday).where(PublicHoliday.date == date(2026, 4, 6)))
        db.session.commit()
    with pytest.raises(ValidationFailed) as error:
        create(app, handler)
    assert "2026-04-06" in str(error.value) and "load-holidays" in str(error.value)
    assert counts(app)["complaints"] == 0


def test_a_due_date_beyond_the_calendar_is_refused_with_a_clear_message(
    app, handler, monkeypatch
):  # R-DATE-02
    at(monkeypatch, 2027, 12, 20)
    with pytest.raises(ValidationFailed) as error:
        create(app, handler, replace(GOOD, received_date=date(2027, 12, 15)))
    assert "holiday" in str(error.value).lower()
    assert counts(app)["complaints"] == 0


def test_a_receipt_date_beyond_the_calendar_is_refused(app, handler, monkeypatch):
    at(monkeypatch, 2028, 1, 5)
    with pytest.raises(ValidationFailed):
        create(app, handler, replace(GOOD, received_date=date(2028, 1, 4)))
    assert counts(app)["complaints"] == 0


# --- atomicity (A-2) ----------------------------------------------------------------


def test_a_failure_in_the_draft_step_rolls_everything_back(app, handler, monkeypatch):  # A-2
    before = counts(app)

    def boom(**kwargs):
        raise RuntimeError("draft failed")

    monkeypatch.setattr(correspondence_services, "create_acknowledgement_draft", boom)
    with pytest.raises(RuntimeError):
        create(app, handler)
    assert counts(app) == before  # complaint, milestones, draft and audit all absent


def test_a_failure_in_the_milestone_step_rolls_everything_back(app, handler, monkeypatch):  # A-2
    before = counts(app)

    def boom(*args, **kwargs):
        raise RuntimeError("milestones failed")

    monkeypatch.setattr(milestone_services, "create_intake_milestones", boom)
    with pytest.raises(RuntimeError):
        create(app, handler)
    assert counts(app) == before


def test_a_failure_in_the_audit_step_rolls_everything_back(app, handler, monkeypatch):  # A-2
    from app.core.audit import services as audit

    before = counts(app)

    def boom(*args, **kwargs):
        raise RuntimeError("audit failed")

    monkeypatch.setattr(audit, "record_event", boom)
    with pytest.raises(RuntimeError):
        create(app, handler)
    assert counts(app) == before


def test_a_complaint_can_be_created_after_a_rolled_back_attempt(app, handler, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(
            correspondence_services,
            "create_acknowledgement_draft",
            lambda **k: (_ for _ in ()).throw(RuntimeError("x")),
        )
        with pytest.raises(RuntimeError):
            create(app, handler)
    assert create(app, handler).reference == "CMP-2026-0001"  # the sequence was not consumed


# --- references (D-3) ------------------------------------------------------------------


def test_the_first_new_complaint_after_the_seed_is_0009(seeded, actor_for, monkeypatch):
    at(monkeypatch, 2026, 11, 30)
    with seeded.app_context():
        actor = actor_for("aoife.marlowe@example.com")
        first = services.create_complaint(actor, replace(GOOD, received_date=date(2026, 11, 27)))
        second = services.create_complaint(actor, replace(GOOD, received_date=date(2026, 11, 27)))
    assert (first.reference, second.reference) == ("CMP-2026-0009", "CMP-2026-0010")


def test_the_sequence_restarts_in_a_new_year_using_the_dublin_date(app, handler, monkeypatch):
    create(app, handler)
    at(monkeypatch, 2026, 12, 31, hour=23, minute=30)  # still 2026 in Dublin
    assert create(app, handler).reference == "CMP-2026-0002"
    at(monkeypatch, 2027, 1, 5)
    assert (
        create(app, handler, replace(GOOD, received_date=date(2027, 1, 4))).reference
        == "CMP-2027-0001"
    )


def test_a_reference_collision_reports_try_again_and_writes_nothing(
    seeded, actor_for, monkeypatch
):  # D-3
    at(monkeypatch, 2026, 11, 30)
    monkeypatch.setattr(repository, "next_reference_sequence", lambda year: 1)  # 0001 exists
    with seeded.app_context():
        actor = actor_for("aoife.marlowe@example.com")
    before = counts(seeded)
    with pytest.raises(ValidationFailed) as error:
        create(seeded, actor, replace(GOOD, received_date=date(2026, 11, 27)))
    assert "try again" in str(error.value).lower()
    assert counts(seeded) == before


def test_the_sequence_limit_is_refused_not_overflowed(app, handler, monkeypatch):
    monkeypatch.setattr(repository, "next_reference_sequence", lambda year: 10000)
    with pytest.raises(ValidationFailed):
        create(app, handler)
    assert counts(app)["complaints"] == 0
