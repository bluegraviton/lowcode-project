"""The intake form (R-SEC-01: CSRF on, server-side validation).

The form checks the input for the user's convenience; create_complaint checks
it all again and is the authority (SC-03).
"""

from flask_wtf import FlaskForm
from wtforms import DateField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.fields import EmailField, SelectChoice
from wtforms.validators import InputRequired, Length, Optional

from app.config import (
    CATEGORY_LABELS,
    CHANNEL_LABELS,
    DESCRIPTION_MAX_LENGTH,
    EMAIL_MAX_LENGTH,
    NAME_MAX_LENGTH,
    PHONE_MAX_LENGTH,
    PRODUCT_LABELS,
    RECEIPT_NOTE_MAX_LENGTH,
)


def _choices(labels: dict[str, str]) -> list[SelectChoice]:
    """A leading "Choose" option, then one choice per config label."""
    return [SelectChoice("", "Choose\u2026"), *(SelectChoice(v, t) for v, t in labels.items())]


class ComplaintForm(FlaskForm):
    """Log a complaint. Labels and choices come from config.py."""

    complainant_name = StringField(
        "Complainant name",
        validators=[InputRequired("Enter the complainant's name."), Length(max=NAME_MAX_LENGTH)],
    )
    complainant_email = EmailField(
        "Complainant email",
        validators=[InputRequired("Enter the complainant's email."), Length(max=EMAIL_MAX_LENGTH)],
    )
    complainant_phone = StringField(
        "Complainant phone", validators=[Optional(), Length(max=PHONE_MAX_LENGTH)]
    )
    received_date = DateField(
        "Date received",
        format="%Y-%m-%d",
        validators=[InputRequired("Enter the date the complaint was received.")],
    )
    received_channel = SelectField(
        "How it was received",
        choices=_choices(CHANNEL_LABELS),
        validators=[InputRequired("Choose how the complaint was received.")],
    )
    product = SelectField(
        "Product",
        choices=_choices(PRODUCT_LABELS),
        validators=[InputRequired("Choose the product.")],
    )
    category = SelectField(
        "Category",
        choices=_choices(CATEGORY_LABELS),
        validators=[InputRequired("Choose the category.")],
    )
    description = TextAreaField(
        "Description of the complaint",
        validators=[InputRequired("Describe the complaint."), Length(max=DESCRIPTION_MAX_LENGTH)],
    )
    receipt_note = TextAreaField(
        "Receipt note", validators=[Optional(), Length(max=RECEIPT_NOTE_MAX_LENGTH)]
    )
    submit = SubmitField("Log complaint")
