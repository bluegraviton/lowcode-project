"""Seed service (D-5, SD-3). Expected dates are hand-derived literals.

Holidays used: 1 Jan, 2 Feb, 17 Mar, 3 Apr (Good Friday), 6 Apr (Easter Monday),
4 May, 1 Jun, 3 Aug, 26 Oct, 25 and 26 Dec 2026; 1 Jan 2027.
"""

from datetime import date

import pytest
from sqlalchemy import select

from app.config import (
    ACTION_COMPLAINT_CREATED,
    STATUS_APPROVED,
    STATUS_CLOSED,
    STATUS_INVESTIGATING,
    STATUS_LOGGED,
    STATUS_PENDING_APPROVAL,
    WAIVER_MISSED,
    WAIVER_NOT_APPLICABLE,
)
from app.config import (
    MILESTONE_ACKNOWLEDGEMENT as ACK,
)
from app.config import (
    MILESTONE_FINAL_RESPONSE as FINAL,
)
from app.config import (
    MILESTONE_PROGRESS_UPDATE as PROGRESS,
)
from app.config import (
    MILESTONE_UNRESOLVED_NOTIFICATION as NOTICE,
)
from app.core.audit.models import AuditEvent
from app.core.db import db
from app.core.errors import ValidationFailed
from app.features.auth import services as auth_services
from app.features.complaints import repository, services
from app.features.correspondence.models import Correspondence
from app.features.milestones import repository as milestone_repository
from conftest import TEST_PASSWORD

HANDLER_1 = "aoife.marlowe@example.com"
HANDLER_2 = "cathal.reddin@example.com"
REVIEWER = "niamh.kilbride@example.com"


def milestones_of(app, reference):
    with app.app_context():
        complaint = repository.get_complaint_by_reference(reference)
        return complaint, {
            (m.type, m.sequence): m for m in milestone_repository.list_for_complaint(complaint.id)
        }


def test_seed_creates_eight_complaints_in_all_five_statuses(seeded):
    with seeded.app_context():
        complaints = repository.list_complaints()
    assert len(complaints) == 8
    assert {c.status for c in complaints} == {
        STATUS_LOGGED,
        STATUS_INVESTIGATING,
        STATUS_PENDING_APPROVAL,
        STATUS_APPROVED,
        STATUS_CLOSED,
    }


def test_seed_is_idempotent(seeded):
    with seeded.app_context():
        before = (len(repository.list_complaints()), db.session.query(AuditEvent).count())
        result = services.seed_sample_data(None)
        after = (len(repository.list_complaints()), db.session.query(AuditEvent).count())
    assert before == after
    assert (result.complaints_created, result.complaints_skipped) == (0, 8)
    assert (result.users_created, result.users_reused) == (0, 3)


def test_seed_creates_the_three_sample_users_with_the_given_password(seeded):
    with seeded.app_context():
        roles = {
            e: auth_services.find_user_by_email(e).role for e in (HANDLER_1, HANDLER_2, REVIEWER)
        }
    assert roles == {HANDLER_1: "handler", HANDLER_2: "handler", REVIEWER: "compliance"}


def test_existing_sample_users_are_reused_not_recreated(holidays_loaded, make_user):
    existing = make_user(email=HANDLER_1, name="Already There")
    with holidays_loaded.app_context():
        assert services.missing_sample_users() == [HANDLER_2, REVIEWER]
        result = services.seed_sample_data(TEST_PASSWORD)
        user = auth_services.find_user_by_email(HANDLER_1)
    assert (result.users_created, result.users_reused) == (2, 1)
    assert user.id == existing.id and user.name == "Already There"


def test_no_prompt_is_needed_when_every_sample_user_exists(seeded):
    with seeded.app_context():
        assert services.missing_sample_users() == []


def test_a_password_is_required_only_when_a_user_must_be_created(holidays_loaded):
    with holidays_loaded.app_context():
        with pytest.raises(ValidationFailed):
            services.seed_sample_data(None)
        with pytest.raises(ValidationFailed):
            services.seed_sample_data("short")
        assert repository.list_complaints() == []
        assert auth_services.find_user_by_email(HANDLER_1) is None


def test_seed_needs_the_holiday_calendar_and_says_so(app):
    with app.app_context():
        with pytest.raises(ValidationFailed) as error:
            services.seed_sample_data(TEST_PASSWORD)
        assert "load-holidays" in str(error.value)
        assert repository.list_complaints() == []


def test_handlers_are_mapped_to_the_matching_real_users(seeded):
    with seeded.app_context():
        one = auth_services.find_user_by_email(HANDLER_1).id
        two = auth_services.find_user_by_email(HANDLER_2).id
        owners = {c.reference: c.handler_id for c in repository.list_complaints()}
    assert owners == {
        "CMP-2026-0001": one,
        "CMP-2026-0002": two,
        "CMP-2026-0003": one,
        "CMP-2026-0004": two,
        "CMP-2026-0005": one,
        "CMP-2026-0006": two,
        "CMP-2026-0007": one,
        "CMP-2026-0008": two,
    }


