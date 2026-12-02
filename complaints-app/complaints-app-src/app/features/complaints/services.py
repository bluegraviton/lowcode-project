"""Complaints service: scoped lists, intake (A-2) and the seed.

Rules here: SC-07 and R-SEC-02 (handlers see assigned cases only, reviewers see
all), SC-03 and R-SEC-01 (intake validation, locked receipt date), A-2 (one
transaction), D-3 (reference), D-5 (seed).
"""

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from app.config import (
    ACTION_COMPLAINT_CREATED,
    ACTION_PERMISSION_DENIED,
    CATEGORIES,
    CATEGORY_LABELS,
    CHANNEL_LABELS,
    CHANNELS,
    CURRENCY_SYMBOL,
    DENIAL_NOT_ASSIGNED,
    DESCRIPTION_MAX_LENGTH,
    DRAFT_STATUS_LABEL,
    EMAIL_MAX_LENGTH,
    MESSAGE_STATUS_DRAFT,
    NAME_MAX_LENGTH,
    OUTCOME_LABELS,
    PASSWORD_MIN_LENGTH,
    PHONE_MAX_LENGTH,
    PRODUCT_LABELS,
    PRODUCTS,
    RECEIPT_NOTE_MAX_LENGTH,
    REFERENCE_PREFIX,
    REFERENCE_SEQUENCE_DIGITS,
    ROLE_COMPLIANCE,
    ROLE_HANDLER,
    ROOT_CAUSE_LABELS,
    STATUS_CLOSED,
    STATUS_LABELS,
    STATUS_LOGGED,
)
from app.core import clock
from app.core.audit import services as audit
from app.core.dates import format_date
from app.core.db import transaction
from app.core.errors import (
    CaseNotFound,
    DuplicateReference,
    HolidayCalendarUnavailable,
    PermissionDenied,
    ValidationFailed,
)
from app.core.holidays import services as holidays
from app.deadlines.working_days import HolidayRangeError
from app.features.auth import services as auth
from app.features.auth.services import Actor
from app.features.complaints import repository
from app.features.complaints.repository import Complaint, NewComplaint
from app.features.correspondence import services as correspondence
from app.features.milestones import services as milestones

# The same shape check as auth provisioning uses (auth keeps its copy private).
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_REFERENCE_LIMIT = 10**REFERENCE_SEQUENCE_DIGITS - 1


@dataclass(frozen=True)
class ComplaintRow:
    """One row of the complaints list, with display text already resolved."""

    id: int
    reference: str
    complainant_name: str
    product_label: str
    category_label: str
    status_label: str
    received_date: date
    received_date_text: str
    next_deadline: milestones.NextDeadline | None


@dataclass(frozen=True)
class DraftView:
    """A message shown on the case page."""

    recipient_email: str
    subject: str
    status_label: str
    body: str


@dataclass(frozen=True)
class CaseView:
    """Everything the case page shows, with display text resolved (SC-07)."""

    id: int
    reference: str
    status_label: str
    handler_name: str
    received_date: date
    received_date_text: str
    channel_label: str
    receipt_note: str | None
    complainant_name: str
    complainant_email: str
    complainant_phone: str | None
    product_label: str
    category_label: str
    description: str
    findings: str | None
    root_cause_label: str | None
    outcome_label: str | None
    outcome_rationale: str | None
    redress_text: str | None
    deadlines: list[milestones.CountdownRow]
    drafts: list[DraftView]


@dataclass(frozen=True)
class ComplaintData:
    """The intake form fields, as submitted. Validated again by create_complaint."""

    complainant_name: str
    complainant_email: str
    complainant_phone: str | None
    received_date: date | None
    received_channel: str
    product: str
    category: str
    description: str
    receipt_note: str | None


@dataclass(frozen=True)
class SeedResult:
    """What a seed run did."""

    users_created: int
    users_reused: int
    complaints_created: int
    complaints_skipped: int


