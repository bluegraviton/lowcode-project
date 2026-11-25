"""Login tests (R-SEC-01, F-1)."""

import json

from sqlalchemy import select

from app.config import (
    ACTION_LOGIN_FAILED,
    LOGIN_FAIL_BAD_PASSWORD,
    LOGIN_FAIL_INACTIVE,
    LOGIN_FAIL_UNKNOWN_EMAIL,
    LOGIN_FAILED_MESSAGE,
)
from app.core.audit.models import AuditEvent
from app.core.db import db
from conftest import TEST_PASSWORD, log_in



def failed_events(app):
    with app.app_context():
        rows = db.session.execute(select(AuditEvent)).scalars().all()
        return [(r.action, r.actor_id, r.change_details) for r in rows]


def test_login_success_redirects_and_opens_the_home_page(app, make_user, client):
    user = make_user()  # R-SEC-01
    response = log_in(client, user.email, user.password)
    assert response.status_code == 302
    assert response.headers["Location"] == "/"
    assert client.get("/").status_code == 200


def test_login_ignores_email_case_and_spaces(app, make_user, client):
    user = make_user()
    response = log_in(client, "  USER@Example.COM ", user.password)
    assert response.status_code == 302


def test_wrong_password_is_refused_with_the_generic_message(app, make_user, client):
    user = make_user()
    response = log_in(client, user.email, "not-the-password")
    assert response.status_code == 401
    assert LOGIN_FAILED_MESSAGE in response.get_data(as_text=True)
    assert client.get("/").status_code == 302


def test_unknown_email_gets_the_same_response_as_wrong_password(app, make_user, client):
    user = make_user()
    wrong = log_in(client, user.email, "not-the-password")
    unknown = log_in(client, "nobody@example.com", "not-the-password")
    assert unknown.status_code == wrong.status_code
    assert LOGIN_FAILED_MESSAGE in unknown.get_data(as_text=True)
    # Nothing in the page says whether the email exists.
    assert "exist" not in unknown.get_data(as_text=True).lower()


def test_inactive_user_cannot_log_in(app, make_user, client):
    user = make_user(active=False)
    response = log_in(client, user.email, user.password)
    assert response.status_code == 401
    assert LOGIN_FAILED_MESSAGE in response.get_data(as_text=True)
    assert client.get("/").status_code == 302


def test_failed_logins_are_audited_without_password_data(app, make_user, client):
    user = make_user()  # R-SEC-01, SC-06
    log_in(client, user.email, "wrong-password-one")
    log_in(client, "nobody@example.com", "wrong-password-two")
    events = failed_events(app)
    login_failed = [e for e in events if e[0] == ACTION_LOGIN_FAILED]
    assert (ACTION_LOGIN_FAILED, user.id, {"reason": LOGIN_FAIL_BAD_PASSWORD}) in login_failed
    assert (ACTION_LOGIN_FAILED, None, {"reason": LOGIN_FAIL_UNKNOWN_EMAIL}) in login_failed
    dump = json.dumps(events)
    for secret in ("wrong-password-one", "wrong-password-two", TEST_PASSWORD, "nobody@"):
        assert secret not in dump


def test_inactive_login_is_audited_with_the_user_as_actor(app, make_user, client):
    user = make_user(active=False)
    log_in(client, user.email, user.password)
    assert (ACTION_LOGIN_FAILED, user.id, {"reason": LOGIN_FAIL_INACTIVE}) in failed_events(app)


def test_blank_fields_are_rejected_by_the_form(client):
    response = log_in(client, "", "")
    assert response.status_code == 200
    assert "This field is required" in response.get_data(as_text=True)


def test_login_page_has_labelled_inputs_and_viewport(client):
    html = client.get("/login").get_data(as_text=True)
    assert 'for="email"' in html and 'for="password"' in html
    assert 'name="viewport"' in html
