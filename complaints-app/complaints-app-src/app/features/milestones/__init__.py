"""Milestones feature: deadlines of a complaint. Routes arrive in S5."""

from flask import Flask

from app.features.milestones import models  # noqa: F401  (puts the tables in the metadata)
from app.features.milestones.routes import bp


def register(app: Flask) -> None:
    """Register the (currently empty) milestones blueprint on the app."""
    app.register_blueprint(bp)
