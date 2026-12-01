"""Routes for the complaints feature. Routes only validate, delegate and render (D-1, D-11)."""

from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import current_user

from app.core import clock
from app.core.errors import CaseNotFound, ValidationFailed
from app.features.complaints import services
from app.features.complaints.forms import ComplaintForm
from app.features.complaints.services import ComplaintData

bp = Blueprint("complaints", __name__, template_folder="templates")


@bp.get("/")
def index():
    """Show the complaints the signed-in user may see (SC-07)."""
    return render_template(
        "complaints/index.html", rows=services.list_complaint_rows(current_user)
    )


def _render_form(form: ComplaintForm, problems: list[str], status: int):
    """Render the intake form with its error summary. The date input stops at today (SC-03)."""
    form.received_date.render_kw = {"max": clock.local_today().isoformat()}
    return render_template("complaints/new.html", form=form, problems=problems), status


@bp.get("/complaints/new")
def new():
    """Show the intake form. Handlers only; a reviewer is refused and audited (D-2)."""
    services.require_can_create(current_user)
    return _render_form(ComplaintForm(), [], 200)


@bp.post("/complaints")
def create():
    """Log a complaint (A-2). Invalid input re-renders the form with 400; success is a 303."""
    services.require_can_create(current_user)
    form = ComplaintForm()
    if not form.validate_on_submit():
        return _render_form(form, [], 400)
    data = ComplaintData(
        complainant_name=form.complainant_name.data,
        complainant_email=form.complainant_email.data,
        complainant_phone=form.complainant_phone.data,
        received_date=form.received_date.data,
        received_channel=form.received_channel.data,
        product=form.product.data,
        category=form.category.data,
        description=form.description.data,
        receipt_note=form.receipt_note.data,
    )
    try:
        complaint = services.create_complaint(current_user, data)
    except ValidationFailed as error:
        return _render_form(form, error.problems, 400)
    flash(f"Complaint {complaint.reference} has been logged.")
    return redirect(url_for("complaints.case", complaint_id=complaint.id), code=303)


@bp.get("/complaints/<int:complaint_id>")
def case(complaint_id: int):
    """Show one case: details, deadlines and the acknowledgement draft (SC-07)."""
    return render_template(
        "complaints/case.html", case=services.get_case(current_user, complaint_id)
    )


@bp.app_errorhandler(CaseNotFound)
def not_found(error: CaseNotFound):
    """Map a missing case to a 404 page."""
    return render_template("complaints/not_found.html"), 404
