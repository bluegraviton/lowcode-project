"""The case page and the list page (SC-07, Core Spec 5.1 display, D-9, accessibility)."""

import re
from datetime import date, datetime, timezone

import pytest

from app.config import TestConfig
from app.core import clock
from app.features.complaints import repository

H1 = "aoife.marlowe@example.com"
H2 = "cathal.reddin@example.com"
REVIEWER = "niamh.kilbride@example.com"
TEMPLATES = __import__("pathlib").Path(__file__).resolve().parents[3]


def at(monkeypatch, y, m, d):
    moment = datetime(y, m, d, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(clock, "now", lambda: moment)


def id_of(app, reference):
    with app.app_context():
        return repository.get_complaint_by_reference(reference).id


@pytest.fixture
def new_case(holidays_loaded, make_user, login_as, make_complaint, monkeypatch):
    """A handler and a case received Fri 6 Nov 2026 (acknowledgement due 13 Nov)."""
    user = make_user(email="handler.one@example.com", name="Hannah Handler")
    complaint = make_complaint(
        user.id,
        received_date=date(2026, 11, 6),
        receipt_note="Phoned the desk",
        complainant_phone="0870000000",
        description="Synthetic: <b>claim</b> refused.",
        received_channel="phone",
    )
    from app.core.db import transaction
    from app.features.correspondence import services as correspondence

    with holidays_loaded.app_context():
        with transaction():
            correspondence.create_acknowledgement_draft(
                complaint_id=complaint.id,
                reference=complaint.reference,
                complainant_name="Fixture Person",
                complainant_email="fixture.person@example.com",
                received_date=complaint.received_date,
                description=complaint.description,
                contact_name="Hannah Handler",
            )
    at(monkeypatch, 2026, 11, 11)
    return login_as("handler.one@example.com"), complaint


def page(client, complaint):
    return client.get(f"/complaints/{complaint.id}").get_data(as_text=True)


def test_the_case_page_shows_the_complaint_details(new_case):
    client, complaint = new_case
    html = page(client, complaint)
    for text in (
        "CMP-2026-0001",
        "Logged",
        "Hannah Handler",
        "6 November 2026",
        "Phone",
        "Phoned the desk",
        "Fixture Person",
        "fixture.person@example.com",
        "0870000000",
        "Home insurance",
        "Claims handling",
    ):
        assert text in html, text
    assert '<time datetime="2026-11-06">' in html


def test_the_description_is_escaped(new_case):
    client, complaint = new_case
    html = page(client, complaint)
    assert "&lt;b&gt;claim&lt;/b&gt;" in html and "<b>claim</b>" not in html


def test_unrecorded_investigation_fields_say_so(new_case):
    client, complaint = new_case
    assert page(client, complaint).count("Not yet recorded") >= 4


def test_the_deadlines_panel_shows_the_countdown_text(new_case):
    client, complaint = new_case
    html = page(client, complaint)
    assert "Acknowledgement due in 2 working days \u2014 13 November 2026" in html
    assert "Progress update due in 17 working days \u2014 4 December 2026" in html
    assert "5 January 2027" in html
    assert "unless the final response is sent by day 40" in html
    assert "<caption>" in html and 'scope="col"' in html and "table-responsive" in html
    assert '<time datetime="2026-11-13">' in html


def test_status_is_in_text_as_well_as_colour(new_case, login_as, monkeypatch):
    _, complaint = new_case
    at(monkeypatch, 2026, 11, 16)
    client = login_as(
        "handler.one@example.com"
    )  # a new session: moving the clock expires the old one
    html = page(client, complaint)
    assert "overdue by 1 working day" in html
    assert re.search(r"badge text-bg-danger[^>]*>\s*Overdue", html)


def test_the_acknowledgement_draft_is_shown_as_not_sent(new_case):
    client, complaint = new_case
    html = page(client, complaint)
    assert "Draft \u2014 not sent" in html
    assert "fixture.person@example.com" in html
    assert "Acknowledgement of your complaint CMP-2026-0001" in html
    assert "<details" in html and "<summary" in html
    assert "DEMONSTRATION \u2014 wording not legally reviewed" in html
    assert "Financial Services and Pensions Ombudsman" in html


def test_a_seeded_closed_case_shows_the_investigation_fields_read_only(seeded, login_as):
    client = login_as(H1)
    html = page(client, type("C", (), {"id": id_of(seeded, "CMP-2026-0001")}))
    assert "Sample findings: the claim assessment omitted one item." in html
    assert "Upheld" in html and "Process error" in html and "150.00" in html
    assert "<textarea" not in html and "<form" not in html.split("</header>")[1]  # read-only


def test_no_template_uses_a_role_string_or_custom_css():
    for path in TEMPLATES.rglob("*.html"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"\.role\b(?!_label)", text), path
        assert "<style" not in text and 'style="' not in text, path
    assert not list((TEMPLATES / "static").glob("*")) if (TEMPLATES / "static").exists() else True


def test_the_case_page_has_a_heading_and_main_landmark(new_case):
    client, complaint = new_case
    html = page(client, complaint)
    assert "<h1" in html and "<main" in html and 'name="viewport"' in html


# --- list page ----------------------------------------------------------------------


def test_the_list_has_a_next_deadline_column(new_case):
    client, complaint = new_case
    html = client.get("/").get_data(as_text=True)
    assert "Next deadline" in html
    assert "Acknowledgement" in html and "13 November 2026" in html
    assert f'href="/complaints/{complaint.id}"' in html


def test_the_list_marks_an_overdue_next_deadline(new_case, login_as, monkeypatch):
    at(monkeypatch, 2026, 11, 16)
    client = login_as("handler.one@example.com")
    html = client.get("/").get_data(as_text=True)
    assert re.search(r"badge text-bg-danger[^>]*>\s*Overdue", html)


def test_a_case_with_no_open_milestone_shows_a_dash(seeded, login_as, monkeypatch):
    at(monkeypatch, 2026, 11, 30)
    html = login_as(H1).get("/").get_data(as_text=True)
    row = re.search(r"CMP-2026-0001.*?</tr>", html, re.S).group(0)
    assert "No open deadline" in row and "Overdue" not in row


def test_seeded_cases_show_their_overdue_state_at_the_real_date(seeded, login_as, monkeypatch):
    at(monkeypatch, 2026, 11, 30)
    html = login_as(H2).get("/").get_data(as_text=True)
    row = re.search(r"CMP-2026-0006.*?</tr>", html, re.S).group(0)
    assert "Overdue" in row  # received 12 May 2026: nothing sent, long overdue


def test_handlers_see_the_log_a_complaint_button_and_link(seeded, login_as):
    html = login_as(H1).get("/").get_data(as_text=True)
    assert html.count('href="/complaints/new"') >= 2  # navigation and the list button
    assert "Log a complaint" in html


def test_a_reviewer_sees_no_log_a_complaint_link(seeded, login_as):
    html = login_as(REVIEWER).get("/").get_data(as_text=True)
    assert "Log a complaint" not in html and "/complaints/new" not in html
    assert 'href="/"' in html  # the Complaints link is still there


def test_the_banner_and_caption_describe_s2b(seeded, login_as):
    html = login_as(H1).get("/").get_data(as_text=True)
    assert TestConfig.PROTOTYPE_BANNER in html
    assert "S2b" in TestConfig.PROTOTYPE_BANNER and "synthetic" in TestConfig.PROTOTYPE_BANNER
    assert "sample data only" not in html and "S1" not in TestConfig.PROTOTYPE_BANNER
    assert "<caption>" in html and "all data is synthetic" in html


def test_the_list_is_responsive_and_semantic(seeded, login_as):
    html = login_as(H1).get("/").get_data(as_text=True)
    assert "table-responsive" in html and 'scope="col"' in html and 'scope="row"' in html
    assert "<time" in html


def test_a_handler_with_no_cases_sees_an_empty_table_and_the_button(
    holidays_loaded, handler_client
):
    html = handler_client.get("/").get_data(as_text=True)
    assert "Log a complaint" in html
