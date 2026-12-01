"""Platform-independent long date text (Core Spec 5.1 display examples)."""

from datetime import date

import pytest

from app.core import dates


@pytest.mark.parametrize(
    "day, text",
    [
        (date(2026, 11, 13), "13 November 2026"),
        (date(2026, 11, 1), "1 November 2026"),  # no leading zero
        (date(2027, 4, 2), "2 April 2027"),
        (date(2026, 12, 31), "31 December 2026"),
        (date(2026, 1, 9), "9 January 2026"),
    ],
)
def test_long_date_has_no_leading_zero(day, text):
    assert dates.format_date(day) == text
