"""Cross-cutting rule: GET requests do not change the data (Build Plan 8.3.5)."""

import copy

from sqlalchemy import select

from app import sample_data
from app.core.audit.models import AuditEvent
from app.core.db import db
from app.features.auth.models import User
from app.features.complaints import repository


def get_routes_without_arguments(app) -> list[str]:
    return sorted(
        rule.rule
        for rule in app.url_map.iter_rules()
        if "GET" in rule.methods and not rule.arguments
    )


def table_snapshot(app):
    """Every row of the users and audit tables, as plain tuples."""
    with app.app_context():
        users = db.session.execute(select(User).order_by(User.id)).scalars().all()
        events = db.session.execute(select(AuditEvent).order_by(AuditEvent.id)).scalars().all()
        return (
            [(u.id, u.email, u.password_hash, u.role, u.active, u.created_at) for u in users],
            [(e.id, e.action, e.actor_id, e.change_details, e.created_at) for e in events],
        )


def test_get_requests_do_not_change_the_data(app, handler_client):
    paths = get_routes_without_arguments(app)
    assert "/" in paths and "/health" in paths and "/login" in paths

    raw_before = copy.deepcopy((sample_data.USERS, sample_data.COMPLAINTS))
    records_before = repository.list_complaints()
    tables_before = table_snapshot(app)
    assert tables_before[0]  # the logged-in user exists, so the check is not vacuous

    for path in paths:
        assert handler_client.get(path).status_code == 200

    assert (sample_data.USERS, sample_data.COMPLAINTS) == raw_before
    assert repository.list_complaints() == records_before
    assert table_snapshot(app) == tables_before


def test_every_get_route_is_covered(app):
    # Flask's built-in static route takes a path argument; it serves files only.
    uncovered = sorted(
        rule.rule
        for rule in app.url_map.iter_rules()
        if "GET" in rule.methods and rule.arguments and rule.endpoint != "static"
    )
    assert uncovered == [], (
        "GET routes with path parameters are not exercised by the no-write "
        f"test; extend it before adding them: {uncovered}"
    )
