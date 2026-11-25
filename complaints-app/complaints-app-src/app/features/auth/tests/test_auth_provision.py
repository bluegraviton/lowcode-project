"""provision-user command tests (F-7, R-SEC-01)."""

import pytest
from sqlalchemy import select
from werkzeug.security import check_password_hash

from app.config import ACTION_USER_PROVISIONED, PASSWORD_MIN_LENGTH, ROLE_HANDLER
from app.core.audit.models import AuditEvent
from app.core.db import db
from app.features.auth.models import User

PASSWORD = "provisioned-password-1"


def run(app, *args, password=PASSWORD, confirm=None):
    runner = app.test_cli_runner()
    typed = f"{password}\n{confirm if confirm is not None else password}\n"
    return runner.invoke(args=["provision-user", *args], input=typed)


def base_args(email="new.user@example.com", role=ROLE_HANDLER):
    return ["--name", "New User", "--email", email, "--role", role]


def users_and_events(app):
    with app.app_context():
        users = db.session.execute(select(User)).scalars().all()
        events = db.session.execute(select(AuditEvent)).scalars().all()
        return [(u.email, u.role, u.password_hash, u.active) for u in users], [
            (e.action, e.actor_id, e.change_details) for e in events
        ]


def test_creates_a_user_with_a_hashed_password(app):
    result = run(app, *base_args())
    assert result.exit_code == 0
    users, _ = users_and_events(app)
    assert len(users) == 1
    email, role, password_hash, active = users[0]
    assert (email, role, active) == ("new.user@example.com", ROLE_HANDLER, True)
    assert password_hash != PASSWORD
    assert check_password_hash(password_hash, PASSWORD)


def test_never_prints_the_password_or_hash(app):
    result = run(app, *base_args())
    users, _ = users_and_events(app)
    assert PASSWORD not in result.output
    assert users[0][2] not in result.output


def test_password_cannot_be_given_as_an_argument(app):
    result = run(app, *base_args(), "--password", PASSWORD)
    assert result.exit_code != 0
    assert users_and_events(app) == ([], [])


def test_writes_a_user_provisioned_audit_event_without_actor(app):
    run(app, *base_args())
    _, events = users_and_events(app)
    assert events == [
        (ACTION_USER_PROVISIONED, None, {"user_id": 1, "role": ROLE_HANDLER})
    ]
    assert PASSWORD not in str(events)


def test_rejects_a_duplicate_email_case_insensitively(app):
    run(app, *base_args())
    result = run(app, *base_args(email="NEW.USER@example.com"))
    assert result.exit_code != 0
    assert "already exists" in result.output
    users, events = users_and_events(app)
    assert len(users) == 1 and len(events) == 1


def test_rejects_a_bad_role(app):
    result = run(app, *base_args(role="administrator"))
    assert result.exit_code != 0
    assert users_and_events(app) == ([], [])


def test_rejects_a_short_password(app):
    result = run(app, *base_args(), password="short")
    assert result.exit_code != 0
    assert str(PASSWORD_MIN_LENGTH) in result.output
    assert users_and_events(app) == ([], [])


def test_mismatched_confirmation_is_asked_again_and_only_a_confirmed_password_is_kept(
    app,
):
    # Click re-asks after a mismatch. The input holds a complete second attempt,
    # so the command never waits for more typing.
    typed = (
        "first-attempt-password\nsomething-else-entirely\n" f"{PASSWORD}\n{PASSWORD}\n"
    )
    result = app.test_cli_runner().invoke(
        args=["provision-user", *base_args()], input=typed
    )
    assert result.exit_code == 0
    assert "do not match" in result.output
    users, _ = users_and_events(app)
    assert len(users) == 1
    assert check_password_hash(users[0][2], PASSWORD)
    assert not check_password_hash(users[0][2], "first-attempt-password")


@pytest.mark.parametrize(
    "name,email", [("   ", "a@example.com"), ("A B", "not-an-email")]
)
def test_rejects_a_blank_name_or_bad_email(app, name, email):
    result = run(app, "--name", name, "--email", email, "--role", ROLE_HANDLER)
    assert result.exit_code != 0
    assert users_and_events(app) == ([], [])


def test_provisioned_user_can_log_in(app):
    from conftest import log_in

    run(app, *base_args())
    client = app.test_client()
    assert log_in(client, "new.user@example.com", PASSWORD).status_code == 302