def list_complaint_rows(actor: Actor) -> list[ComplaintRow]:
    """Return the complaints the actor may see, most recently received first.

    Reviewers see every complaint; anyone else sees only the complaints assigned
    to them (SC-07, R-SEC-02).
    """
    if actor.role == ROLE_COMPLIANCE:
        complaints = repository.list_complaints()
    else:
        complaints = repository.list_complaints_for_handler(actor.id)
    complaints = sorted(complaints, key=lambda c: (c.received_date, c.reference), reverse=True)
    next_up = milestones.next_deadlines([c.id for c in complaints])  # one query for all rows
    return [
        ComplaintRow(
            id=c.id,
            reference=c.reference,
            complainant_name=c.complainant_name,
            product_label=PRODUCT_LABELS[c.product],
            category_label=CATEGORY_LABELS[c.category],
            status_label=STATUS_LABELS[c.status],
            received_date=c.received_date,
            received_date_text=format_date(c.received_date),
            next_deadline=next_up[c.id],
        )
        for c in complaints
    ]


def can_create_complaints(actor: object) -> bool:
    """Return True if the user may log complaints, for showing the navigation link.

    The service decides; templates never test a role (R-SEC-02). The route and
    create_complaint enforce it again.
    """
    return (
        bool(getattr(actor, "is_authenticated", True))
        and getattr(actor, "role", None) == ROLE_HANDLER
    )


def require_can_create(actor: Actor) -> None:
    """Allow only handlers; a denial is audited and raises PermissionDenied (D-2)."""
    auth.require_role(actor, ROLE_HANDLER)


def _deny_not_assigned(actor: Actor, complaint_id: int) -> None:
    """Audit and refuse a handler's request for a case that is not assigned to them (D-2)."""
    with transaction():
        audit.record_event(
            ACTION_PERMISSION_DENIED,
            actor.id,
            complaint_id,
            {"actor_role": actor.role, "reason": DENIAL_NOT_ASSIGNED},
        )
    raise PermissionDenied()


def get_case(actor: Actor, complaint_id: int) -> CaseView:
    """Return one case for display (SC-07, R-SEC-02, D-2).

    A missing id raises CaseNotFound. A handler asking for a case assigned to
    someone else is audited with the complaint id and refused; reviewers read
    every case. Reads only otherwise.
    """
    complaint = repository.get_complaint(complaint_id)
    if complaint is None:
        raise CaseNotFound(complaint_id)
    if actor.role != ROLE_COMPLIANCE and complaint.handler_id != actor.id:
        _deny_not_assigned(actor, complaint_id)
    handler = auth.get_user(complaint.handler_id)
    redress = complaint.redress_amount
    return CaseView(
        id=complaint.id,
        reference=complaint.reference,
        status_label=STATUS_LABELS[complaint.status],
        handler_name=handler.name if handler else "Unknown",
        received_date=complaint.received_date,
        received_date_text=format_date(complaint.received_date),
        channel_label=CHANNEL_LABELS[complaint.received_channel],
        receipt_note=complaint.receipt_note,
        complainant_name=complaint.complainant_name,
        complainant_email=complaint.complainant_email,
        complainant_phone=complaint.complainant_phone,
        product_label=PRODUCT_LABELS[complaint.product],
        category_label=CATEGORY_LABELS[complaint.category],
        description=complaint.description,
        findings=complaint.findings,
        root_cause_label=ROOT_CAUSE_LABELS.get(complaint.root_cause_category),
        outcome_label=OUTCOME_LABELS.get(complaint.outcome),
        outcome_rationale=complaint.outcome_rationale,
        redress_text=f"{CURRENCY_SYMBOL}{redress:,.2f}" if complaint.outcome else None,
        deadlines=milestones.countdown_for_complaint(complaint.id),
        drafts=[
            DraftView(m.recipient_email, m.subject, DRAFT_STATUS_LABEL, m.body)
            for m in correspondence.list_messages(complaint.id)
            if m.status == MESSAGE_STATUS_DRAFT
        ],
    )


