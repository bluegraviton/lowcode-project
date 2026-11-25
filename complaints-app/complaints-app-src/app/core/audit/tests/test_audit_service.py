"""Audit service tests (SC-06)."""

import pytest
from sqlalchemy import select

from app.config import ACTION_LOGIN_FAILED, AUDIT_ACTIONS
from app.core import clock
from app.core.audit import services
from app.core.audit.models import AuditEvent
from app.core.db import db, transaction


def test_records_an_event_in_the_callers_transaction(app):
    with app.app_context():
        with transaction():
            services.record_event(ACTION_LOGIN_FAILED, None, None, {"reason": "x"})
        row = db.session.execute(select(AuditEvent)).scalar_one()
        assert (row.action, row.actor_id, row.complaint_id) == (ACTION_LOGIN_FAILED, None, None)
        assert row.change_details == {"reason": "x"}


def test_does_not_commit_by_itself(app):
    with app.app_context():
        services.record_event(ACTION_LOGIN_FAILED, None, None, {"reason": "x"})
        db.session.rollback()
        assert db.session.execute(select(AuditEvent)).first() is None


def test_rolls_back_with_the_callers_transaction(app):
    with app.app_context():
        with pytest.raises(RuntimeError):
            with transaction():
                services.record_event(ACTION_LOGIN_FAILED, None, None, {"reason": "x"})
                raise RuntimeError("fail after auditing")
        assert db.session.execute(select(AuditEvent)).first() is None


def test_rejects_an_unknown_action(app):
    with app.app_context():
        with pytest.raises(ValueError):
            services.record_event("made_up_action", None, None, {})


def test_timestamp_comes_from_the_clock(app, monkeypatch):
    from datetime import datetime, timezone

    fixed = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(clock, "now", lambda: fixed)
    with app.app_context():
        with transaction():
            services.record_event(AUDIT_ACTIONS[0], None, None, {})
        assert db.session.execute(select(AuditEvent)).scalar_one().created_at == fixed