def test_each_seeded_complaint_has_a_creation_audit_event_with_no_actor(seeded):
    with seeded.app_context():
        events = (
            db.session.execute(
                select(AuditEvent).where(AuditEvent.action == ACTION_COMPLAINT_CREATED)
            )
            .scalars()
            .all()
        )
        by_id = {c.id: c.reference for c in repository.list_complaints()}
    assert len(events) == 8
    assert all(e.actor_id is None for e in events)
    assert {by_id[e.complaint_id] for e in events} == set(by_id.values())
    assert all(e.change_details == {"reference": by_id[e.complaint_id]} for e in events)


def test_no_correspondence_is_seeded(seeded):
    with seeded.app_context():
        assert db.session.query(Correspondence).count() == 0


def test_closed_complaint_one_has_the_sd3_milestones(seeded):
    complaint, found = milestones_of(seeded, "CMP-2026-0001")
    assert {k: found[k].due_date for k in found} == {
        (ACK, 1): date(2026, 3, 10),
        (PROGRESS, 1): date(2026, 4, 1),
        (NOTICE, 1): date(2026, 5, 1),
        (FINAL, 1): date(2026, 4, 10),
    }
    assert found[(ACK, 1)].completed_at == complaint.created_at
    assert found[(ACK, 1)].completed_correspondence_id is None
    assert found[(FINAL, 1)].completed_at == complaint.closed_at
    assert found[(PROGRESS, 1)].waived_reason == WAIVER_MISSED
    assert found[(NOTICE, 1)].waived_reason == WAIVER_NOT_APPLICABLE
    assert found[(PROGRESS, 1)].waived_at == complaint.closed_at


def test_closed_complaint_two_waives_both_routine_milestones_as_missed(seeded):
    complaint, found = milestones_of(seeded, "CMP-2026-0002")
    assert {k: found[k].due_date for k in found} == {
        (ACK, 1): date(2026, 4, 21),
        (PROGRESS, 1): date(2026, 5, 13),
        (NOTICE, 1): date(2026, 6, 11),
        (FINAL, 1): date(2026, 6, 29),
    }
    assert found[(PROGRESS, 1)].waived_reason == WAIVER_MISSED
    assert found[(NOTICE, 1)].waived_reason == WAIVER_MISSED
    assert found[(FINAL, 1)].completed_at == complaint.closed_at


def test_approved_complaint_has_an_open_final_response(seeded):
    complaint, found = milestones_of(seeded, "CMP-2026-0003")
    assert {k: found[k].due_date for k in found} == {
        (ACK, 1): date(2026, 9, 8),
        (PROGRESS, 1): date(2026, 9, 29),
        (NOTICE, 1): date(2026, 10, 28),
        (FINAL, 1): date(2026, 11, 4),
    }
    assert found[(ACK, 1)].completed_at == complaint.created_at
    assert found[(FINAL, 1)].completed_at is None and found[(FINAL, 1)].waived_at is None
    assert found[(PROGRESS, 1)].waived_at is None


def test_pending_approval_complaint_has_its_final_response_due_date(seeded):
    _, found = milestones_of(seeded, "CMP-2026-0004")
    assert {k: found[k].due_date for k in found} == {
        (ACK, 1): date(2026, 10, 13),
        (PROGRESS, 1): date(2026, 11, 4),
        (NOTICE, 1): date(2026, 12, 2),
        (FINAL, 1): date(2026, 11, 16),
    }


def test_investigating_complaints_have_no_final_response_milestone(seeded):
    expected = {
        "CMP-2026-0005": (date(2026, 9, 23), date(2026, 10, 14), date(2026, 11, 12)),
        "CMP-2026-0006": (date(2026, 5, 19), date(2026, 6, 10), date(2026, 7, 8)),
        "CMP-2026-0007": (date(2026, 11, 3), date(2026, 11, 24), date(2026, 12, 22)),
    }
    for reference, (ack, progress, notice) in expected.items():
        complaint, found = milestones_of(seeded, reference)
        assert set(found) == {(ACK, 1), (PROGRESS, 1), (NOTICE, 1)}, reference
        assert (
            found[(ACK, 1)].due_date,
            found[(PROGRESS, 1)].due_date,
            found[(NOTICE, 1)].due_date,
        ) == (ack, progress, notice), reference
        assert found[(ACK, 1)].completed_at == complaint.created_at


def test_logged_complaint_has_an_open_acknowledgement(seeded):
    _, found = milestones_of(seeded, "CMP-2026-0008")
    assert {k: found[k].due_date for k in found} == {
        (ACK, 1): date(2026, 11, 16),
        (PROGRESS, 1): date(2026, 12, 7),
        (NOTICE, 1): date(2027, 1, 6),
    }
    assert all(m.completed_at is None and m.waived_at is None for m in found.values())
