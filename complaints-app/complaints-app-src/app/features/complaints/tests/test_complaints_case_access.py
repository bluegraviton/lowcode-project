"""Case access (SC-07, R-SEC-02, D-2): direct-request tests."""

import pytest
from sqlalchemy import select

from app.config import ACTION_PERMISSION_DENIED, DENIAL_NOT_ASSIGNED
from app.core.audit.models import AuditEvent
from app.core.db import db
from app.core.errors import CaseNotFound, PermissionDenied
from app.features.complaints import repository, services

H1, H2, REVIEWER = (
    "aoife.marlowe@example.com",
    "cathal.reddin@example.com",
    "niamh.kilbride@example.com",
)


def case_ids(app):
    with app.app_context():
        return {c.reference: c.id for c in repository.list_complaints()}


def denials(app):
    with app.app_context():
        return [
            (e.actor_id, e.complaint_id, e.change_details)
            for e in db.session.execute(
                select(AuditEvent).where(AuditEvent.action == ACTION_PERMISSION_DENIED)
            ).scalars()
        ]


def test_a_handler_opens_their_own_case(seeded, login_as):
    ids = case_ids(seeded)
    assert login_as(H1).get(f"/complaints/{ids['CMP-2026-0001']}").status_code == 200


def test_a_handler_opening_another_handlers_case_gets_403_and_an_audit_event(
    seeded, login_as
):  # SC-07
    ids = case_ids(seeded)
    other = login_as(H2)
    response = other.get(f"/complaints/{ids['CMP-2026-0001']}")  # direct request
    assert response.status_code == 403
    html = response.get_data(as_text=True)
    assert "Declan Furlong" not in html and "CMP-2026-0001" not in html
    assert denials(seeded) == [
        (
            other.test_user.id,
            ids["CMP-2026-0001"],
            {"actor_role": "handler", "reason": DENIAL_NOT_ASSIGNED},
        ),
    ]


def test_a_reviewer_opens_any_case(seeded, login_as):
    reviewer = login_as(REVIEWER)
    for case_id in case_ids(seeded).values():
        assert reviewer.get(f"/complaints/{case_id}").status_code == 200
    assert denials(seeded) == []


def test_a_missing_case_is_404_for_everyone(seeded, login_as):
    for email in (H1, REVIEWER):
        assert login_as(email).get("/complaints/9999").status_code == 404
    assert denials(seeded) == []


def test_an_anonymous_request_goes_to_login(seeded, client):
    response = client.get(f"/complaints/{next(iter(case_ids(seeded).values()))}")
    assert response.status_code == 302 and "/login" in response.headers["Location"]


def test_get_case_service_raises_typed_errors(seeded, actor_for):
    ids = case_ids(seeded)
    with seeded.app_context():
        with pytest.raises(PermissionDenied):
            services.get_case(actor_for(H2), ids["CMP-2026-0001"])
        with pytest.raises(CaseNotFound):
            services.get_case(actor_for(H1), 9999)
        assert (
            services.get_case(actor_for(REVIEWER), ids["CMP-2026-0001"]).reference
            == "CMP-2026-0001"
        )


def test_get_case_does_not_write_on_success(seeded, actor_for):
    ids = case_ids(seeded)
    with seeded.app_context():
        before = db.session.query(AuditEvent).count()
        services.get_case(actor_for(H1), ids["CMP-2026-0001"])
        assert db.session.query(AuditEvent).count() == before


def test_the_nav_flag_is_true_only_for_handlers(seeded, actor_for):
    with seeded.app_context():
        assert services.can_create_complaints(actor_for(H1)) is True
        assert services.can_create_complaints(actor_for(REVIEWER)) is False


def test_the_nav_flag_is_false_for_an_anonymous_user():
    class Anonymous:
        is_authenticated = False

    assert services.can_create_complaints(Anonymous()) is False
