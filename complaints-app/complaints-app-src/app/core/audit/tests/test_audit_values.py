"""The audit service checks detail values by type and length (SC-06, D-7).

Only types and lengths are checked. A short string under an allowed key is
still accepted, which is recorded as limitation L-25.
"""

import pytest
from sqlalchemy import select

from app.config import (
    ACTION_PERMISSION_DENIED,
    AUDIT_LIST_MAX_ITEMS,
    AUDIT_VALUE_MAX_LENGTH,
)
from app.core.audit import services
from app.core.audit.models import AuditEvent
from app.core.db import db, transaction

SECRET = "value-that-must-never-be-logged"


def record(details):
    with transaction():
        services.record_event(ACTION_PERMISSION_DENIED, None, None, details)


@pytest.mark.parametrize(
    "value",
    [
        True,
        7,
        "x",
        "y" * AUDIT_VALUE_MAX_LENGTH,
        [],
        ["handler", "compliance"],
        [1, True, "z"],
        ["a"] * AUDIT_LIST_MAX_ITEMS,
    ],
)
def test_bool_int_short_str_and_short_lists_are_accepted(app, value):
    with app.app_context():
        record({"reason": value})
        assert db.session.execute(select(AuditEvent)).scalar_one().change_details == {
            "reason": value
        }


@pytest.mark.parametrize(
    "value",
    [
        {"nested": SECRET},
        {},
        1.5,
        None,
        b"bytes",
        SECRET * 10,  # longer than AUDIT_VALUE_MAX_LENGTH
        "y" * (AUDIT_VALUE_MAX_LENGTH + 1),
        ["a"] * (AUDIT_LIST_MAX_ITEMS + 1),
        [[SECRET]],
        [{"k": SECRET}],
        ["y" * (AUDIT_VALUE_MAX_LENGTH + 1)],
        [1.5],
        (SECRET,),
        {SECRET},
    ],
)
def test_other_values_are_refused_and_nothing_is_stored(app, value):
    with app.app_context():
        with pytest.raises(ValueError) as error:
            record({"reason": value})
        assert "reason" in str(error.value)
        assert SECRET not in str(error.value)
        assert db.session.execute(select(AuditEvent)).first() is None


def test_the_error_names_the_key_of_a_bad_list_item_but_not_the_value(app):
    with app.app_context():
        with pytest.raises(ValueError) as error:
            record({"required_roles": [SECRET * 10]})
        assert "required_roles" in str(error.value)
        assert SECRET not in str(error.value)


def test_limits_come_from_config():
    assert AUDIT_VALUE_MAX_LENGTH == 100
    assert AUDIT_LIST_MAX_ITEMS == 10
