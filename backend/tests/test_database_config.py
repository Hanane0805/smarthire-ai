"""Tests for the shared, explicit database URL configuration."""

import logging
import os
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest
from alembic.config import Config
from pydantic import SecretStr
from sqlalchemy import URL, make_url
from sqlalchemy.exc import OperationalError, SQLAlchemyError

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app.config import (  # noqa: E402
    DatabaseConfigurationError,
    Settings,
    configure_alembic_url,
    resolve_database_url,
)
import app.database as database_module  # noqa: E402
import app.schema_diagnostic as diagnostic_module  # noqa: E402
from app.database import create_database_engine  # noqa: E402
from app.schema_diagnostic import _create_read_only_engine, _diagnose_url  # noqa: E402


def _settings(url: str | None) -> Settings:
    secret_url = SecretStr(url) if url is not None else None
    return Settings.model_construct(database_url=secret_url)


def _mock_postgresql_engines(monkeypatch):
    class MockEngine:
        def __init__(self, url):
            self.url = url
            self.dialect = SimpleNamespace(name=url.get_backend_name())

        def connect(self):
            raise OperationalError(
                "SELECT 1",
                {},
                OSError("Connection refused"),
            )

        def dispose(self):
            pass

    def fake_create_engine(url, **kwargs):
        assert kwargs["hide_parameters"] is True
        return MockEngine(url)

    monkeypatch.setattr(database_module, "create_engine", fake_create_engine)
    monkeypatch.setattr(diagnostic_module, "create_engine", fake_create_engine)


def _component_urls(settings: Settings):
    resolved = resolve_database_url(settings)
    application_engine = create_database_engine(resolved)
    alembic_config = Config()
    alembic_url = configure_alembic_url(alembic_config, settings)
    configured_alembic_url_value = alembic_config.get_main_option(
        "sqlalchemy.url"
    )
    assert configured_alembic_url_value is not None
    configured_alembic_url = make_url(configured_alembic_url_value)
    diagnostic_engine = _create_read_only_engine(resolved)
    return (
        resolved,
        application_engine,
        alembic_url,
        configured_alembic_url,
        diagnostic_engine,
    )


def test_explicit_sqlite_url_resolves_to_the_same_temporary_target(
    tmp_path: Path,
):
    database_path = tmp_path / "shared.sqlite"
    sqlite3.connect(database_path).close()
    configured_url = URL.create("sqlite", database=str(database_path))
    settings = _settings(configured_url.render_as_string(hide_password=False))

    (
        resolved,
        application_engine,
        alembic_url,
        configured_alembic_url,
        diagnostic_engine,
    ) = _component_urls(settings)
    try:
        assert resolved.database == str(database_path.resolve())
        assert application_engine.url == resolved
        assert alembic_url == resolved
        assert configured_alembic_url == resolved
        result = _diagnose_url(resolved)
        assert result.dialect == "sqlite"
        assert result.classification == "base_vierge"
        assert diagnostic_engine.dialect.name == "sqlite"
    finally:
        application_engine.dispose()
        diagnostic_engine.dispose()


def test_relative_sqlite_url_is_anchored_to_the_project_root():
    settings = _settings("sqlite:///local-test.sqlite")

    resolved = resolve_database_url(settings)

    assert resolved.database is not None
    assert Path(resolved.database).is_absolute()
    assert Path(resolved.database).name == "local-test.sqlite"


def test_explicit_postgresql_url_is_shared_without_connecting(monkeypatch):
    configured_url = URL.create(
        "postgresql",
        username="test_user",
        password="test%password",
        host="127.0.0.1",
        port=15432,
        database="test_db",
    )
    settings = _settings(configured_url.render_as_string(hide_password=False))
    _mock_postgresql_engines(monkeypatch)

    (
        resolved,
        application_engine,
        alembic_url,
        configured_alembic_url,
        diagnostic_engine,
    ) = _component_urls(settings)
    try:
        assert resolved.get_backend_name() == "postgresql"
        assert application_engine.url == resolved
        assert alembic_url == resolved
        assert configured_alembic_url == resolved
        assert diagnostic_engine.url == resolved
    finally:
        application_engine.dispose()
        diagnostic_engine.dispose()


def test_unavailable_postgresql_fails_without_sqlite_fallback(
    caplog,
    monkeypatch,
):
    password = "must-not-appear-in-logs"
    settings = _settings(
        f"postgresql://test_user:{password}@127.0.0.1:1/test_db"
        "?connect_timeout=1"
    )
    resolved = resolve_database_url(settings)
    _mock_postgresql_engines(monkeypatch)
    engine = create_database_engine(resolved)
    try:
        with caplog.at_level(logging.INFO):
            with pytest.raises(SQLAlchemyError) as error:
                engine.connect()
        assert engine.url.get_backend_name() == "postgresql"
        assert password not in str(error.value)
        assert password not in caplog.text
        assert "sqlite" not in str(error.value).lower()
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    ("configured_url", "expected_message"),
    [
        (None, "DATABASE_URL n'est pas défini"),
        ("", "DATABASE_URL est vide"),
        ("not-a-sqlalchemy-url", "n'est pas une URL SQLAlchemy valide"),
        (
            "mysql://test_user:private@localhost/test_db",
            "DATABASE_URL doit utiliser SQLite ou PostgreSQL",
        ),
        (
            "postgresql://test_user:private@localhost/",
            "doit préciser un hôte et une base",
        ),
    ],
)
def test_missing_or_invalid_url_fails_with_sanitized_message(
    configured_url: str | None,
    expected_message: str,
):
    settings = _settings(configured_url)

    with pytest.raises(DatabaseConfigurationError) as error:
        resolve_database_url(settings)

    assert expected_message in str(error.value)
    assert "private" not in str(error.value)
    assert "test_user" not in str(error.value)


def test_database_url_is_stored_as_a_secret_value():
    settings = _settings(
        "postgresql://test_user:masked-password@localhost/test_db"
    )

    assert isinstance(settings.database_url, SecretStr)
    assert "masked-password" not in repr(settings)
    assert "masked-password" not in str(settings.database_url)
