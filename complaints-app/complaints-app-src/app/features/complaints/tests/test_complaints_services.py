"""Tests for the complaints service."""

from app.config import CATEGORY_LABELS, PRODUCT_LABELS, STATUS_LABELS
from app.features.complaints import repository, services


def test_one_row_per_complaint():
    assert len(services.list_complaint_rows()) == len(repository.list_complaints())


def test_each_row_shows_the_labels_for_its_own_complaint():
    rows = {row.reference: row for row in services.list_complaint_rows()}
    for c in repository.list_complaints():
        row = rows[c.reference]
        assert row.complainant_name == c.complainant_name
        assert row.received_date == c.received_date
        assert row.product_label == PRODUCT_LABELS[c.product]
        assert row.category_label == CATEGORY_LABELS[c.category]
        assert row.status_label == STATUS_LABELS[c.status]


def test_known_complaints_show_expected_text():
    # Literal expectations, so a wrong label in config.py is also caught.
    rows = {row.reference: row for row in services.list_complaint_rows()}
    first = rows["CMP-2026-0001"]
    assert (first.status_label, first.product_label, first.category_label) == (
        "Closed", "Home insurance", "Claims handling")
    assert rows["CMP-2026-0008"].status_label == "Logged"


def test_rows_are_most_recently_received_first():
    dates = [row.received_date for row in services.list_complaint_rows()]
    assert dates == sorted(dates, reverse=True)
