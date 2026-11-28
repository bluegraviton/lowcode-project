"""Version-controlled Irish holiday dataset (Core Spec Section 5, V-01).

Plain data only: no file, database or clock access. S2b's load-holidays command
will copy these rows into the PublicHoliday table; until then the working-day
functions take ie_holiday_dates() directly.

Good Friday is listed because R-DATE-01 excludes it as a working day, although
it is not a public holiday. The 2026 and 2027 dates are the project owner's
starting dataset and are NOT yet verified against the WRC public holidays page
(see docs/complaints-app/S2a_record.md). No substitute days are listed for
holidays that fall on a weekend: whether any apply is an open verification item.
"""

from datetime import date

# Must equal HOLIDAY_CALENDAR_IE in app/config.py (a test checks this); this
# package does not import config, so the name is repeated here.
CALENDAR = "IE"

_GOOD_FRIDAY = "Good Friday (non-working day under R-DATE-01; not a public holiday)"

IE_PUBLIC_HOLIDAYS: tuple[tuple[date, str], ...] = (
    # 2026
    (date(2026, 1, 1), "New Year's Day"),
    (date(2026, 2, 2), "St Brigid's Day"),
    (date(2026, 3, 17), "St Patrick's Day"),
    (date(2026, 4, 3), _GOOD_FRIDAY),
    (date(2026, 4, 6), "Easter Monday"),
    (date(2026, 5, 4), "May public holiday"),
    (date(2026, 6, 1), "June public holiday"),
    (date(2026, 8, 3), "August public holiday"),
    (date(2026, 10, 26), "October public holiday"),
    (date(2026, 12, 25), "Christmas Day"),
    (date(2026, 12, 26), "St Stephen's Day"),
    # 2027
    (date(2027, 1, 1), "New Year's Day"),
    (date(2027, 2, 1), "St Brigid's Day"),
    (date(2027, 3, 17), "St Patrick's Day"),
    (date(2027, 3, 26), _GOOD_FRIDAY),
    (date(2027, 3, 29), "Easter Monday"),
    (date(2027, 5, 3), "May public holiday"),
    (date(2027, 6, 7), "June public holiday"),
    (date(2027, 8, 2), "August public holiday"),
    (date(2027, 10, 25), "October public holiday"),
    (date(2027, 12, 25), "Christmas Day"),
    (date(2027, 12, 26), "St Stephen's Day"),
)


def ie_holiday_dates() -> frozenset[date]:
    """Return the dates of every non-working holiday in the dataset (R-DATE-01)."""
    return frozenset(day for day, _ in IE_PUBLIC_HOLIDAYS)
