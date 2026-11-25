"""Cross-cutting checks on the application factory and FEATURES list."""

from pathlib import Path

import logging

from app import FEATURES, create_app
from app.config import ENV_SECRET_KEY, Config, TestConfig

FEATURES_DIR = Path(__file__).resolve().parent.parent / "app" / "features"


def feature_name(module) -> str:
    return module.__name__.rsplit(".", 1)[-1]


def test_factory_registers_every_feature(app):
    for feature in FEATURES:
        assert feature_name(feature) in app.blueprints


def test_every_feature_folder_is_in_the_features_list():
    folders = {
        p.name
        for p in FEATURES_DIR.iterdir()
        if p.is_dir() and (p / "__init__.py").exists()
    }
    assert folders == {feature_name(f) for f in FEATURES}


def test_factory_uses_the_given_config():
    assert create_app(TestConfig).config["TESTING"] is True
    assert create_app(Config).config["TESTING"] is False


def test_factory_returns_independent_apps():
    assert create_app(TestConfig) is not create_app(TestConfig)


def test_random_secret_key_is_used_with_a_warning_when_none_is_set(monkeypatch, caplog):
    monkeypatch.delenv(ENV_SECRET_KEY, raising=False)
    with caplog.at_level(logging.WARNING):
        first = create_app(Config).config["SECRET_KEY"]
        second = create_app(Config).config["SECRET_KEY"]
    assert len(first) >= 32 and first != second
    assert "SECRET_KEY is not set" in caplog.text
    assert first not in caplog.text  # F-8: the key is never logged


def test_secret_key_from_the_environment_is_used_without_a_warning(monkeypatch, caplog):
    monkeypatch.setenv(ENV_SECRET_KEY, "key-from-the-environment")
    with caplog.at_level(logging.WARNING):
        app = create_app(Config)
    assert app.config["SECRET_KEY"] == "key-from-the-environment"
    assert "SECRET_KEY is not set" not in caplog.text


def test_no_secret_key_is_hard_coded_in_the_default_config():
    assert not hasattr(Config, "SECRET_KEY")
