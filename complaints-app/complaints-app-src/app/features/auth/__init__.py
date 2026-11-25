"""Auth feature: login, logout, session security, provisioning and role checks."""

from flask import Flask

from app.features.auth.routes import bp
from app.features.auth.session import csrf, login_manager


def register(app: Flask) -> None:
    """Register CSRF protection, the session loader and the auth blueprint."""
    csrf.init_app(app)
    login_manager.init_app(app)
    app.register_blueprint(bp)
