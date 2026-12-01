"""Correspondence service: message drafts from fixed templates (Core Spec Section 6).

Functions here never open a transaction: they run inside the caller's.
"""

from datetime import date
from pathlib import Path
from string import Template

from app.config import (
    ACKNOWLEDGEMENT_WORKING_DAYS,
    DEMONSTRATION_NOTICE,
    FINAL_RESPONSE_WORKING_DAYS,
    FSPO_ADDRESS,
    FSPO_NAME,
    FSPO_PHONE,
    FSPO_WEBSITE,
    MESSAGE_ACKNOWLEDGEMENT,
    MESSAGE_STATUS_DRAFT,
    PROGRESS_UPDATE_INTERVAL_WORKING_DAYS,
    RECIPIENT_COMPLAINANT,
    TEMPLATE_VERSIONS,
    UNRESOLVED_NOTIFICATION_WORKING_DAYS,
)
from app.core import clock
from app.core.dates import format_date
from app.features.correspondence import repository
from app.features.correspondence.repository import CorrespondenceRecord

_TEMPLATE_DIR = Path(__file__).resolve().parent / "message_templates"
_SUBJECT_PREFIX = "Subject: "


def _render(template_file: str, values: dict[str, str]) -> tuple[str, str]:
    """Fill a fixed plain-text template and return (subject, body).

    string.Template substitutes in one pass and never re-reads substituted
    text, so a complainant's words cannot inject template fields. The first
    line of the file is the subject.
    """
    text = (_TEMPLATE_DIR / template_file).read_text(encoding="utf-8")
    subject_line, _, body = Template(text).substitute(values).partition("\n")
    return subject_line.removeprefix(_SUBJECT_PREFIX), body.lstrip("\n")


def create_acknowledgement_draft(
    complaint_id: int,
    reference: str,
    complainant_name: str,
    complainant_email: str,
    received_date: date,
    description: str,
    contact_name: str,
) -> CorrespondenceRecord:
    """Create the acknowledgement draft sent to the complainant at intake (A-2, V-02).

    The draft is not authorised or sent; sending arrives in S4. It carries the
    template version and the demonstration notice (D-10, L-17).
    """
    subject, body = _render(
        "acknowledgement.txt",
        {
            "reference": reference,
            "notice": DEMONSTRATION_NOTICE,
            "complainant_name": complainant_name,
            "received_date": format_date(received_date),
            "description": description,
            "ack_days": ACKNOWLEDGEMENT_WORKING_DAYS,
            "update_days": PROGRESS_UPDATE_INTERVAL_WORKING_DAYS,
            "notify_days": UNRESOLVED_NOTIFICATION_WORKING_DAYS,
            "final_days": FINAL_RESPONSE_WORKING_DAYS,
            "contact_name": contact_name,
            "fspo_name": FSPO_NAME,
            "fspo_address": FSPO_ADDRESS,
            "fspo_phone": FSPO_PHONE,
            "fspo_website": FSPO_WEBSITE,
        },
    )
    return repository.add_draft(
        complaint_id=complaint_id,
        message_type=MESSAGE_ACKNOWLEDGEMENT,
        recipient_type=RECIPIENT_COMPLAINANT,
        recipient_email=complainant_email,
        subject=subject,
        body=body,
        template_version=TEMPLATE_VERSIONS[MESSAGE_ACKNOWLEDGEMENT],
        status=MESSAGE_STATUS_DRAFT,
        created_at=clock.now(),
    )


def list_messages(complaint_id: int) -> list[CorrespondenceRecord]:
    """Return a complaint's messages, oldest first (read only)."""
    return repository.list_for_complaint(complaint_id)
