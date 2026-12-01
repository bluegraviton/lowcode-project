"""Correspondence feature: outgoing messages. Routes arrive in S4."""

from flask import Flask

from app.features.correspondence import models  # noqa: F401  (puts the tables in the metadata)

from app.features.correspondence.routes import bp


def register(app: Flask) -> None:
    """Register the (currently empty) correspondence blueprint on the app."""
    app.register_blueprint(bp)
