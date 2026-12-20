"""Tests that normal API startup requires, but never creates, its schema."""

import asyncio
from pathlib import Path

import pytest
from sqlalchemy import Column, Integer, MetaData, String, Table, create_engine, inspect

import app.database as database_module
from app.database import Base
from app.main import app, lifespan, _verifier_schema_prepare


def test_normal_startup_rejects_missing_schema_without_seeding(monkeypatch):
    engine = create_engine("sqlite:///:memory:")
    monkeypatch.setattr(database_module, "engine", engine)

    def unexpected_session():
        pytest.fail("Startup must not seed data when the schema is missing.")

    monkeypatch.setattr(database_module, "SessionLocal", unexpected_session)

    async def start_api():
        with pytest.raises(RuntimeError, match="schéma.*absent ou incomplet"):
            async with lifespan(app):
                pass

    asyncio.run(start_api())

    assert inspect(engine).get_table_names() == []
    engine.dispose()


def test_missing_sqlite_file_is_not_created_by_schema_check(tmp_path: Path):
    database_path = tmp_path / "not-created.sqlite"
    engine = create_engine(f"sqlite:///{database_path.as_posix()}")

    with pytest.raises(RuntimeError, match="La base SQLite configurée n'existe pas"):
        _verifier_schema_prepare(engine, Base.metadata)

    assert not database_path.exists()
    engine.dispose()


def test_missing_required_column_blocks_startup_without_altering_schema():
    actual_metadata = MetaData()
    Table("utilisateurs", actual_metadata, Column("id", Integer, primary_key=True))
    expected_metadata = MetaData()
    Table(
        "utilisateurs",
        expected_metadata,
        Column("id", Integer, primary_key=True),
        Column("nom", String(150), nullable=False),
    )
    engine = create_engine("sqlite:///:memory:")
    actual_metadata.create_all(engine)

    with pytest.raises(
        RuntimeError,
        match="colonnes absentes dans utilisateurs.*nom",
    ):
        _verifier_schema_prepare(engine, expected_metadata)

    assert inspect(engine).get_table_names() == ["utilisateurs"]
    assert [
        column["name"] for column in inspect(engine).get_columns("utilisateurs")
    ] == ["id"]
    engine.dispose()


def test_normal_startup_entrypoints_do_not_call_create_all():
    project_root = Path(__file__).resolve().parents[2]
    main_source = (project_root / "backend" / "app" / "main.py").read_text(
        encoding="utf-8"
    )
    launcher_source = (project_root / "run_backend.py").read_text(
        encoding="utf-8"
    )
    fixtures_source = (project_root / "backend" / "tests" / "conftest.py").read_text(
        encoding="utf-8"
    )
    manual_init_source = (
        project_root / "backend" / "app" / "init_db.py"
    ).read_text(encoding="utf-8")

    assert "create_all(" not in main_source
    assert "create_all(" not in launcher_source
    assert "Base.metadata.create_all(bind=engine_test)" in fixtures_source
    assert "Base.metadata.create_all(bind=engine)" in manual_init_source
