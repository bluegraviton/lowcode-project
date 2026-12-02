"""Intake routes (A-2, SC-03, R-SEC-01, R-SEC-02, D-11): form, POST and responses."""

import re
from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from app.config import ACTION_PERMISSION_DENIED
from app.core import clock
from app.core.audit.models import AuditEvent
from app.core.db import db
from app.features.complaints import repository
from app.features.correspondence.models import Correspondence
from conftest import csrf_token


@pytest.fixture
def clock_at_2_nov(monkeypatch):
    moment = datetime(2026, 11, 2, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(clock, "now", lambda: moment)


@pytest.fixture
def handler(holidays_loaded, make_user, login_as, clock_at_2_nov):
    make_user(email="handler.one@example.com", name="Hannah Handler")
    return login_as("handler.one@example.com")


@pytest.fixture
def reviewer(holidays_loaded, make_user, login_as, clock_at_2_nov):
    make_user(role="compliance", email="reviewer.one@example.com", name="Rita Reviewer")
    return login_as("reviewer.one@example.com")


def form_data(client, token_page="/complaints/new", **overrides):
    data = {
        "csrf_token": csrf_token(client, token_page),
        "complainant_name": "Test Person",
        "complainant_email": "person@example.com",
        "complainant_phone": "",
        "received_date": "2026-10-22",
        "received_channel": "phone",
        "product": "motor",
        "category": "claims_handling",
        "description": "Synthetic: windscreen claim refused.",
        "receipt_note": "",
    }
    data.update(overrides)
    return data


def stored(app):
    with app.app_context():
        return len(repository.list_complaints()), db.session.query(Correspondence).count()


# --- the form --------------------------------------------------------------------


def test_the_form_renders_for_a_handler(handler):
    response = handler.get("/complaints/new")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    for name in (
        "complainant_name",
        "complainant_email",
        "complainant_phone",
        "received_date",
        "received_channel",
        "product",
        "category",
        "description",
        "receipt_note",
        "csrf_token",
    ):
        assert f'name="{name}"' in html


def test_every_input_has_a_label_and_required_fields_say_so(handler):
    html = handler.get("/complaints/new").get_data(as_text=True)
    tags = re.findall(r"<(?:input|select|textarea)[^>]*>", html)
    inputs = [
        re.search(r'\bid="([^"]+)"', t).group(1)
        for t in tags
        if 'type="hidden"' not in t and 'type="submit"' not in t
    ]
    assert inputs
    for field_id in inputs:
        assert f'for="{field_id}"' in html, field_id
    assert (
        html.count("(required)") == 7
    )  # name, email, date, channel, product, category, description
    assert "(optional)" in html


def test_the_date_input_stops_at_today(handler):
    html = handler.get("/complaints/new").get_data(as_text=True)
    assert 'type="date"' in html and 'max="2026-11-02"' in html


def test_selects_use_the_config_labels(handler):
    html = handler.get("/complaints/new").get_data(as_text=True)
    for label in ("Phone", "In person", "Motor insurance", "Claims handling", "Advice and sales"):
        assert label in html


def test_the_form_stacks_on_narrow_screens(handler):
    html = handler.get("/complaints/new").get_data(as_text=True)
    assert 'class="row g-3"' in html and "col-12 col-md-6" in html
    assert "<style" not in html and 'style="' not in html  # D-9


def test_a_reviewer_gets_the_not_allowed_page_and_an_audit_event(reviewer, app):  # D-2
    response = reviewer.get("/complaints/new")
    assert response.status_code == 403 and "Not allowed" in response.get_data(as_text=True)
    with app.app_context():
        event = db.session.execute(
            select(AuditEvent).where(AuditEvent.action == ACTION_PERMISSION_DENIED)
        ).scalar_one()
        assert event.change_details == {"required_roles": ["handler"], "actor_role": "compliance"}


def test_the_form_page_needs_login(client):
    assert client.get("/complaints/new").status_code == 302


# --- POST /complaints --------------------------------------------------------------


def test_a_valid_post_redirects_303_to_the_new_case(handler, app):
    response = handler.post("/complaints", data=form_data(handler))
    assert response.status_code == 303
    assert re.fullmatch(r"/complaints/\d+", response.headers["Location"])
    assert stored(app) == (1, 1)
    page = handler.get(response.headers["Location"])
    html = page.get_data(as_text=True)
    assert "CMP-2026-0001" in html and "logged" in html.lower()  # flashed message
    assert "30 October 2026" in html and "20 November 2026" in html and "18 December 2026" in html


def test_the_flash_message_shows_once(handler):
    location = handler.post("/complaints", data=form_data(handler)).headers["Location"]
    assert "has been logged" in handler.get(location).get_data(as_text=True)
    assert "has been logged" not in handler.get(location).get_data(as_text=True)


def test_a_future_date_re_renders_400_and_stores_nothing(handler, app):  # SC-03
    response = handler.post("/complaints", data=form_data(handler, received_date="2026-11-03"))
    html = response.get_data(as_text=True)
    assert response.status_code == 400
    assert 'role="alert"' in html and "cannot be in the future" in html
    assert 'value="Test Person"' in html  # the typed values are kept
    assert stored(app) == (0, 0)


def test_an_invalid_email_re_renders_400_and_stores_nothing(handler, app):
    response = handler.post("/complaints", data=form_data(handler, complainant_email="nope"))
    assert response.status_code == 400 and 'role="alert"' in response.get_data(as_text=True)
    assert stored(app) == (0, 0)


@pytest.mark.parametrize(
    "overrides",
    [
        {"complainant_name": ""},
        {"description": ""},
        {"received_date": ""},
        {"received_date": "not-a-date"},
        {"received_channel": "fax"},
        {"product": ""},
        {"category": "x"},
        {"complainant_name": "n" * 121},
        {"description": "d" * 2001},
        {"complainant_phone": "1" * 31},
        {"receipt_note": "r" * 501},
    ],
)
def test_other_invalid_input_is_400_and_stores_nothing(handler, app, overrides):
    response = handler.post("/complaints", data=form_data(handler, **overrides))
    assert response.status_code == 400
    assert stored(app) == (0, 0)


def test_the_error_summary_links_to_the_fields_and_names_them(handler):
    html = handler.post(
        "/complaints", data=form_data(handler, complainant_name="", description="")
    ).get_data(as_text=True)
    assert (
        'role="alert"' in html
        and 'href="#complainant_name"' in html
        and 'href="#description"' in html
    )
    assert 'aria-invalid="true"' in html


def test_a_service_level_problem_is_shown_in_the_summary(handler, app):
    # The empty calendar passes the form but is refused by the service.
    with app.app_context():
        from app.core.holidays.models import PublicHoliday

        db.session.query(PublicHoliday).delete()
        db.session.commit()
    response = handler.post("/complaints", data=form_data(handler))
    assert response.status_code == 400 and "load-holidays" in response.get_data(as_text=True)
    assert stored(app) == (0, 0)


def test_a_post_without_a_csrf_token_is_refused(handler, app):
    data = form_data(handler)
    del data["csrf_token"]
    assert handler.post("/complaints", data=data).status_code == 400
    assert stored(app) == (0, 0)


def test_a_reviewer_post_is_a_403_with_nothing_stored(reviewer, app):  # SC-07
    # The token comes from the list page: the form page is itself refused and audited for a reviewer.
    data = form_data(reviewer, token_page="/", received_date="2026-10-22")
    response = reviewer.post("/complaints", data=data)
    assert response.status_code == 403 and stored(app) == (0, 0)
    with app.app_context():
        assert db.session.query(AuditEvent).filter_by(action=ACTION_PERMISSION_DENIED).count() == 1


def test_an_anonymous_post_goes_to_login(client, app):
    response = client.post("/complaints", data={"csrf_token": csrf_token(client)})
    assert response.status_code == 302 and "/login" in response.headers["Location"]


def test_the_complaint_is_assigned_to_the_posting_handler(handler, app):
    handler.post("/complaints", data=form_data(handler))
    with app.app_context():
        assert repository.list_complaints()[0].handler_id == handler.test_user.id


@pytest.mark.parametrize(
    "method, path",
    [
        ("GET", "/complaints"),
        ("PUT", "/complaints"),
        ("POST", "/complaints/new"),
        ("POST", "/complaints/1"),
        ("DELETE", "/complaints/1"),
        ("PUT", "/complaints/1"),
    ],
)
def test_wrong_methods_are_405(handler, method, path):
    assert handler.open(path, method=method).status_code == 405


def test_no_route_can_change_the_receipt_date(app):  # SC-03
    rules = {
        (r.rule, m) for r in app.url_map.iter_rules() for m in r.methods if r.endpoint != "static"
    }
    assert not [r for r, m in rules if m in {"PUT", "PATCH", "DELETE"}]
    assert not [r for r, _ in rules if "received" in r or "edit" in r]
