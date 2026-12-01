"""The load-holidays and seed commands (F-7, D-4, D-5)."""

from sqlalchemy import select

from app.core.db import db
from app.core.holidays.models import PublicHoliday
from app.features.auth import services as auth_services
from app.features.complaints import repository
from conftest import TEST_PASSWORD


def run(app, *args, input=None):
    return app.test_cli_runner().invoke(args=list(args), input=input)


def test_load_holidays_reports_22_then_0(app):
    first = run(app, "load-holidays")
    assert first.exit_code == 0 and "22 inserted, 0 already present" in first.output
    second = run(app, "load-holidays")
    assert second.exit_code == 0 and "0 inserted, 22 already present" in second.output
    with app.app_context():
        assert len(db.session.execute(select(PublicHoliday)).scalars().all()) == 22


def test_seed_prompts_for_a_hidden_password_when_users_are_missing(holidays_loaded):
    result = run(holidays_loaded, "seed", input=f"{TEST_PASSWORD}\n{TEST_PASSWORD}\n")
    assert result.exit_code == 0, result.output
    assert TEST_PASSWORD not in result.output  # hidden prompt, never echoed
    assert "8 complaints created" in result.output
    with holidays_loaded.app_context():
        assert len(repository.list_complaints()) == 8


def test_seed_does_not_prompt_again_and_changes_nothing(holidays_loaded):
    run(holidays_loaded, "seed", input=f"{TEST_PASSWORD}\n{TEST_PASSWORD}\n")
    again = run(holidays_loaded, "seed")  # no input supplied: a prompt would fail
    assert again.exit_code == 0, again.output
    assert "0 complaints created, 8 already present" in again.output


def test_seed_takes_no_password_argument(holidays_loaded):
    result = run(holidays_loaded, "seed", "--password", "x")
    assert result.exit_code == 2


def test_seed_refuses_a_short_password_and_reprompts_nothing_is_stored(holidays_loaded):
    result = run(holidays_loaded, "seed", input="short\nshort\nshort\nshort\n")
    assert result.exit_code != 0
    with holidays_loaded.app_context():
        assert repository.list_complaints() == []
        assert auth_services.find_user_by_email("aoife.marlowe@example.com") is None


def test_seed_without_holidays_tells_the_operator_to_load_them(app):
    result = run(app, "seed", input=f"{TEST_PASSWORD}\n{TEST_PASSWORD}\n")
    assert result.exit_code != 0
    assert "load-holidays" in result.output
