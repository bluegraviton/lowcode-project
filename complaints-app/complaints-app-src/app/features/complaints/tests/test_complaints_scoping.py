"""Scoped complaint list (SC-07, R-SEC-02): handlers see assigned cases only."""

import re

from app.features.auth import services as auth_services
from app.features.complaints import services

HANDLER_1 = "aoife.marlowe@example.com"
HANDLER_2 = "cathal.reddin@example.com"
REVIEWER = "niamh.kilbride@example.com"
ODD = {"CMP-2026-000%d" % n for n in (1, 3, 5, 7)}
EVEN = {"CMP-2026-000%d" % n for n in (2, 4, 6, 8)}


def refs_in(html):
    return set(re.findall(r"CMP-\d{4}-\d{4}", html))


def test_service_gives_a_handler_only_their_cases(seeded, actor_for):
    with seeded.app_context():
        mine = {r.reference for r in services.list_complaint_rows(actor_for(HANDLER_1))}
        theirs = {r.reference for r in services.list_complaint_rows(actor_for(HANDLER_2))}
    assert mine == ODD and theirs == EVEN


def test_service_gives_a_reviewer_every_case(seeded, actor_for):
    with seeded.app_context():
        rows = services.list_complaint_rows(actor_for(REVIEWER))
    assert {r.reference for r in rows} == ODD | EVEN


def test_a_handler_with_no_cases_sees_an_empty_list(seeded, make_user, actor_for):
    make_user(email="new.handler@example.com")
    with seeded.app_context():
        assert services.list_complaint_rows(actor_for("new.handler@example.com")) == []


def test_home_page_for_a_handler_shows_only_their_cases(seeded, login_as):
    html = login_as(HANDLER_1).get("/").get_data(as_text=True)
    assert refs_in(html) == ODD


def test_home_page_for_the_other_handler_shows_the_other_cases(seeded, login_as):
    html = login_as(HANDLER_2).get("/").get_data(as_text=True)
    assert refs_in(html) == EVEN


def test_home_page_for_a_reviewer_shows_all_eight(seeded, login_as):
    html = login_as(REVIEWER).get("/").get_data(as_text=True)
    assert refs_in(html) == ODD | EVEN
