"""Complaints repository on SQLite (Core Spec 9.1 stage B; D-3).

Stage-specific: SQLite. The same tests run unchanged on PostgreSQL at M1.
"""

from dataclasses import FrozenInstanceError, fields
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from app.core.db import transaction
from app.core.errors import DuplicateReference
from app.features.complaints import repository
from app.features.complaints.repository import Complaint, NewComplaint

NOW = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)


def new(handler_id, reference="CMP-2026-0001", **overrides):
    values = dict(
        reference=reference,
        handler_id=handler_id,
        complainant_name="Test Person",
        complainant_email="person@example.com",
        complainant_phone=None,
        received_date=date(2026, 11, 2),
        received_channel="email",
        receipt_note=None,
        product="home",
        category="claims_handling",
        description="Synthetic text.",
        status="logged",
        findings=None,
        root_cause_category=None,
        outcome=None,
        outcome_rationale=None,
        redress_amount=Decimal("0.00"),
        revision=1,
        completed_at=None,
        day40_outcome=None,
        closed_at=None,
        created_at=NOW,
        updated_at=NOW,
    )
    values.update(overrides)
    return NewComplaint(**values)


def test_new_complaint_has_every_complaint_field_except_the_id():
    assert [f.name for f in fields(NewComplaint)] == [
        f.name for f in fields(Complaint) if f.name != "id"
    ]


def test_add_then_get_round_trips_every_field(app, make_user):
    handler = make_user()
    with app.app_context():
        with transaction():
            added = repository.add_complaint(
                new(
                    handler.id,
                    complainant_phone="0870000000",
                    receipt_note="Phoned the desk",
                    redress_amount=Decimal("75.50"),
                )
            )
        found = repository.get_complaint(added.id)
    assert found == added
    assert isinstance(found, Complaint)
    assert found.redress_amount == Decimal("75.50")
    assert found.received_date == date(2026, 11, 2)
    assert found.created_at == NOW and found.created_at.tzinfo is not None
    assert found.revision == 1 and found.completed_at is None


def test_get_complaint_returns_none_for_an_unknown_id(app):
    with app.app_context():
        assert repository.get_complaint(999) is None


def test_get_by_reference(app, make_user):
    handler = make_user()
    with app.app_context():
        with transaction():
            added = repository.add_complaint(new(handler.id))
        assert repository.get_complaint_by_reference("CMP-2026-0001") == added
        assert repository.get_complaint_by_reference("CMP-2026-0002") is None


def test_records_are_immutable_snapshots(app, make_user):
    handler = make_user()
    with app.app_context():
        with transaction():
            added = repository.add_complaint(new(handler.id))
        with pytest.raises(FrozenInstanceError):
            added.status = "closed"


def test_list_complaints_returns_all_and_the_handler_filter_returns_own(app, make_user):
    first = make_user(email="a@example.com")
    second = make_user(email="b@example.com")
    with app.app_context():
        with transaction():
            repository.add_complaint(new(first.id, "CMP-2026-0001"))
            repository.add_complaint(new(second.id, "CMP-2026-0002"))
            repository.add_complaint(new(first.id, "CMP-2026-0003"))
        assert [c.reference for c in repository.list_complaints()] == [
            "CMP-2026-0001",
            "CMP-2026-0002",
            "CMP-2026-0003",
        ]
        assert [c.reference for c in repository.list_complaints_for_handler(first.id)] == [
            "CMP-2026-0001",
            "CMP-2026-0003",
        ]
        assert repository.list_complaints_for_handler(9999) == []


def test_next_reference_sequence_starts_at_one(app):
    with app.app_context():
        assert repository.next_reference_sequence(2026) == 1


def test_next_reference_sequence_is_highest_plus_one_even_with_gaps(app, make_user):
    handler = make_user()
    with app.app_context():
        with transaction():
            repository.add_complaint(new(handler.id, "CMP-2026-0001"))
            repository.add_complaint(new(handler.id, "CMP-2026-0008"))
            repository.add_complaint(new(handler.id, "CMP-2025-0120"))
        assert repository.next_reference_sequence(2026) == 9
        assert repository.next_reference_sequence(2025) == 121
        assert repository.next_reference_sequence(2027) == 1


def test_a_duplicate_reference_becomes_a_typed_error(app, make_user):  # D-3
    handler = make_user()
    with app.app_context():
        with transaction():
            repository.add_complaint(new(handler.id))
        with pytest.raises(DuplicateReference):
            with transaction():
                repository.add_complaint(new(handler.id, complainant_name="Second"))
        assert len(repository.list_complaints()) == 1


def test_other_integrity_errors_are_not_reported_as_a_duplicate(app):
    from sqlalchemy.exc import IntegrityError

    with app.app_context():
        with pytest.raises(IntegrityError):  # handler 999 does not exist
            with transaction():
                repository.add_complaint(new(999))


def test_sample_records_come_from_sample_data_as_copies(app):
    users = repository.sample_users()
    complaints = repository.sample_complaints()
    assert len(users) == 3 and len(complaints) == 8
    assert {u.email for u in users} >= {"aoife.marlowe@example.com"}
    assert all(isinstance(c, Complaint) for c in complaints)
    complaints.clear()
    assert len(repository.sample_complaints()) == 8
