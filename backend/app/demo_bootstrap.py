"""Fail-closed bootstrap for a new, isolated SQLite demonstration database."""

from __future__ import annotations

import asyncio
import getpass
import os
import subprocess
import sys
from pathlib import Path
from typing import Iterable

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKeyConstraint,
    Index,
    Integer,
    JSON,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    inspect,
)
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError


_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _PROJECT_ROOT / "backend"
DEMO_DATABASE_PATH = _PROJECT_ROOT / "smarthire_demo.db"
_APPROVED_PASSWORD_LENGTH = 12


def _resolve_demo_url(database_path: Path) -> URL:
    from pydantic import SecretStr

    from app.config import Settings, resolve_database_url

    candidate = URL.create("sqlite", database=str(database_path))
    settings = Settings.model_construct(
        database_url=SecretStr(candidate.render_as_string(hide_password=False))
    )
    resolved = resolve_database_url(settings)
    if (
        resolved.get_backend_name() != "sqlite"
        or Path(resolved.database or "").resolve() != database_path
    ):
        raise ValueError("La cible de démonstration SQLite n'est pas valide.")
    return resolved


def _build_reconstruction_tables():
    from app.schema_diagnostic import _PRE_0002

    type_factories = {
        "boolean": Boolean,
        "datetime": DateTime,
        "float": Float,
        "integer": Integer,
        "json": JSON,
        "text": Text,
        "varchar": String,
    }
    metadata = MetaData()
    tables: dict[str, Table] = {}

    for table_name, spec in _PRE_0002.items():
        columns = []
        for column_name, column_spec in spec.columns.items():
            column_type = type_factories[column_spec.type_name]
            if column_spec.length is not None:
                column_type = column_type(column_spec.length)
            server_default = (
                f"'{column_spec.server_default}'"
                if column_spec.server_default is not None
                else None
            )
            columns.append(
                Column(
                    column_name,
                    column_type,
                    nullable=column_spec.nullable,
                    primary_key=column_name in spec.primary_key,
                    server_default=server_default,
                )
            )

        constraints = [
            ForeignKeyConstraint(
                foreign_key.columns,
                [
                    f"{foreign_key.referred_table}.{column}"
                    for column in foreign_key.referred_columns
                ],
                ondelete=foreign_key.ondelete,
            )
            for foreign_key in spec.foreign_keys
        ]
        constraints.extend(
            CheckConstraint(check, name=f"bootstrap_{table_name}_check_{number}")
            for number, check in enumerate(spec.checks)
        )
        tables[table_name] = Table(
            table_name,
            metadata,
            *columns,
            *constraints,
        )

    for table_name, spec in _PRE_0002.items():
        table = tables[table_name]
        for number, (column_names, unique) in enumerate(spec.indexes):
            Index(
                f"bootstrap_{table_name}_{number}",
                *(table.c[column_name] for column_name in column_names),
                unique=unique,
            )
    return metadata


def _make_engine(database_url: URL):
    return create_engine(
        database_url,
        connect_args={"check_same_thread": False},
        hide_parameters=True,
    )


def _assert_stage(
    result,
    *,
    classification: str,
    revision: str | None,
    alignment: str,
) -> None:
    if (
        result.classification != classification
        or result.revision != revision
        or result.revision_alignment != alignment
        or not result.automatic_conclusion_allowed
    ):
        raise RuntimeError(
            "Le schéma SQLite ne correspond pas à l'étape attendue "
            f"({classification}, {revision}); bootstrap interrompu."
        )


def _assert_application_tables_empty(connection, application_tables: Iterable[str]):
    inspector = inspect(connection)
    preparer = connection.dialect.identifier_preparer
    for table_name in sorted(
        set(application_tables) & set(inspector.get_table_names())
    ):
        quoted_name = preparer.quote(table_name)
        row_count = connection.exec_driver_sql(
            f"SELECT COUNT(*) FROM {quoted_name}"
        ).scalar_one()
        if row_count:
            raise RuntimeError(
                "Des données inattendues sont présentes dans une table "
                f"applicative ({table_name}); bootstrap interrompu."
            )


