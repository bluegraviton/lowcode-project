"""Acknowledgement draft (Core Spec Section 6, V-02, D-10). Draft only: nothing is sent."""

from datetime import date, datetime, timezone

import pytest
from sqlalchemy import select

from app.config import (
    DEMONSTRATION_NOTICE,
    FSPO_ADDRESS,
    FSPO_PHONE,
    FSPO_WEBSITE,
    MESSAGE_ACKNOWLEDGEMENT,
    MESSAGE_STATUS_DRAFT,
    RECIPIENT_COMPLAINANT,
    TEMPLATE_VERSIONS,
)
from app.core import clock
from app.core.db import db
from app.features.correspondence import repository, services
from app.features.correspondence.models import Correspondence


@pytest.fixture
def complaint(make_complaint, make_user):
    return make_complaint(make_user().id)


def create(app, complaint, **overrides):
    values = dict(
        complaint_id=complaint.id,
        reference="CMP-2026-0042",
        complainant_name="Test Person",
        complainant_email="person@example.com",
        received_date=date(2026, 10, 22),
        description="The windscreen claim was refused.",
        contact_name="Aoife Marlowe",
    )
    values.update(overrides)
    with app.app_context():
        record = services.create_acknowledgement_draft(**values)
        db.session.commit()
        return record


def test_the_draft_has_the_fixed_fields(app, complaint):
    record = create(app, complaint)
    assert record.complaint_id == complaint.id
    assert record.message_type == MESSAGE_ACKNOWLEDGEMENT
    assert record.recipient_type == RECIPIENT_COMPLAINANT
    assert record.recipient_email == "person@example.com"
    assert record.status == MESSAGE_STATUS_DRAFT
    assert record.template_version == TEMPLATE_VERSIONS[MESSAGE_ACKNOWLEDGEMENT]
    assert record.subject == "Acknowledgement of your complaint CMP-2026-0042"
    assert record.created_at.tzinfo is not None


def test_authorised_and_sent_fields_stay_empty(app, complaint):
    record = create(app, complaint)
    assert (record.authorised_by_id, record.authorised_at) == (None, None)
    assert (record.sent_by_id, record.sent_at, record.transport) == (None, None, None)


def test_the_body_has_the_mandatory_content(app, complaint):  # Core Spec 6 table
    body = create(app, complaint).body
    assert DEMONSTRATION_NOTICE == "DEMONSTRATION \u2014 wording not legally reviewed"
    assert DEMONSTRATION_NOTICE in body
    assert "CMP-2026-0042" in body and "22 October 2026" in body  # reference and date received
    assert "The windscreen claim was refused." in body  # complaint as understood
    assert "5 working days" in body and "20 working days" in body and "40 working days" in body
    assert "Aoife Marlowe" in body  # named contact
    assert "Dear Test Person" in body
    for fspo in (FSPO_ADDRESS, FSPO_PHONE, FSPO_WEBSITE):  # referral right and contact
        assert fspo in body
    assert "Ombudsman" in body


def test_dollar_signs_in_the_complaint_text_are_not_expanded(app, complaint):
    body = create(app, complaint, description="Charged $5 twice, see $reference.").body
    assert "Charged $5 twice, see $reference." in body


def test_the_stored_row_matches_the_returned_record(app, complaint):
    record = create(app, complaint)
    with app.app_context():
        row = db.session.execute(select(Correspondence)).scalar_one()
        assert (row.id, row.body, row.subject) == (record.id, record.body, record.subject)
        assert repository.list_for_complaint(complaint.id) == [record]


def test_creating_a_draft_does_not_commit(app, complaint):  # A-2
    with app.app_context():
        services.create_acknowledgement_draft(
            complaint_id=complaint.id,
            reference="CMP-2026-0042",
            complainant_name="T",
            complainant_email="t@example.com",
            received_date=date(2026, 10, 22),
            description="d",
            contact_name="C",
        )
        db.session.rollback()
        assert repository.list_for_complaint(complaint.id) == []


def test_the_timestamp_comes_from_the_clock(app, complaint, monkeypatch):
    fixed = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(clock, "now", lambda: fixed)
    assert create(app, complaint).created_at == fixed
