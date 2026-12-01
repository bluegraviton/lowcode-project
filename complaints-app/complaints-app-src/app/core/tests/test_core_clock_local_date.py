"""Local (Europe/Dublin) date helper tests (R-DATE-02).

Expected dates are hand-derived: Dublin is UTC+1 in summer (BST) and UTC+0 in
winter (GMT).
"""

from datetime import date, datetime, timezone

import pytest

from app.core import clock


def test_late_utc_evening_in_summer_is_the_next_dublin_day():
    # R-DATE-02: 23:30 UTC on 30 June is 00:30 BST on 1 July.
    moment = datetime(2026, 6, 30, 23, 30, tzinfo=timezone.utc)
    assert clock.local_date(moment) == date(2026, 7, 1)


def test_late_utc_evening_in_winter_is_the_same_dublin_day():
    # R-DATE-02: in December Dublin is on GMT, so 23:30 UTC is still 15 December.
    moment = datetime(2026, 12, 15, 23, 30, tzinfo=timezone.utc)
    assert clock.local_date(moment) == date(2026, 12, 15)


def test_a_naive_datetime_is_refused():
    with pytest.raises(ValueError):
        clock.local_date(datetime(2026, 6, 30, 23, 30))


def test_local_today_follows_a_patched_clock_now(monkeypatch):
    monkeypatch.setattr(
        clock, "now", lambda: datetime(2026, 6, 30, 23, 30, tzinfo=timezone.utc)
    )
    assert clock.local_today() == date(2026, 7, 1)
    monkeypatch.setattr(
        clock, "now", lambda: datetime(2026, 11, 11, 12, 0, tzinfo=timezone.utc)
    )
    assert clock.local_today() == date(2026, 11, 11)


def test_local_today_returns_a_date_not_a_datetime():
    assert type(clock.local_today()) is date
