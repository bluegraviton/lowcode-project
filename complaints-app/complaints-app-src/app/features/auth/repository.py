"""Auth repository: the only place this feature touches the User table."""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from app.core.db import db
from app.features.auth.models import User


@dataclass(frozen=True)
class UserRecord:
    """One user. Field names follow Core Spec Section 7."""

    id: int
    name: str
    email: str
    password_hash: str
    role: str
    active: bool
    created_at: datetime


def _to_record(user: User) -> UserRecord:
    return UserRecord(
        id=user.id,
        name=user.name,
        email=user.email,
        password_hash=user.password_hash,
        role=user.role,
        active=user.active,
        created_at=user.created_at,
    )


def get_user(user_id: int) -> Optional[UserRecord]:
    """Return the user with this id, or None."""
    user = db.session.get(User, user_id)
    return _to_record(user) if user else None


def find_user_by_email(email: str) -> Optional[UserRecord]:
    """Return the user with this (already normalised) email, or None."""
    user = db.session.execute(
        db.select(User).where(User.email == email)
    ).scalar_one_or_none()
    return _to_record(user) if user else None


def add_user(
    name: str, email: str, password_hash: str, role: str, created_at: datetime
) -> UserRecord:
    """Add an active user to the session and return it. The caller commits."""
    user = User(
        name=name,
        email=email,
        password_hash=password_hash,
        role=role,
        active=True,
        created_at=created_at,
    )
    db.session.add(user)
    db.session.flush()
    return _to_record(user)