def _run_process(
    command: list[str],
    *,
    environment: dict[str, str],
    label: str,
    sensitive_values: Iterable[str] = (),
) -> None:
    try:
        result = subprocess.run(
            command,
            cwd=_BACKEND_DIR,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        raise RuntimeError(
            f"{label} impossible ({type(exc).__name__})."
        ) from None

    if result.returncode == 0:
        return

    output_lines = (result.stderr or result.stdout).strip().splitlines()
    detail = " ".join(output_lines[-3:]) if output_lines else "aucun détail fourni"
    for secret in sensitive_values:
        if secret:
            detail = detail.replace(secret, "[masqué]")
    raise RuntimeError(
        f"{label} a échoué (code {result.returncode}) : {detail}"
    )


def _run_alembic_upgrade(database_url: URL, revision: str) -> None:
    environment = os.environ.copy()
    environment.pop("ADMIN_EMAIL", None)
    environment.pop("ADMIN_PASSWORD", None)
    environment["DATABASE_URL"] = database_url.render_as_string(
        hide_password=False
    )
    _run_process(
        [sys.executable, "-m", "alembic", "upgrade", revision],
        environment=environment,
        label=f"Migration Alembic vers {revision}",
    )


def _initialize_configured_demo_data() -> None:
    from app.config import resolve_database_url
    from app.schema_diagnostic import diagnose_schema

    database_url = resolve_database_url()
    if (
        database_url.get_backend_name() != "sqlite"
        or Path(database_url.database or "").resolve() != DEMO_DATABASE_PATH
        or not DEMO_DATABASE_PATH.is_file()
    ):
        raise RuntimeError(
            "L'initialisation des données est réservée au fichier "
            "smarthire_demo.db existant à la racine du projet."
        )

    engine = _make_engine(database_url)
    try:
        with engine.connect() as connection:
            result = diagnose_schema(connection)
        _assert_stage(
            result,
            classification="conforme_0003",
            revision="0003_quiz_and_interview",
            alignment="revision_alignee_0003",
        )
    finally:
        engine.dispose()

    admin_email = os.getenv("ADMIN_EMAIL", "")
    admin_password = os.getenv("ADMIN_PASSWORD", "")
    if not admin_email or not admin_password:
        raise RuntimeError(
            "ADMIN_EMAIL et ADMIN_PASSWORD doivent être fournis pour "
            "l'initialisation de la base de démonstration."
        )
    _initialize_demo_data(database_url, admin_email, admin_password)


def _initialize_demo_data(
    database_url: URL,
    admin_email: str,
    admin_password: str,
) -> None:
    import importlib

    from pydantic import SecretStr
    from sqlalchemy.orm import sessionmaker

    environment_keys = ("DATABASE_URL", "ADMIN_EMAIL", "ADMIN_PASSWORD")
    previous_environment = {
        key: os.environ.get(key)
        for key in environment_keys
    }
    os.environ["DATABASE_URL"] = database_url.render_as_string(
        hide_password=False
    )
    os.environ["ADMIN_EMAIL"] = admin_email
    os.environ["ADMIN_PASSWORD"] = admin_password

    config_module = importlib.import_module("app.config")
    original_config_settings = config_module.settings
    config_module.get_settings.cache_clear()
    demo_settings = config_module.get_settings()
    config_module.settings = demo_settings
    database_module = None
    main_module = None
    original_engine = None
    original_session_local = None
    original_main_settings = None
    engine = _make_engine(database_url)
    try:
        database_module = importlib.import_module("app.database")
        main_module = importlib.import_module("app.main")
        original_engine = database_module.engine
        original_session_local = database_module.SessionLocal
        original_main_settings = main_module.settings
        database_module.engine = engine
        database_module.SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=engine,
        )
        main_module.settings = demo_settings

        async def run_lifespan() -> None:
            async with main_module.app.router.lifespan_context(main_module.app):
                pass

        asyncio.run(run_lifespan())
    finally:
        if database_module is not None:
            if original_engine is not None:
                database_module.engine = original_engine
            if original_session_local is not None:
                database_module.SessionLocal = original_session_local
        if main_module is not None and original_main_settings is not None:
            main_module.settings = original_main_settings
        config_module.settings = original_config_settings
        for key, value in previous_environment.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        config_module.get_settings.cache_clear()
        engine.dispose()


def _validate_admin_credentials(email: str, password: str) -> None:
    if not email.strip():
        raise ValueError("ADMIN_EMAIL ne peut pas être vide.")
    if len(password) < _APPROVED_PASSWORD_LENGTH:
        raise ValueError(
            "Le mot de passe administrateur de démonstration doit contenir "
            f"au moins {_APPROVED_PASSWORD_LENGTH} caractères."
        )


