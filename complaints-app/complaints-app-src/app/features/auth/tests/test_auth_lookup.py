"""Public lookup functions added to the auth service in S2b (D-5, D-2)."""

from app.features.auth import services
from app.features.auth.repository import UserRecord


def test_find_user_by_email_normalises_and_returns_a_record(app, make_user):
    user = make_user(email="lookup@example.com")
    with app.app_context():
        record = services.find_user_by_email("  Lookup@Example.COM ")
    assert isinstance(record, UserRecord)
    assert record.id == user.id


def test_find_user_by_email_returns_none_when_missing(app):
    with app.app_context():
        assert services.find_user_by_email("nobody@example.com") is None


def test_get_user_returns_a_record_even_for_an_inactive_user(app, make_user):
    user = make_user(email="gone@example.com", active=False)
    with app.app_context():
        record = services.get_user(user.id)
    assert record is not None and record.active is False


def test_get_user_returns_none_for_an_unknown_id(app):
    with app.app_context():
        assert services.get_user(9999) is None