def _clean(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _validate(data: ComplaintData, today: date) -> tuple[ComplaintData, list[str]]:
    """Return the cleaned data and every problem found (R-SEC-01, SC-03)."""
    problems: list[str] = []
    name, email = (
        _clean(data.complainant_name),
        auth.normalise_email(_clean(data.complainant_email)),
    )
    phone, note = _clean(data.complainant_phone) or None, _clean(data.receipt_note) or None
    description = _clean(data.description)
    if not name:
        problems.append("Complainant name is required.")
    elif len(name) > NAME_MAX_LENGTH:
        problems.append(f"Complainant name must be at most {NAME_MAX_LENGTH} characters.")
    if not email:
        problems.append("Complainant email is required.")
    elif len(email) > EMAIL_MAX_LENGTH or not _EMAIL_PATTERN.match(email):
        problems.append("Complainant email is not a valid address.")
    if phone and len(phone) > PHONE_MAX_LENGTH:
        problems.append(f"Phone number must be at most {PHONE_MAX_LENGTH} characters.")
    received = data.received_date
    if not isinstance(received, date) or isinstance(received, datetime):
        problems.append("Date received is required.")
    elif received > today:  # SC-03: the Europe/Dublin date, never a future one
        problems.append("Date received cannot be in the future.")
    for value, allowed, label in (
        (data.received_channel, CHANNELS, "Channel"),
        (data.product, PRODUCTS, "Product"),
        (data.category, CATEGORIES, "Category"),
    ):
        if value not in allowed:
            problems.append(f"{label} is not one of the allowed choices.")
    if not description:
        problems.append("Description is required.")
    elif len(description) > DESCRIPTION_MAX_LENGTH:
        problems.append(f"Description must be at most {DESCRIPTION_MAX_LENGTH} characters.")
    if note and len(note) > RECEIPT_NOTE_MAX_LENGTH:
        problems.append(f"Receipt note must be at most {RECEIPT_NOTE_MAX_LENGTH} characters.")
    cleaned = ComplaintData(
        name,
        email,
        phone,
        received,
        data.received_channel,
        data.product,
        data.category,
        description,
        note,
    )
    return cleaned, problems


def _fail(problems: list[str]) -> ValidationFailed:
    return ValidationFailed(" ".join(problems), problems)


def create_complaint(actor: Actor, data: ComplaintData) -> Complaint:
    """Log a complaint, its milestones and the acknowledgement draft in one transaction (A-2).

    Only handlers may create complaints; a reviewer attempt is audited and
    refused (D-2, SC-07). Everything is validated and every date computed before
    anything is written; any later failure rolls the whole transaction back.
    The receipt date is stored once and has no update path (SC-03).
    """
    auth.require_role(actor, ROLE_HANDLER)
    created_at = clock.now()
    today = clock.local_date(created_at)  # R-DATE-02: the Dublin date, not UTC
    cleaned, problems = _validate(data, today)
    if problems:
        raise _fail(problems)
    try:
        calendar = holidays.holiday_dates()
        milestones.intake_due_dates(cleaned.received_date, calendar)  # check before writing
    except HolidayCalendarUnavailable as error:
        raise ValidationFailed(str(error)) from error
    except HolidayRangeError as error:
        raise ValidationFailed(
            f"Cannot calculate the deadlines: {error}. Load holiday data for those years first."
        ) from error
    handler = auth.get_user(actor.id)
    if handler is None:
        raise ValidationFailed("Your account could not be found.")
    with transaction():
        sequence = repository.next_reference_sequence(today.year)
        if sequence > _REFERENCE_LIMIT:
            raise ValidationFailed(f"No more references are available for {today.year}.")
        reference = f"{REFERENCE_PREFIX}-{today.year}-{sequence:0{REFERENCE_SEQUENCE_DIGITS}d}"
        try:
            stored = repository.add_complaint(
                NewComplaint(
                    reference=reference,
                    handler_id=actor.id,
                    complainant_name=cleaned.complainant_name,
                    complainant_email=cleaned.complainant_email,
                    complainant_phone=cleaned.complainant_phone,
                    received_date=cleaned.received_date,
                    received_channel=cleaned.received_channel,
                    receipt_note=cleaned.receipt_note,
                    product=cleaned.product,
                    category=cleaned.category,
                    description=cleaned.description,
                    status=STATUS_LOGGED,
                    findings=None,
                    root_cause_category=None,
                    outcome=None,
                    outcome_rationale=None,
                    redress_amount=Decimal("0.00"),
                    revision=1,
                    completed_at=None,
                    day40_outcome=None,
                    closed_at=None,
                    created_at=created_at,
                    updated_at=created_at,
                )
            )
        except DuplicateReference as error:
            raise ValidationFailed(
                "Another complaint took that reference at the same moment. Please try again."
            ) from error
        milestones.create_intake_milestones(stored.id, stored.received_date, calendar)
        correspondence.create_acknowledgement_draft(
            complaint_id=stored.id,
            reference=stored.reference,
            complainant_name=stored.complainant_name,
            complainant_email=stored.complainant_email,
            received_date=stored.received_date,
            description=stored.description,
            contact_name=handler.name,
        )
        audit.record_event(
            ACTION_COMPLAINT_CREATED, actor.id, stored.id, {"reference": stored.reference}
        )
    return stored


def missing_sample_users() -> list[str]:
    """Return the emails of sample users that do not exist yet (D-5)."""
    return [u.email for u in repository.sample_users() if auth.find_user_by_email(u.email) is None]


def _ensure_sample_users(password: str | None) -> tuple[dict[int, int], int, int]:
    """Reuse existing sample users by email and create the rest (D-5).

    Returns the sample-id to real-id map and the created and reused counts.
    Validates the password before creating anything.
    """
    sample = repository.sample_users()
    missing = missing_sample_users()
    if missing and (password is None or len(password) < PASSWORD_MIN_LENGTH):
        raise ValidationFailed(
            f"A password of at least {PASSWORD_MIN_LENGTH} characters is needed to create "
            f"the sample users: {', '.join(missing)}."
        )
    ids, created = {}, 0
    for user in sample:
        existing = auth.find_user_by_email(user.email)
        if existing is None:
            existing = auth.provision_user(user.name, user.email, user.role, password)
            created += 1
        elif existing.role != user.role:
            raise ValidationFailed(f"{user.email} exists with a different role.")
        ids[user.id] = existing.id
    return ids, created, len(sample) - created


def _acknowledged_at(complaint: Complaint):
    """Seed rule SD-3: every complaint but a logged one is already acknowledged."""
    return None if complaint.status == STATUS_LOGGED else complaint.created_at


def seed_sample_data(password: str | None) -> SeedResult:
    """Load the synthetic sample users and complaints into the database (D-5).

    Users are matched by email and reused; complaints are matched by reference,
    so a second run changes nothing. Each new complaint gets its milestones
    (rule SD-3) and a complaint_created audit event with no actor. The
    complaints are written in one transaction.
    """
    try:
        calendar = holidays.holiday_dates()
    except HolidayCalendarUnavailable as error:
        raise ValidationFailed(f"Cannot seed: {error}") from error
    user_ids, users_created, users_reused = _ensure_sample_users(password)
    created = skipped = 0
    with transaction():
        for sample in repository.sample_complaints():
            if repository.get_complaint_by_reference(sample.reference) is not None:
                skipped += 1
                continue
            fields = {k: v for k, v in sample.__dict__.items() if k != "id"}
            fields["handler_id"] = user_ids[sample.handler_id]
            stored = repository.add_complaint(NewComplaint(**fields))
            milestones.create_seed_milestones(
                stored.id,
                stored.received_date,
                stored.created_at,
                acknowledged_at=_acknowledged_at(stored),
                investigation_completed_at=stored.completed_at,
                closed_at=stored.closed_at if stored.status == STATUS_CLOSED else None,
                holidays=calendar,
            )
            audit.record_event(
                ACTION_COMPLAINT_CREATED, None, stored.id, {"reference": stored.reference}
            )
            created += 1
    return SeedResult(users_created, users_reused, created, skipped)
