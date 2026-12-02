"""Role-check tests (R-SEC-02, SC-07 partly). Proved with a test-only route."""

import pytest
from flask_login import current_user
from sqlalchemy import select

from app.config import ACTION_PERMISSION_DENIED, ROLE_COMPLIANCE, ROLE_HANDLER
from app.core.audit.models import AuditEvent
from app.core.db import db
from app.features.auth import services


@pytest.fixture
def role_app(app):
    """The app plus a route only handlers may use. Not part of the product."""

    @app.get("/_test/handler-only")
    def handler_only():
        services.require_role(current_user, ROLE_HANDLER)
        return "handler area"

    return app


def denied_events(app):
    with app.app_context():
        rows = (
            db.session.execute(
                select(AuditEvent).where(AuditEvent.action == ACTION_PERMISSION_DENIED)
            )
            .scalars()
            .all()
        )
        return [(r.actor_id, r.change_details) for r in rows]


def test_allowed_role_passes(role_app, make_user):
    from conftest import log_in

    user = make_user(role=ROLE_HANDLER)
    client = role_app.test_client()
    log_in(client, user.email, user.password)
    response = client.get("/_test/handler-only")
    assert response.status_code == 200
    assert denied_events(role_app) == []


def test_wrong_role_gets_403_and_an_audit_event(role_app, make_user):
    from conftest import log_in

    user = make_user(role=ROLE_COMPLIANCE, email="reviewer@example.com")
    client = role_app.test_client()
    log_in(client, user.email, user.password)
    response = client.get("/_test/handler-only")  # direct request, R-SEC-02
    assert response.status_code == 403
    assert "handler area" not in response.get_data(as_text=True)
    assert denied_events(role_app) == [
        (user.id, {"required_roles": [ROLE_HANDLER], "actor_role": ROLE_COMPLIANCE})
    ]


def test_anonymous_request_to_a_role_route_goes_to_login(role_app):
    response = role_app.test_client().get("/_test/handler-only")
    assert response.status_code == 302
    assert denied_events(role_app) == []
