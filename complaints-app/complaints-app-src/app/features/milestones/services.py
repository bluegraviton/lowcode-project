"""Milestones service: creates the deadlines of a complaint and shows their countdown.

A-2, R-DATE-01, R-DATE-02, Core Spec 5.1. The create functions never open a
transaction: they run inside the caller's. The countdown functions only read.
"""

from dataclasses import dataclass
from datetime import date, datetime

from app.config import (
    ACKNOWLEDGEMENT_WORKING_DAYS,
    COUNTDOWN_DONE_LATE,
    COUNTDOWN_DONE_ON_TIME,
    COUNTDOWN_DUE_TODAY,
    COUNTDOWN_OPEN,
    COUNTDOWN_OVERDUE,
    COUNTDOWN_STATUS_LABELS,
    COUNTDOWN_WAIVED,
    FINAL_RESPONSE_WORKING_DAYS,
    MILESTONE_ACKNOWLEDGEMENT,
    MILESTONE_DONE_LABELS,
    MILESTONE_FINAL_RESPONSE,
    MILESTONE_FIRST_SEQUENCE,
    MILESTONE_LABELS,
    MILESTONE_NEXT_ACTIONS,
    MILESTONE_PROGRESS_UPDATE,
    MILESTONE_UNRESOLVED_NOTIFICATION,
    PROGRESS_UPDATE_INTERVAL_WORKING_DAYS,
    UNRESOLVED_NOTIFICATION_WORKING_DAYS,
    WAIVER_LABELS,
    WAIVER_MISSED,
    WAIVER_NOT_APPLICABLE,
)
from app.core import clock
from app.core.dates import format_date
from app.core.errors import HolidayCalendarUnavailable
from app.core.holidays import services as holiday_services
from app.deadlines.working_days import HolidayRangeError, add_working_days, working_days_remaining
from app.features.milestones import repository
from app.features.milestones.repository import MilestoneRecord

# Intake milestones, each due receipt date + this many working days (Core Spec 5.1).
_INTAKE = (
    (MILESTONE_ACKNOWLEDGEMENT, ACKNOWLEDGEMENT_WORKING_DAYS),
    (MILESTONE_PROGRESS_UPDATE, PROGRESS_UPDATE_INTERVAL_WORKING_DAYS),
    (MILESTONE_UNRESOLVED_NOTIFICATION, UNRESOLVED_NOTIFICATION_WORKING_DAYS),
)


def waiver_reason(due_date: date, final_response_sent: date) -> str:
    """Return the R-CLOSE-03 waiver reason for a milestone still open at closure.

    not_applicable if it is due on or after the date the final response was sent,
    otherwise missed.
    """
    return WAIVER_NOT_APPLICABLE if due_date >= final_response_sent else WAIVER_MISSED


def intake_due_dates(receipt_date: date, holidays: frozenset[date]) -> list[tuple[str, date]]:
    """Return (type, due date) for each intake milestone, writing nothing.

    Raises HolidayRangeError if the receipt date or a due date lies outside the
    holiday calendar (R-DATE-02). Callers use it to check a receipt date before
    they start writing.
    """
    return [(kind, add_working_days(receipt_date, days, holidays)) for kind, days in _INTAKE]


def create_intake_milestones(
    complaint_id: int, receipt_date: date, holidays: frozenset[date]
) -> list[MilestoneRecord]:
    """Create the acknowledgement, first progress update and day-40 milestones (A-2).

    Raises HolidayRangeError, before writing anything, if the receipt date or a
    due date lies outside the holiday calendar (R-DATE-02).
    """
    now = clock.now()
    return [
        repository.add_milestone(complaint_id, kind, MILESTONE_FIRST_SEQUENCE, due, now)
        for kind, due in intake_due_dates(receipt_date, holidays)
    ]


def create_seed_milestones(
    complaint_id: int,
    receipt_date: date,
    created_at: datetime,
    acknowledged_at: datetime | None,
    investigation_completed_at: datetime | None,
    closed_at: datetime | None,
    holidays: frozenset[date],
) -> list[MilestoneRecord]:
    """Create the milestones of a seeded complaint in their final state (seed rule SD-3).

    The intake milestones always exist; the acknowledgement is completed at
    acknowledged_at when given. A final-response milestone, due 5 working days
    after the Europe/Dublin date of investigation_completed_at, exists when that
    is given. When closed_at is given the final response counts as sent then,
    and every other open milestone is waived as R-CLOSE-03 describes.
    """
    due = dict(intake_due_dates(receipt_date, holidays))
    plan = [
        (kind, due[kind], acknowledged_at if kind == MILESTONE_ACKNOWLEDGEMENT else None)
        for kind, _ in _INTAKE
    ]
    if investigation_completed_at is not None:
        final_due = add_working_days(
            clock.local_date(investigation_completed_at), FINAL_RESPONSE_WORKING_DAYS, holidays
        )
        plan.append((MILESTONE_FINAL_RESPONSE, final_due, closed_at))
    records = []
    for kind, due_date, completed_at in plan:
        waived_at = waived_reason = None
        if closed_at is not None and completed_at is None:
            waived_at = closed_at
            waived_reason = waiver_reason(due_date, clock.local_date(closed_at))
        records.append(
            repository.add_milestone(
                complaint_id,
                kind,
                MILESTONE_FIRST_SEQUENCE,
                due_date,
                created_at,
                completed_at=completed_at,
                waived_at=waived_at,
                waived_reason=waived_reason,
            )
        )
    return records


