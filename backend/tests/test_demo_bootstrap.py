"""Tests for the explicit, isolated demonstration database bootstrap."""

import sqlite3
import secrets
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

from app.demo_bootstrap import prepare_demo_database
from app.core.security import verify_password
from app.nlp.referentiel import REFERENTIEL_INITIAL


def test_bootstrap_builds_and_seeds_a_new_sqlite_demo_database(tmp_path: Path):
    database_path = tmp_path / "smarthire_demo.db"
    password = secrets.token_urlsafe(18)

    result = prepare_demo_database(
        database_path,
        admin_email="demo-admin@example.test",
        admin_password=password,
    )

    assert result.classification == "conforme_0003"
    assert result.revision == "0003_quiz_and_interview"
    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    try:
        with engine.connect() as connection:
            assert connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one() == "0003_quiz_and_interview"
            assert connection.execute(
                text("SELECT COUNT(*) FROM competences")
            ).scalar_one() == len(REFERENTIEL_INITIAL)
            admin = connection.execute(
                text(
                    "SELECT email, mot_de_passe_hash, role FROM utilisateurs "
                    "WHERE email = :email"
                ),
                {"email": "demo-admin@example.test"},
            ).one()
            assert admin.email == "demo-admin@example.test"
            assert admin.mot_de_passe_hash != password
            assert verify_password(password, admin.mot_de_passe_hash)
            assert admin.role == "administrateur"
    finally:
        engine.dispose()


def test_existing_demo_database_is_refused_without_modification(tmp_path: Path):
    database_path = tmp_path / "smarthire_demo.db"
    creator = sqlite3.connect(database_path)
    creator.execute("CREATE TABLE sentinel (value TEXT)")
    creator.execute("INSERT INTO sentinel VALUES ('keep')")
    creator.commit()
    creator.close()
    original_bytes = database_path.read_bytes()

    with pytest.raises(FileExistsError, match="existe déjà"):
        prepare_demo_database(
            database_path,
            admin_email="demo-admin@example.test",
            admin_password=secrets.token_urlsafe(18),
        )

    assert database_path.read_bytes() == original_bytes


def test_invalid_admin_password_is_refused_before_database_creation(
    tmp_path: Path,
):
    database_path = tmp_path / "smarthire_demo.db"

    with pytest.raises(ValueError, match="au moins 12 caractères"):
        prepare_demo_database(
            database_path,
            admin_email="demo-admin@example.test",
            admin_password="short",
        )

    assert not database_path.exists()
