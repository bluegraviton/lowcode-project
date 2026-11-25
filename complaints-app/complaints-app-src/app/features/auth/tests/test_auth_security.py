"""Session, CSRF, redirect and cookie tests (R-SEC-01)."""

import time

import itsdangerous.timed
import pytest

from app import create_app
from app.config import ENV_COOKIE_SECURE, IDLE_TIMEOUT_MINUTES, TestConfig
from conftest import csrf_token, log_in


def test_csrf_is_enabled_in_tests(app):
    assert app.config.get("WTF_CSRF_ENABLED", True) is True


def test_login_post_without_token_is_rejected(app, make_user, client):
    user = make_user()  # R-SEC-01
    response = client.post("/login", data={"email": user.email, "password": user.password})
    assert response.status_code == 400
    assert client.get("/").status_code == 302


def test_logout_post_without_token_is_rejected(handler_client):
    assert handler_client.post("/logout").status_code == 400
    assert handler_client.get("/").status_code == 200  # still signed in


def test_logout_works_as_post_with_a_valid_token(handler_client):
    token = csrf_token(handler_client, "/")
    response = handler_client.post("/logout", data={"csrf_token": token})
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
    assert handler_client.get("/").status_code == 302


def test_logout_is_not_available_as_get(handler_client):
    assert handler_client.get("/logout").status_code == 405


def test_anonymous_home_page_redirects_to_login_with_next(client):
    response = client.get("/")
    assert response.status_code == 302
    assert response.headers["Location"] == "/login?next=/"


def test_login_and_health_are_public(client):
    assert client.get("/login").status_code == 200
    assert client.get("/health").status_code == 200


@pytest.mark.parametrize(
    "target",
    [
        "https://evil.example/",
        "//evil.example/",
        "/\\evil.example/",
        "/\t/evil.example/",
        "javascript:alert(1)",
        "evil.example",
    ],
)
def test_open_redirect_is_refused(app, make_user, client, target):
    user = make_user()
    response = client.post(
        "/login",
        query_string={"next": target},
        data={"email": user.email, "password": user.password, "csrf_token": csrf_token(client)},
    )
    assert response.status_code == 302
    assert response.headers["Location"] == "/"


def test_same_site_next_path_is_followed(app, make_user, client):
    user = make_user()
    response = client.post(
        "/login",
        query_string={"next": "/health"},
        data={"email": user.email, "password": user.password, "csrf_token": csrf_token(client)},
    )
    assert response.headers["Location"] == "/health"


def test_session_cookie_is_httponly_and_samesite_lax(app, make_user, client):
    user = make_user()
    response = log_in(client, user.email, user.password)
    cookie = next(c for c in response.headers.getlist("Set-Cookie") if c.startswith("session="))
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie
    assert "Secure" not in cookie  # off by default for local http
    assert "Expires=" in cookie  # permanent session, refreshed on each request


def test_secure_flag_follows_the_environment(monkeypatch):
    assert create_app(TestConfig).config["SESSION_COOKIE_SECURE"] is False
    monkeypatch.setenv(ENV_COOKIE_SECURE, "1")
    assert create_app(TestConfig).config["SESSION_COOKIE_SECURE"] is True


def test_session_cookie_is_refreshed_on_each_request(handler_client):
    response = handler_client.get("/")
    assert any(c.startswith("session=") for c in response.headers.getlist("Set-Cookie"))


def test_idle_session_expires_after_the_timeout(handler_client, monkeypatch):
    assert handler_client.get("/").status_code == 200
    later = time.time() + (IDLE_TIMEOUT_MINUTES + 1) * 60
    # Move only the server's signing clock, so the signature is judged too old.
    monkeypatch.setattr(itsdangerous.timed.TimestampSigner, "get_timestamp", lambda self: int(later))
    response = handler_client.get("/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_session_within_the_timeout_stays_valid(handler_client, monkeypatch):
    later = time.time() + (IDLE_TIMEOUT_MINUTES - 1) * 60
    monkeypatch.setattr(itsdangerous.timed.TimestampSigner, "get_timestamp", lambda self: int(later))
    assert handler_client.get("/").status_code == 200


def test_deactivated_user_loses_access_on_the_next_request(app, handler_client):
    from app.core.db import db
    from app.features.auth.models import User

    with app.app_context():
        db.session.get(User, handler_client.test_user.id).active = False
        db.session.commit()
    assert handler_client.get("/").status_code == 302


def test_signed_in_user_is_shown_with_role_and_logout(handler_client):
    html = handler_client.get("/").get_data(as_text=True)
    assert "Test handler (Handler)" in html
    assert "Log out" in html
