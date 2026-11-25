"""Timestamps read back from the database are UTC-aware (Core Spec 9.1 rule 3)."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.config import ACTION_LOGIN_FAILED
from app.core import clock
from app.core.audit import services as audit
from app.core.audit.models import AuditEvent
from app.core.db import UTCDateTime, db, transaction
from app.features.auth import repository


def test_clock_returns_utc_aware_time():
    assert clock.now().utcoffset() == timedelta(0)


def test_user_created_at_is_utc_aware_when_read_back(app, make_user):
    user = make_user()
    with app.app_context():
        record = repository.get_user(user.id)
    assert record.created_at.tzinfo is not None
    assert record.created_at.utcoffset() == timedelta(0)


def test_audit_created_at_is_utc_aware_when_read_back(app):
    with app.app_context():
        with transaction():
            audit.record_event(ACTION_LOGIN_FAILED, None, None, {})
        stored = db.session.execute(select(AuditEvent)).scalar_one().created_at
    assert stored.utcoffset() == timedelta(0)


def test_non_utc_input_is_converted_to_utc():
    plus_two = timezone(timedelta(hours=2))
    value = datetime(2026, 11, 20, 14, 0, tzinfo=plus_two)
    bound = UTCDateTime().process_bind_param(value, None)
    assert bound == datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)


def test_naive_datetime_is_refused():
    with pytest.raises(ValueError):
        UTCDateTime().process_bind_param(datetime(2026, 11, 20, 12, 0), None)
