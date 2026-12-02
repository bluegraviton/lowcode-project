"""Hardening tests: strong session protection, Secure flag, provisioning limits (R-SEC-01)."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app import create_app
from app.config import (
    EMAIL_MAX_LENGTH,
    ENV_COOKIE_SECURE,
    IDLE_TIMEOUT_MINUTES,
    PASSWORD_MIN_LENGTH,
    ROLE_HANDLER,
    TestConfig,
)
from app.core import clock
from app.core.audit.models import AuditEvent
from app.core.db import db
from app.core.errors import ValidationFailed
from app.features.auth import services
from app.features.auth.models import User
from app.features.auth.session import LAST_SEEN_KEY
from conftest import TEST_PASSWORD, log_in

OTHER_BROWSER = {"User-Agent": "another-browser/1.0"}


def set_clock(monkeypatch, start, minutes: float) -> None:
    """Make the app's clock read `minutes` after `start` (a fixed starting time)."""
    later = start + timedelta(minutes=minutes)
    monkeypatch.setattr(clock, "now", lambda: later)


# --- Finding 3: sessions are never permanent, so "strong" protection works ----


def test_logged_in_session_is_not_permanent(handler_client):
    with handler_client.session_transaction() as session:
        assert not session.permanent
        assert LAST_SEEN_KEY in session


def test_session_cookie_from_another_browser_is_refused(handler_client):
    assert handler_client.get("/").status_code == 200
    response = handler_client.get("/", headers=OTHER_BROWSER)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_session_cookie_from_another_address_is_refused(handler_client):
    response = handler_client.get("/", environ_overrides={"REMOTE_ADDR": "203.0.113.9"})
    assert response.status_code == 302


def test_session_without_a_last_seen_time_is_treated_as_expired(handler_client):
    with handler_client.session_transaction() as session:
        del session[LAST_SEEN_KEY]
    assert handler_client.get("/").status_code == 302


def test_idle_timer_restarts_on_each_request(handler_client, monkeypatch):
    start = clock.now()
    gap = IDLE_TIMEOUT_MINUTES - 10  # each gap is shorter than the timeout
    set_clock(monkeypatch, start, gap)
    assert handler_client.get("/").status_code == 200
    set_clock(monkeypatch, start, 2 * gap)  # longer than the timeout since login
    assert handler_client.get("/").status_code == 200
    set_clock(monkeypatch, start, 2 * gap + IDLE_TIMEOUT_MINUTES + 1)
    assert handler_client.get("/").status_code == 302


def test_expired_session_does_not_show_the_user_on_the_login_page(handler_client, monkeypatch):
    set_clock(monkeypatch, clock.now(), IDLE_TIMEOUT_MINUTES + 1)
    html = handler_client.get("/login").get_data(as_text=True)
    assert "Log out" not in html


# --- Finding 4: the Secure flag cannot be switched off by the factory ---------


def test_secure_flag_is_off_by_default(monkeypatch):
    monkeypatch.delenv(ENV_COOKIE_SECURE, raising=False)
    assert create_app(TestConfig).config["SESSION_COOKIE_SECURE"] is False


def test_secure_flag_set_in_the_config_class_is_kept(monkeypatch):
    class HttpsConfig(TestConfig):
        SESSION_COOKIE_SECURE = True

    monkeypatch.delenv(ENV_COOKIE_SECURE, raising=False)
    assert create_app(HttpsConfig).config["SESSION_COOKIE_SECURE"] is True


def test_secure_flag_can_be_switched_on_by_the_environment(monkeypatch):
    monkeypatch.setenv(ENV_COOKIE_SECURE, "true")
    assert create_app(TestConfig).config["SESSION_COOKIE_SECURE"] is True


def test_secure_cookie_header_is_sent_when_the_flag_is_on(monkeypatch):
    monkeypatch.setenv(ENV_COOKIE_SECURE, "1")
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
    user = services_provision(app)
    client = app.test_client()
    client.environ_base["wsgi.url_scheme"] = "https"
    response = log_in(client, user.email, TEST_PASSWORD)
    cookie = next(c for c in response.headers.getlist("Set-Cookie") if c.startswith("session="))
    assert "Secure" in cookie


def services_provision(app):
    with app.app_context():
        return services.provision_user(
            "Secure User", "secure@example.com", ROLE_HANDLER, TEST_PASSWORD
        )


# --- Finding 5: provisioning only creates accounts the login form accepts -----


def stored_counts(app):
    with app.app_context():
        users = db.session.execute(select(User)).scalars().all()
        events = db.session.execute(select(AuditEvent)).scalars().all()
        return len(users), len(events)


def test_email_longer_than_the_limit_is_refused(app):
    too_long = "a" * (EMAIL_MAX_LENGTH - len("@example.com") + 1) + "@example.com"
    assert len(too_long) == EMAIL_MAX_LENGTH + 1
    with app.app_context(), pytest.raises(ValidationFailed):
        services.provision_user("Long Email", too_long, ROLE_HANDLER, TEST_PASSWORD)
    assert stored_counts(app) == (0, 0)


def test_email_at_the_limit_is_accepted_and_can_log_in(app, client):
    at_limit = "a" * (EMAIL_MAX_LENGTH - len("@example.com")) + "@example.com"
    assert len(at_limit) == EMAIL_MAX_LENGTH
    with app.app_context():
        services.provision_user("Long Email", at_limit, ROLE_HANDLER, TEST_PASSWORD)
    assert log_in(client, at_limit, TEST_PASSWORD).status_code == 302


def test_password_of_only_spaces_is_refused(app):
    with app.app_context(), pytest.raises(ValidationFailed):
        services.provision_user(
            "Space Pass", "spaces@example.com", ROLE_HANDLER, " " * PASSWORD_MIN_LENGTH
        )
    assert stored_counts(app) == (0, 0)


def test_password_with_spaces_inside_is_still_allowed(app, client):
    password = "a passphrase with spaces"
    with app.app_context():
        services.provision_user("Phrase User", "phrase@example.com", ROLE_HANDLER, password)
    assert log_in(client, "phrase@example.com", password).status_code == 302
