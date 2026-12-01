"""Cross-cutting rule: GET requests do not change the data (Build Plan 8.3.5).

S2b: snapshots cover every table, and routes with path parameters are
exercised with real ids. A parameter name that is not mapped fails loudly.
"""

import copy

from sqlalchemy import select

from app import sample_data
from app.core.audit.models import AuditEvent
from app.core.db import db
from app.core.holidays.models import PublicHoliday
from app.features.auth.models import User
from app.features.complaints.models import Complaint
from app.features.correspondence.models import Correspondence
from app.features.milestones.models import Milestone

TABLE_MODELS = (User, AuditEvent, Complaint, Milestone, Correspondence, PublicHoliday)


def get_rules(app):
    """Every GET rule except Flask's built-in static route (it serves files only)."""
    return [
        rule
        for rule in app.url_map.iter_rules()
        if "GET" in rule.methods and rule.endpoint != "static"
    ]


def concrete_path(rule, path_values: dict) -> str:
    """Build a real path for a rule, failing loudly for an unmapped parameter."""
    unknown = sorted(set(rule.arguments) - set(path_values))
    assert not unknown, (
        f"{rule.rule} has path parameters {unknown} with no sample value: "
        "add them to the mapping in this test"
    )
    _, path = rule.build({name: path_values[name] for name in rule.arguments}, append_unknown=False)
    return path


def table_snapshot(app):
    """Every row of every table, as plain tuples."""
    with app.app_context():
        snapshot = {}
        for model in TABLE_MODELS:
            columns = [c.key for c in model.__table__.columns]
            rows = db.session.execute(select(model).order_by(model.id)).scalars().all()
            snapshot[model.__tablename__] = [tuple(getattr(r, c) for c in columns) for r in rows]
        return snapshot


def test_get_requests_do_not_change_the_data(app, handler_client, make_complaint):
    complaint = make_complaint(handler_client.test_user.id)  # assigned to the logged-in handler
    path_values = {"complaint_id": complaint.id}
    paths = [concrete_path(rule, path_values) for rule in get_rules(app)]
    assert "/" in paths and "/health" in paths and "/login" in paths

    raw_before = copy.deepcopy((sample_data.USERS, sample_data.COMPLAINTS))
    tables_before = table_snapshot(app)
    assert tables_before["users"] and tables_before["complaints"]  # not vacuous
    assert tables_before["milestones"] and tables_before["public_holidays"]

    for path in paths:
        assert handler_client.get(path).status_code == 200, path

    assert (sample_data.USERS, sample_data.COMPLAINTS) == raw_before
    assert table_snapshot(app) == tables_before


def test_the_case_routes_are_among_those_checked(app):
    rules = {rule.rule for rule in get_rules(app)}
    assert {"/complaints/new", "/complaints/<int:complaint_id>"} <= rules


def test_every_path_parameter_has_a_sample_value(app):
    names = {name for rule in get_rules(app) for name in rule.arguments}
    assert names <= {"complaint_id"}, f"map these parameters in the tests: {names}"