@dataclass(frozen=True)
class CountdownRow:
    """One line of the deadlines panel, with its display text resolved (Core Spec 5.1)."""

    milestone_id: int
    type: str
    label: str
    due_date: date
    due_date_text: str
    completed_date: date | None
    completed_date_text: str | None
    status_code: str
    status_label: str
    headline: str
    working_days_text: str
    next_action: str | None


@dataclass(frozen=True)
class NextDeadline:
    """The earliest open milestone of a complaint, for the list page."""

    label: str
    due_date: date
    due_date_text: str
    overdue: bool


def _days(n: int) -> str:
    return f"{n} working day" + ("" if n == 1 else "s")


def _usable_holidays() -> frozenset[date] | None:
    """Return the holiday dates, or None if the calendar cannot be trusted.

    Without it the countdown still shows exact dates and date-based status; it
    only drops the working-day count (which needs the calendar).
    """
    try:
        return holiday_services.holiday_dates()
    except HolidayCalendarUnavailable:
        return None


def _working_days_between(today: date, due: date, holidays: frozenset[date] | None) -> int | None:
    """Return the signed working-day count, or None when it cannot be calculated."""
    if holidays is None:
        return None
    try:
        return working_days_remaining(today, due, holidays)
    except HolidayRangeError:
        return None


def _describe(
    record: MilestoneRecord, today: date, holidays: frozenset[date] | None
) -> CountdownRow:
    """Build the countdown text of one milestone (R-DATE-02, D-12).

    Overdue means today is after the due date. The working-day count is used
    only for the number in the text: a deadline missed on a Friday has a count
    of 0 on Saturday and Sunday, which must still read as overdue.
    """
    label = MILESTONE_LABELS[record.type]
    due_text = format_date(record.due_date)
    completed = clock.local_date(record.completed_at) if record.completed_at else None
    completed_text = format_date(completed) if completed else None
    next_action = None
    working_days_text = "\u2014"
    if record.waived_at is not None:
        status = COUNTDOWN_WAIVED
        waived_text = format_date(clock.local_date(record.waived_at))
        headline = f"{label} waived on {waived_text} \u2014 {WAIVER_LABELS[record.waived_reason]}"
    elif completed is not None:
        status = COUNTDOWN_DONE_ON_TIME if completed <= record.due_date else COUNTDOWN_DONE_LATE
        verdict = "within deadline" if status == COUNTDOWN_DONE_ON_TIME else "late"
        headline = f"{MILESTONE_DONE_LABELS[record.type]} {completed_text} \u2014 {verdict}"
    else:
        next_action = MILESTONE_NEXT_ACTIONS[record.type]
        count = _working_days_between(today, record.due_date, holidays)
        if today > record.due_date:
            status = COUNTDOWN_OVERDUE
            by = f" by {_days(-count)}" if count is not None and count < 0 else ""
            headline = f"{label} overdue{by} \u2014 was due {due_text}"
            working_days_text = (
                f"{_days(-count)} overdue" if count is not None and count < 0 else "Overdue"
            )
        elif today == record.due_date:
            status = COUNTDOWN_DUE_TODAY
            headline = f"{label} due today \u2014 {due_text}"
            working_days_text = "Due today"
        else:
            status = COUNTDOWN_OPEN
            within = f" in {_days(count)}" if count is not None else ""
            headline = f"{label} due{within} \u2014 {due_text}"
            working_days_text = f"{_days(count)} left" if count is not None else "\u2014"
    return CountdownRow(
        milestone_id=record.id,
        type=record.type,
        label=label,
        due_date=record.due_date,
        due_date_text=due_text,
        completed_date=completed,
        completed_date_text=completed_text,
        status_code=status,
        status_label=COUNTDOWN_STATUS_LABELS[status],
        headline=headline,
        working_days_text=working_days_text,
        next_action=next_action,
    )


def countdown_for_complaint(complaint_id: int) -> list[CountdownRow]:
    """Return the deadlines panel rows of one complaint, earliest due first.

    Today is the Europe/Dublin date from clock.local_today(). Reads only (no GET writes).
    """
    today, holidays = clock.local_today(), _usable_holidays()
    return [_describe(r, today, holidays) for r in repository.list_for_complaint(complaint_id)]


def next_deadlines(complaint_ids: list[int]) -> dict[int, NextDeadline | None]:
    """Return each complaint's earliest open milestone, or None, using one query.

    Overdue is decided by comparing dates (D-12).
    """
    today = clock.local_today()
    result: dict[int, NextDeadline | None] = dict.fromkeys(complaint_ids)
    for record in repository.list_for_complaints(list(complaint_ids)):  # earliest due first
        if (
            record.completed_at is None
            and record.waived_at is None
            and result[record.complaint_id] is None
        ):
            result[record.complaint_id] = NextDeadline(
                label=MILESTONE_LABELS[record.type],
                due_date=record.due_date,
                due_date_text=format_date(record.due_date),
                overdue=today > record.due_date,
            )
    return result
