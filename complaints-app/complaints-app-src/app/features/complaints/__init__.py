"""Complaints feature: the scoped list, intake form, case page and the seed command."""

from flask import Flask
from flask_login import current_user

from app.features.complaints import models  # noqa: F401  (puts the tables in the metadata)
from app.features.complaints import services
from app.features.complaints.routes import bp


def register(app: Flask) -> None:
    """Register the complaints blueprint and the navigation flag for templates."""
    app.register_blueprint(bp)

    @app.context_processor
    def navigation_flags() -> dict:
        # The service decides, so templates never test a role string.
        return {"can_create_complaints": services.can_create_complaints(current_user)}
