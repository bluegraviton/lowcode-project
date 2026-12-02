"""Tests for the complaints service.

S2b: the list is scoped by actor. These tests use a compliance actor, who sees
every complaint, so each original assertion is unchanged. Handler scoping is
tested in test_complaints_scoping.py.
"""

from app.config import CATEGORY_LABELS, PRODUCT_LABELS, STATUS_LABELS
from app.features.complaints import repository, services

REVIEWER = "niamh.kilbride@example.com"


def rows_and_records(seeded, actor_for):
    with seeded.app_context():
        return services.list_complaint_rows(actor_for(REVIEWER)), repository.list_complaints()


def test_one_row_per_complaint(seeded, actor_for):
    rows, records = rows_and_records(seeded, actor_for)
    assert len(rows) == len(records)


def test_each_row_shows_the_labels_for_its_own_complaint(seeded, actor_for):
    rows, records = rows_and_records(seeded, actor_for)
    by_reference = {row.reference: row for row in rows}
    for c in records:
        row = by_reference[c.reference]
        assert row.complainant_name == c.complainant_name
        assert row.received_date == c.received_date
        assert row.product_label == PRODUCT_LABELS[c.product]
        assert row.category_label == CATEGORY_LABELS[c.category]
        assert row.status_label == STATUS_LABELS[c.status]


def test_known_complaints_show_expected_text(seeded, actor_for):
    # Literal expectations, so a wrong label in config.py is also caught.
    rows, _ = rows_and_records(seeded, actor_for)
    by_reference = {row.reference: row for row in rows}
    first = by_reference["CMP-2026-0001"]
    assert (first.status_label, first.product_label, first.category_label) == (
        "Closed",
        "Home insurance",
        "Claims handling",
    )
    assert by_reference["CMP-2026-0008"].status_label == "Logged"


def test_rows_are_most_recently_received_first(seeded, actor_for):
    rows, _ = rows_and_records(seeded, actor_for)
    dates = [row.received_date for row in rows]
    assert dates == sorted(dates, reverse=True)
