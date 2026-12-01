"""Complaints repository: the only place this feature touches the data store.

S2b: complaints are stored in SQLite. The sample records in app.sample_data are
reached only from here, for the seed command (Build Plan 3.3); services
orchestrate the seed and never import the sample data.
"""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy.exc import IntegrityError

from app import sample_data
from app.config import REFERENCE_PREFIX
from app.core.db import db
from app.core.errors import DuplicateReference
from app.features.complaints.models import Complaint as ComplaintModel


@dataclass(frozen=True)
class Complaint:
    """One complaint record. Field names follow Core Spec Section 7."""

    id: int
    reference: str
    handler_id: int
    complainant_name: str
    complainant_email: str
    complainant_phone: Optional[str]
    received_date: date
    received_channel: str
    receipt_note: Optional[str]
    product: str
    category: str
    description: str
    status: str
    findings: Optional[str]
    root_cause_category: Optional[str]
    outcome: Optional[str]
    outcome_rationale: Optional[str]
    redress_amount: Decimal
    revision: int
    completed_at: Optional[datetime]
    day40_outcome: Optional[str]
    closed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class NewComplaint:
    """Every field of a complaint to be stored. The id is assigned by the database."""

    reference: str
    handler_id: int
    complainant_name: str
    complainant_email: str
    complainant_phone: Optional[str]
    received_date: date
    received_channel: str
    receipt_note: Optional[str]
    product: str
    category: str
    description: str
    status: str
    findings: Optional[str]
    root_cause_category: Optional[str]
    outcome: Optional[str]
    outcome_rationale: Optional[str]
    redress_amount: Decimal
    revision: int
    completed_at: Optional[datetime]
    day40_outcome: Optional[str]
    closed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class SampleUser:
    """A synthetic user from the sample data (no password)."""

    id: int
    name: str
    email: str
    role: str


_FIELDS = tuple(Complaint.__dataclass_fields__)


def _to_record(row: ComplaintModel) -> Complaint:
    return Complaint(**{name: getattr(row, name) for name in _FIELDS})


def get_complaint(complaint_id: int) -> Optional[Complaint]:
    """Return the complaint with this id, or None."""
    row = db.session.get(ComplaintModel, complaint_id)
    return _to_record(row) if row else None


def get_complaint_by_reference(reference: str) -> Optional[Complaint]:
    """Return the complaint with this reference, or None."""
    row = db.session.execute(
        db.select(ComplaintModel).where(ComplaintModel.reference == reference)
    ).scalar_one_or_none()
    return _to_record(row) if row else None


def list_complaints() -> list[Complaint]:
    """Return every complaint as an immutable record."""
    rows = db.session.execute(db.select(ComplaintModel).order_by(ComplaintModel.id)).scalars()
    return [_to_record(r) for r in rows]


def list_complaints_for_handler(handler_id: int) -> list[Complaint]:
    """Return the complaints assigned to one handler (scoped query, SC-07)."""
    rows = db.session.execute(
        db.select(ComplaintModel)
        .where(ComplaintModel.handler_id == handler_id)
        .order_by(ComplaintModel.id)
    ).scalars()
    return [_to_record(r) for r in rows]


def next_reference_sequence(year: int) -> int:
    """Return the highest stored sequence for the year plus one (D-3).

    The UNIQUE constraint on reference is the backstop if two requests compute
    the same value (limitation L-24).
    """
    prefix = f"{REFERENCE_PREFIX}-{year}-"
    references = db.session.execute(
        db.select(ComplaintModel.reference).where(ComplaintModel.reference.like(f"{prefix}%"))
    ).scalars()
    highest = 0
    for reference in references:
        tail = reference[len(prefix):]
        if tail.isdigit():
            highest = max(highest, int(tail))
    return highest + 1


def _is_reference_collision(error: IntegrityError) -> bool:
    text = str(error.orig)
    return "complaints.reference" in text or "uq_complaints_reference" in text


def add_complaint(new: NewComplaint) -> Complaint:
    """Add a complaint to the session and return it. The caller commits.

    A clash on the unique reference becomes DuplicateReference (D-3); any other
    integrity error is re-raised unchanged.
    """
    row = ComplaintModel(**{name: getattr(new, name) for name in NewComplaint.__dataclass_fields__})
    db.session.add(row)
    try:
        db.session.flush()
    except IntegrityError as error:
        if _is_reference_collision(error):
            raise DuplicateReference(new.reference) from error
        raise
    return _to_record(row)


def sample_users() -> list[SampleUser]:
    """Return the synthetic sample users, for the seed command only."""
    return [SampleUser(u["id"], u["name"], u["email"], u["role"]) for u in sample_data.USERS]


def sample_complaints() -> list[Complaint]:
    """Return the synthetic sample complaints as copies, for the seed command only."""
    return [Complaint(**dict(row)) for row in sample_data.COMPLAINTS]
