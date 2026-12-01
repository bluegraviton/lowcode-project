"""Auth service: authentication, provisioning and role checks (R-SEC-01, R-SEC-02)."""

import re
import secrets
from typing import Optional, Protocol

from werkzeug.security import check_password_hash, generate_password_hash

from app.config import (
    ACTION_LOGIN_FAILED,
    ACTION_PERMISSION_DENIED,
    ACTION_USER_PROVISIONED,
    LOGIN_FAIL_BAD_PASSWORD,
    LOGIN_FAIL_INACTIVE,
    LOGIN_FAIL_UNKNOWN_EMAIL,
    EMAIL_MAX_LENGTH,
    PASSWORD_MIN_LENGTH,
    ROLES,
)
from app.core import clock
from app.core.audit import services as audit
from app.core.db import transaction
from app.core.errors import AuthenticationFailed, PermissionDenied, ValidationFailed
from app.features.auth import repository
from app.features.auth.repository import UserRecord

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Checked when the email is unknown, so an unknown email and a wrong password
# take about the same time (R-SEC-01: no account enumeration).
_DUMMY_HASH = generate_password_hash(secrets.token_hex(16))


class Actor(Protocol):
    """Anything with an id and a role, such as the signed-in user."""

    id: int
    role: str


def normalise_email(email: str) -> str:
    """Return the email trimmed and in lower case."""
    return email.strip().lower()


def authenticate(email: str, password: str) -> UserRecord:
    """Return the user if the credentials are valid (R-SEC-01).

    A failure is audited and committed first, then AuthenticationFailed is
    raised without saying why.
    """
    with transaction():
        user = repository.find_user_by_email(normalise_email(email))
        if user is None:
            check_password_hash(_DUMMY_HASH, password)
            reason = LOGIN_FAIL_UNKNOWN_EMAIL
        elif not check_password_hash(user.password_hash, password):
            reason = LOGIN_FAIL_BAD_PASSWORD
        elif not user.active:
            reason = LOGIN_FAIL_INACTIVE
        else:
            return user
        audit.record_event(
            ACTION_LOGIN_FAILED,
            user.id if user else None,
            None,
            {"reason": reason},
        )
    raise AuthenticationFailed()


def find_user_by_email(email: str) -> Optional[UserRecord]:
    """Return the user with this email (trimmed, lower case), or None."""
    return repository.find_user_by_email(normalise_email(email))


def get_user(user_id: int) -> Optional[UserRecord]:
    """Return the user with this id, active or not, or None."""
    return repository.get_user(user_id)


def get_active_user(user_id: int) -> Optional[UserRecord]:
    """Return the user if they exist and are active, else None (session loader)."""
    user = repository.get_user(user_id)
    return user if user and user.active else None


def provision_user(name: str, email: str, role: str, password: str) -> UserRecord:
    """Create a user from the operator CLI and audit it (F-7, R-SEC-01)."""
    name = name.strip()
    email = normalise_email(email)
    if not name:
        raise ValidationFailed("Name must not be blank.")
    if len(email) > EMAIL_MAX_LENGTH or not _EMAIL_PATTERN.match(email):
        raise ValidationFailed("Email address is not valid.")
    if role not in ROLES:
        raise ValidationFailed(f"Role must be one of: {', '.join(ROLES)}.")
    if len(password) < PASSWORD_MIN_LENGTH:
        raise ValidationFailed(
            f"Password must be at least {PASSWORD_MIN_LENGTH} characters."
        )
    if not password.strip():
        raise ValidationFailed("Password must not be only spaces.")
    with transaction():
        if repository.find_user_by_email(email):
            raise ValidationFailed("A user with that email already exists.")
        user = repository.add_user(
            name, email, generate_password_hash(password), role, clock.now()
        )
        audit.record_event(
            ACTION_USER_PROVISIONED, None, None, {"user_id": user.id, "role": role}
        )
    return user


def require_role(actor: Actor, *roles: str) -> None:
    """Allow the action only for the given roles (R-SEC-02).

    A denial is audited and committed first, then PermissionDenied is raised.
    """
    if actor.role in roles:
        return
    with transaction():
        audit.record_event(
            ACTION_PERMISSION_DENIED,
            actor.id,
            None,
            {"required_roles": list(roles), "actor_role": actor.role},
        )
    raise PermissionDenied()