def prepare_demo_database(
    database_path: Path,
    *,
    admin_email: str,
    admin_password: str,
):
    """Create and seed a new demo DB; never adopt, reset, or overwrite a file."""
    requested_path = Path(database_path).absolute()
    if os.path.lexists(requested_path):
        raise FileExistsError(
            "La base cible existe déjà; aucun fichier ni aucune donnée "
            "n'a été modifié."
        )
    _validate_admin_credentials(admin_email, admin_password)

    target_path = requested_path.resolve()
    if not target_path.parent.is_dir():
        raise FileNotFoundError("Le dossier de la base de démonstration est absent.")
    database_url = _resolve_demo_url(target_path)

    try:
        descriptor = os.open(
            target_path,
            os.O_CREAT | os.O_EXCL | os.O_WRONLY,
            0o600,
        )
    except FileExistsError:
        raise FileExistsError(
            "La base cible vient d'être créée par un autre processus; "
            "aucune donnée n'a été modifiée."
        ) from None
    os.close(descriptor)

    from app.schema_diagnostic import diagnose_schema

    engine = _make_engine(database_url)
    try:
        with engine.connect() as connection:
            empty_result = diagnose_schema(connection)
        _assert_stage(
            empty_result,
            classification="base_vierge",
            revision=None,
            alignment="sans_historique",
        )
    finally:
        engine.dispose()

    _run_alembic_upgrade(database_url, "0001_initial")

    from app.schema_diagnostic import _PRE_0002

    engine = _make_engine(database_url)
    try:
        with engine.begin() as connection:
            initial_result = diagnose_schema(connection)
            _assert_stage(
                initial_result,
                classification="intermediaire_0001",
                revision="0001_initial",
                alignment="revision_alignee_0001",
            )
            _assert_application_tables_empty(connection, _PRE_0002)

            reconstruction = _build_reconstruction_tables()
            for table in reconstruction.sorted_tables:
                if table.name != "utilisateurs":
                    table.create(connection, checkfirst=False)

            intermediate_result = diagnose_schema(connection)
            _assert_stage(
                intermediate_result,
                classification="historique_pre_0002",
                revision="0001_initial",
                alignment="revision_alignee_0001",
            )
            _assert_application_tables_empty(connection, _PRE_0002)
    finally:
        engine.dispose()

    _run_alembic_upgrade(database_url, "0002_offre_visibility")

    engine = _make_engine(database_url)
    try:
        with engine.connect() as connection:
            final_result = diagnose_schema(connection)
            _assert_stage(
                final_result,
                classification="conforme_0002",
                revision="0002_offre_visibility",
                alignment="revision_alignee_0002",
            )
            _assert_application_tables_empty(connection, _PRE_0002)
    finally:
        engine.dispose()

    _run_alembic_upgrade(database_url, "0003_quiz_and_interview")

    engine = _make_engine(database_url)
    try:
        with engine.connect() as connection:
            final_result = diagnose_schema(connection)
            _assert_stage(
                final_result,
                classification="conforme_0003",
                revision="0003_quiz_and_interview",
                alignment="revision_alignee_0003",
            )
            _assert_application_tables_empty(connection, _PRE_0002)
    finally:
        engine.dispose()

    _initialize_demo_data(database_url, admin_email, admin_password)

    engine = _make_engine(database_url)
    try:
        with engine.connect() as connection:
            result = diagnose_schema(connection)
            _assert_stage(
                result,
                classification="conforme_0003",
                revision="0003_quiz_and_interview",
                alignment="revision_alignee_0003",
            )
    finally:
        engine.dispose()
    return result


def _prompt_admin_credentials() -> tuple[str, str]:
    email = os.getenv("ADMIN_EMAIL") or input(
        "Adresse e-mail de l'administrateur démo : "
    ).strip()
    password = os.getenv("ADMIN_PASSWORD")
    if not password:
        password = getpass.getpass(
            "Mot de passe administrateur (12 caractères minimum) : "
        )
        confirmation = getpass.getpass("Confirmez le mot de passe : ")
        if password != confirmation:
            raise ValueError("Les mots de passe saisis ne correspondent pas.")
    _validate_admin_credentials(email, password)
    return email, password


def main() -> int:
    if sys.argv[1:] == ["--initialize-data"]:
        try:
            _initialize_configured_demo_data()
        except (RuntimeError, ValueError, SQLAlchemyError) as exc:
            print(
                f"Initialisation refusée/échouée ({type(exc).__name__}) : {exc}",
                file=sys.stderr,
            )
            return 2
        return 0

    if sys.argv[1:]:
        print("Usage : python prepare_demo.py", file=sys.stderr)
        return 2
    if os.path.lexists(DEMO_DATABASE_PATH):
        print(
            "Préparation refusée : smarthire_demo.db existe déjà. "
            "Aucun fichier ni aucune donnée n'a été modifié.",
            file=sys.stderr,
        )
        return 2

    try:
        admin_email, admin_password = _prompt_admin_credentials()
        result = prepare_demo_database(
            DEMO_DATABASE_PATH,
            admin_email=admin_email,
            admin_password=admin_password,
        )
    except (
        FileExistsError,
        FileNotFoundError,
        OSError,
        RuntimeError,
        ValueError,
        SQLAlchemyError,
    ) as exc:
        print(
            f"Préparation démo interrompue ({type(exc).__name__}) : {exc}\n"
            "La cible n'a jamais été réinitialisée ni supprimée; "
            "inspectez-la avant toute nouvelle action.",
            file=sys.stderr,
        )
        return 2

    print(
        "Base de démonstration créée et validée : "
        f"{DEMO_DATABASE_PATH.name} ({result.revision})."
    )
    print(
        "Les compétences et le compte administrateur ont été initialisés "
        "après validation du schéma."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
