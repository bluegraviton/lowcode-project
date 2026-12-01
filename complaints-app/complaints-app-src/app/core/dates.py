"""Date text that reads the same on every platform and locale."""

from datetime import date

from app.config import MONTH_NAMES


def format_date(day: date) -> str:
    """Return a date such as '13 November 2026': no leading zero, English month name.

    strftime's day-without-zero flag differs between Windows and Linux and its
    month names follow the locale, so this builds the text directly.
    """
    return f"{day.day} {MONTH_NAMES[day.month - 1]} {day.year}"
