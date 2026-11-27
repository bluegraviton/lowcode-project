"""Flask-Login and CSRF wiring: the session user and the user loader (R-SEC-01)."""

from typing import Optional

from flask_login import LoginManager, UserMixin
from flask_wtf import CSRFProtect

from app.config import ROLE_LABELS
from app.features.auth import services
from app.features.auth.repository import UserRecord

csrf = CSRFProtect()  # R-SEC-01: CSRF on every POST
login_manager = LoginManager()
# "strong" only signs a user out on a changed IP or browser if the session is NOT
# permanent, so sessions here are never marked permanent (see routes.require_login).
login_manager.session_protection = "strong"

LAST_SEEN_KEY = "last_seen"  # session key: time of the last request, in epoch seconds


class SessionUser(UserMixin):
    """The signed-in user as Flask-Login sees them. Holds no password data."""

    def __init__(self, record: UserRecord) -> None:
        self.id = record.id
        self.name = record.name
        self.role = record.role
        self._active = record.active

    @property
    def is_active(self) -> bool:
        return self._active

    @property
    def role_label(self) -> str:
        return ROLE_LABELS[self.role]


@login_manager.user_loader
def load_user(user_id: str) -> Optional[SessionUser]:
    """Return the session user, or None for a missing or inactive user."""
    record = services.get_active_user(int(user_id))
    return SessionUser(record) if record else None
