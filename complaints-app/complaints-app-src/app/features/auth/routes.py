"""Routes for the auth feature: login, logout and default-deny (R-SEC-01)."""

from urllib.parse import urlsplit

from flask import Blueprint, redirect, render_template, request, session, url_for
from flask_login import current_user, login_user, logout_user
from flask_wtf import FlaskForm
from wtforms import PasswordField, SubmitField
from wtforms.fields import EmailField
from wtforms.validators import DataRequired, Length

from app.config import (
    EMAIL_MAX_LENGTH,
    IDLE_TIMEOUT_MINUTES,
    LOGIN_FAILED_MESSAGE,
    PUBLIC_ENDPOINTS,
)
from app.core import clock
from app.core.errors import AuthenticationFailed, PermissionDenied
from app.features.auth import services
from app.features.auth.session import LAST_SEEN_KEY, SessionUser

bp = Blueprint("auth", __name__, template_folder="templates")


class LoginForm(FlaskForm):
    """Login form. Server-side validation of the input (R-SEC-01)."""

    email = EmailField("Email", validators=[DataRequired(), Length(max=EMAIL_MAX_LENGTH)])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Log in")


def _safe_next(target: str | None) -> str:
    """Return target only if it is a same-site relative path (no open redirect)."""
    if target and target.isprintable() and "\\" not in target:
        parts = urlsplit(target)
        if target.startswith("/") and not target.startswith("//") and not parts.netloc:
            return target
    return url_for("complaints.index")


def _end_idle_session() -> None:
    """Sign the user out if idle too long, otherwise record this request (R-SEC-01).

    Idle expiry is checked here, not by cookie lifetime, so the session can stay
    non-permanent and Flask-Login's strong protection keeps working. A session
    with no last-seen time is treated as expired.
    """
    now = clock.now().timestamp()
    last_seen = session.get(LAST_SEEN_KEY)
    if last_seen is None or now - last_seen > IDLE_TIMEOUT_MINUTES * 60:
        logout_user()
    else:
        session[LAST_SEEN_KEY] = now


@bp.before_app_request
def require_login():
    """Default-deny: anonymous requests go to login unless the endpoint is public."""
    if current_user.is_authenticated:
        _end_idle_session()
    if (
        request.endpoint is None
        or request.endpoint in PUBLIC_ENDPOINTS
        or current_user.is_authenticated
    ):
        return None
    target = request.full_path.rstrip("?") if request.method == "GET" else None
    return redirect(url_for("auth.login", next=target))


@bp.route("/login", methods=["GET", "POST"])
def login():
    """Show the login form and sign the user in (F-1, R-SEC-01)."""
    form = LoginForm()
    error = None
    if form.validate_on_submit():
        try:
            record = services.authenticate(form.email.data, form.password.data)
        except AuthenticationFailed:
            error = LOGIN_FAILED_MESSAGE
        else:
            login_user(SessionUser(record))
            session[LAST_SEEN_KEY] = clock.now().timestamp()
            return redirect(_safe_next(request.args.get("next")))
    status = 401 if error else 200
    return render_template("auth/login.html", form=form, error=error), status


@bp.post("/logout")
def logout():
    """Sign the user out. POST only, with a CSRF token (R-SEC-01)."""
    logout_user()
    return redirect(url_for("auth.login"))


@bp.app_errorhandler(PermissionDenied)
def forbidden(error: PermissionDenied):
    """Map a denial to the 403 page. The service already audited it (R-SEC-02)."""
    return render_template("auth/forbidden.html"), 403
