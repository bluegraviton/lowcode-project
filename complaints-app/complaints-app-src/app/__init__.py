"""Complaints App application factory."""

import os
import secrets

from flask import Flask

from app import cli
from app.config import ENV_COOKIE_SECURE, ENV_SECRET_KEY, Config
from app.core.db import database_url, db
from app.features import auth, complaints, correspondence, health, milestones

# The single place features are registered. Adding a feature means one new
# folder under app/features plus one line here.
FEATURES = [
    health,
    auth,
    complaints,
    milestones,
    correspondence,
]

_TRUE_VALUES = ("1", "true", "yes")


def _secret_key(app: Flask) -> str:
    """Return the secret key from config or the environment (F-8).

    If none is set, use a random key for this process only. Never hard-coded.
    """
    key = app.config.get("SECRET_KEY") or os.environ.get(ENV_SECRET_KEY)
    if key:
        return key
    app.logger.warning(
        "SECRET_KEY is not set: using a random key; sessions reset on restart."
    )
    return secrets.token_hex(32)


def create_app(config_class: type = Config) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.config["SECRET_KEY"] = _secret_key(app)
    # R-SEC-01: off by default for local http; must be on when served over https.
    # Either the config class or the environment can turn it on; neither can turn
    # off a value the other set.
    app.config["SESSION_COOKIE_SECURE"] = bool(
        app.config.get("SESSION_COOKIE_SECURE")
        or os.environ.get(ENV_COOKIE_SECURE, "").lower() in _TRUE_VALUES
    )
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url()
    db.init_app(app)
    cli.register(app)
    for feature in FEATURES:
        feature.register(app)
    return app
