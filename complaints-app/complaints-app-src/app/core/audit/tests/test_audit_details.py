"""The audit service only accepts the detail keys allowed for each action (SC-06)."""

import pytest
from sqlalchemy import select

from app.config import (
    ACTION_LOGIN_FAILED,
    ACTION_USER_PROVISIONED,
    AUDIT_ACTIONS,
    AUDIT_DETAIL_KEYS,
)
from app.core.audit import services
from app.core.audit.models import AuditEvent
from app.core.db import db, transaction


def test_every_action_has_an_allowed_key_list():
    assert set(AUDIT_ACTIONS) == set(AUDIT_DETAIL_KEYS)


@pytest.mark.parametrize("action", AUDIT_ACTIONS)
def test_allowed_keys_are_accepted(app, action):
    details = dict.fromkeys(AUDIT_DETAIL_KEYS[action], 1)
    with app.app_context():
        with transaction():
            services.record_event(action, None, None, details)
        assert db.session.execute(select(AuditEvent)).scalar_one().change_details == details


@pytest.mark.parametrize("key", ["password", "password_hash", "narrative", "email", "findings"])
def test_other_keys_are_refused_and_nothing_is_stored(app, key):
    secret_value = "value-that-must-never-be-logged"
    with app.app_context():
        with pytest.raises(ValueError) as error:
            with transaction():
                services.record_event(
                    ACTION_LOGIN_FAILED, None, None, {"reason": "x", key: secret_value}
                )
        assert key in str(error.value)
        assert secret_value not in str(error.value)
        assert db.session.execute(select(AuditEvent)).first() is None


def test_a_key_allowed_for_one_action_is_refused_for_another(app):
    with app.app_context():
        with pytest.raises(ValueError):
            services.record_event(ACTION_USER_PROVISIONED, None, None, {"reason": "x"})
