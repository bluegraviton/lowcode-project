"""Shared pytest fixtures, available to cross-cutting and feature tests.

Every test gets its own SQLite database. CSRF stays enabled: tests read the
token from the rendered form, as a browser would.
"""

import re
from dataclasses import dataclass

import pytest

from app import create_app
from app.config import ENV_DATABASE_URL, ROLE_COMPLIANCE, ROLE_HANDLER, TestConfig
from app.core.db import db
from app.features.auth import services as auth_services
from app.features.auth.models import User

TEST_PASSWORD = "a-long-test-password"
_TOKEN_PATTERN = re.compile(r'name="csrf_token"[^>]*value="([^"]+)"')


@dataclass(frozen=True)
class TestUser:
    """A user created for a test. Synthetic data only."""

    __test__ = False  # not a pytest test class
    id: int
    email: str
    password: str
    role: str


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    """Point every test at its own SQLite file, never the real instance database."""
    monkeypatch.setenv(ENV_DATABASE_URL, f"sqlite:///{(tmp_path / 'test.db').as_posix()}")


@pytest.fixture
def app(isolated_database):
    """A fresh application with an empty schema, using TestConfig."""
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
    return app


@pytest.fixture
def client(app):
    """An anonymous test client."""
    return app.test_client()


def csrf_token(client, path: str = "/login") -> str:
    """Fetch a page and return the CSRF token from its form."""
    html = client.get(path).get_data(as_text=True)
    match = _TOKEN_PATTERN.search(html)
    assert match, f"no CSRF token found on {path}"
    return match.group(1)


def log_in(client, email: str, password: str):
    """Submit the login form with a valid CSRF token and return the response."""
    return client.post(
        "/login",
        data={"email": email, "password": password, "csrf_token": csrf_token(client)},
    )


@pytest.fixture
def make_user(app):
    """Return a function that creates a user through the auth service."""

    def _make(role=ROLE_HANDLER, email="user@example.com", name="Test User", active=True):
        with app.app_context():
            record = auth_services.provision_user(name, email, role, TEST_PASSWORD)
            if not active:
                db.session.get(User, record.id).active = False
                db.session.commit()
        return TestUser(record.id, record.email, TEST_PASSWORD, role)

    return _make


def _logged_in_client(app, make_user, role, email):
    user = make_user(role=role, email=email, name=f"Test {role}")
    client = app.test_client()
    response = log_in(client, user.email, user.password)
    assert response.status_code == 302
    client.test_user = user
    return client


@pytest.fixture
def handler_client(app, make_user):
    """A client logged in as a handler."""
    return _logged_in_client(app, make_user, ROLE_HANDLER, "handler@example.com")


@pytest.fixture
def compliance_client(app, make_user):
    """A client logged in as a compliance reviewer."""
    return _logged_in_client(app, make_user, ROLE_COMPLIANCE, "reviewer@example.com")
