"""Shared pytest fixtures, available to cross-cutting and feature tests.

Every test gets its own SQLite database. CSRF stays enabled: tests read the
token from the rendered form, as a browser would.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from app import create_app
from app.config import ENV_DATABASE_URL, ROLE_COMPLIANCE, ROLE_HANDLER, TestConfig
from app.core.db import db, transaction
from app.core.holidays import services as holiday_services
from app.features.auth import services as auth_services
from app.features.auth.models import User
from app.features.complaints import repository as complaint_repository
from app.features.complaints import services as complaint_services
from app.features.milestones import services as milestone_services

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


# --- S2b fixtures: holidays, seeded data, complaints for a given user ----------


@pytest.fixture
def holidays_loaded(app):
    """The app with the holiday dataset loaded into the database."""
    with app.app_context():
        holiday_services.load_holidays()
    return app


@pytest.fixture
def seeded(holidays_loaded):
    """The app with holidays, the three sample users and eight sample complaints."""
    with holidays_loaded.app_context():
        complaint_services.seed_sample_data(TEST_PASSWORD)
    return holidays_loaded


@pytest.fixture
def actor_for(app):
    """Return a function that looks up a user by email as a service actor."""

    def _actor(email):
        record = auth_services.find_user_by_email(email)
        assert record is not None, email
        return record

    return _actor


@pytest.fixture
def login_as(app):
    """Return a function that logs a seeded or created user in and returns a client."""

    def _login(email, password=TEST_PASSWORD):
        client = app.test_client()
        assert log_in(client, email, password).status_code == 302
        with app.app_context():
            client.test_user = auth_services.find_user_by_email(email)
        return client

    return _login


@pytest.fixture
def make_complaint(holidays_loaded):
    """Return a function that stores a complaint for a handler (fixture only).

    Built from repository and milestone calls, not the intake service, so it
    can be used before and after the intake service exists.
    """
    app = holidays_loaded

    def _make(handler_id, received_date=date(2026, 10, 22), with_milestones=True, **overrides):
        moment = datetime(2026, 11, 2, 12, 0, tzinfo=timezone.utc)
        with app.app_context():
            with transaction():
                sequence = complaint_repository.next_reference_sequence(received_date.year)
                values = dict(
                    reference=f"CMP-{received_date.year}-{sequence:04d}",
                    handler_id=handler_id,
                    complainant_name="Fixture Person",
                    complainant_email="fixture.person@example.com",
                    complainant_phone=None,
                    received_date=received_date,
                    received_channel="email",
                    receipt_note=None,
                    product="home",
                    category="claims_handling",
                    description="Fixture: synthetic complaint text.",
                    status="logged",
                    findings=None,
                    root_cause_category=None,
                    outcome=None,
                    outcome_rationale=None,
                    redress_amount=Decimal("0.00"),
                    revision=1,
                    completed_at=None,
                    day40_outcome=None,
                    closed_at=None,
                    created_at=moment,
                    updated_at=moment,
                )
                values.update(overrides)
                record = complaint_repository.add_complaint(
                    complaint_repository.NewComplaint(**values)
                )
                if with_milestones:
                    milestone_services.create_intake_milestones(
                        record.id, received_date, holiday_services.holiday_dates()
                    )
            return record

    return _make
