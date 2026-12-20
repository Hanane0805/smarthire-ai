"""Tests for the read-only SmartHire AI schema diagnostic."""

import sqlite3
from pathlib import Path

import pytest
import sqlalchemy as sa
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
)
from sqlalchemy.exc import OperationalError

from app.schema_diagnostic import (
    _SCHEMAS,
    _create_read_only_engine,
    diagnose_schema,
)


_SQL_TYPES = {
    "boolean": Boolean,
    "datetime": DateTime,
    "float": Float,
    "integer": Integer,
    "json": JSON,
    "text": Text,
    "varchar": String,
}


def _column_type(spec):
    type_class = _SQL_TYPES[spec.type_name]
    if spec.length is not None:
        return type_class(spec.length)
    return type_class()


def _create_schema(
    connection,
    profile: str,
    revision: str | None = None,
    *,
    only_tables: set[str] | None = None,
    extra_offer_column: bool = False,
    extra_offer_check: bool = False,
) -> None:
    schema = _SCHEMAS[profile]
    metadata = MetaData()
    tables = {}

    for table_name, spec in schema.items():
        if only_tables is not None and table_name not in only_tables:
            continue
        columns = [
            Column(
                name,
                _column_type(column_spec),
                nullable=column_spec.nullable,
                primary_key=name in spec.primary_key,
                server_default=(
                    sa.text(f"'{column_spec.server_default}'")
                    if column_spec.server_default is not None
                    else None
                ),
            )
            for name, column_spec in spec.columns.items()
        ]
        if table_name == "offres" and extra_offer_column:
            columns.append(Column("unexpected", String(40)))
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
            CheckConstraint(check) for check in spec.checks
        )
        if table_name == "offres" and extra_offer_check:
            constraints.append(CheckConstraint("id > 0", name="ck_extra_offer"))
        tables[table_name] = Table(
            table_name,
            metadata,
            *columns,
            *constraints,
        )

    for table_name, spec in schema.items():
        if table_name not in tables:
            continue
        for number, (columns, unique) in enumerate(spec.indexes):
            Index(
                f"ix_test_{table_name}_{number}",
                *(tables[table_name].c[column] for column in columns),
                unique=unique,
            )

    if revision is not None:
        Table(
            "alembic_version",
            metadata,
            Column("version_num", String(32), primary_key=True, nullable=False),
        )

    metadata.create_all(connection)

    if "utilisateurs" in tables:
        connection.execute(
            tables["utilisateurs"].insert().values(
                id=1,
                nom="Test",
                email="schema-test@example.com",
                mot_de_passe_hash="hash",
                role="candidat",
            )
        )
    if "offres" in tables:
        values = {
            "id": 31,
            "titre": "Offre témoin",
            "entreprise": "Entreprise",
            "texte_brut": "Descriptif témoin conservé pour le test.",
        }
        if profile in ("conforme_0002", "conforme_0003"):
            values.update(
                visibilite="partagee",
                proprietaire_id=None,
                provenance=None,
                source_url=None,
                archivee_le=None,
            )
        connection.execute(tables["offres"].insert().values(**values))
    if revision is not None:
        connection.execute(
            sa.text(
                "INSERT INTO alembic_version (version_num) VALUES (:revision)"
            ),
            {"revision": revision},
        )


def _snapshot(connection):
    inspector = sa.inspect(connection)
    tables = sorted(inspector.get_table_names())
    contents = {}
    for table_name in tables:
        quoted_name = connection.dialect.identifier_preparer.quote(table_name)
        contents[table_name] = connection.exec_driver_sql(
            f"SELECT * FROM {quoted_name}"
        ).fetchall()
    return tables, contents


def _diagnose_without_changes(connection):
    before = _snapshot(connection)
    result = diagnose_schema(connection)
    after = _snapshot(connection)
    assert after == before
    return result


def test_empty_database_is_classified_without_creating_tables():
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.connect() as connection:
        result = _diagnose_without_changes(connection)

    assert result.classification == "base_vierge"
    assert result.tables_present == []
    assert len(result.tables_missing) == 15


@pytest.mark.parametrize("revision", [None, "0001_initial"])
def test_pre_0002_schema_requires_a_matching_revision_for_alignment(
    revision: str | None,
):
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        _create_schema(connection, "historique_pre_0002", revision)
        result = _diagnose_without_changes(connection)

    assert result.classification == "historique_pre_0002"
    assert result.schema_profile == "historique_pre_0002"
    assert result.revision == revision
    if revision is None:
        assert result.revision_alignment == "revision_absente"
        assert not result.automatic_conclusion_allowed
    else:
        assert result.revision_alignment == "revision_alignee_0001"
        assert result.automatic_conclusion_allowed


def test_exact_0001_migration_state_is_recognized():
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        _create_schema(
            connection,
            "historique_pre_0002",
            "0001_initial",
            only_tables={"utilisateurs"},
        )
        result = _diagnose_without_changes(connection)

    assert result.classification == "intermediaire_0001"
    assert result.schema_profile == "migration_0001"
    assert result.revision_alignment == "revision_alignee_0001"
    assert result.tables_missing == sorted(set(_SCHEMAS["conforme_0003"]) - {"utilisateurs"})
    assert result.automatic_conclusion_allowed


def test_schema_matching_0002_is_recognized():
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        _create_schema(connection, "conforme_0002", "0002_offre_visibility")
        result = _diagnose_without_changes(connection)

    assert result.classification == "conforme_0002"
    assert result.schema_profile == "conforme_0002"
    assert result.revision == "0002_offre_visibility"
    assert result.automatic_conclusion_allowed


def test_schema_matching_0003_is_recognized():
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        _create_schema(connection, "conforme_0003", "0003_quiz_and_interview")
        result = _diagnose_without_changes(connection)

    assert result.classification == "conforme_0003"
    assert result.schema_profile == "conforme_0003"
    assert result.revision == "0003_quiz_and_interview"
    assert result.tables_missing == []
    assert result.automatic_conclusion_allowed


def test_incomplete_schema_is_reported_as_unknown():
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        _create_schema(
            connection,
            "historique_pre_0002",
            "0001_initial",
            only_tables={"utilisateurs", "offres"},
        )
        result = _diagnose_without_changes(connection)

    assert result.classification == "divergent_ou_inconnu"
    assert "analyses" in result.tables_missing
    assert not result.automatic_conclusion_allowed


def test_unknown_tables_are_not_misclassified_as_a_blank_database():
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE unrelated (id INTEGER PRIMARY KEY)")
        result = _diagnose_without_changes(connection)

    assert result.classification == "divergent_ou_inconnu"
    assert result.tables_unexpected == ["unrelated"]
    assert not result.automatic_conclusion_allowed


def test_malformed_alembic_version_table_is_ambiguous():
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE alembic_version (version_num VARCHAR(16) PRIMARY KEY)"
        )
        connection.exec_driver_sql(
            "INSERT INTO alembic_version (version_num) VALUES ('0002_offre_visibility')"
        )
        result = _diagnose_without_changes(connection)

    assert result.classification == "divergent_ou_inconnu"
    assert result.revision_alignment == "historique_ambigu"
    assert not result.automatic_conclusion_allowed


def test_unexpected_revision_table_constraint_is_ambiguous():
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE alembic_version ("
            "version_num VARCHAR(32) PRIMARY KEY, "
            "CHECK (length(version_num) > 0))"
        )
        connection.exec_driver_sql(
            "INSERT INTO alembic_version (version_num) VALUES ('0002_offre_visibility')"
        )
        result = _diagnose_without_changes(connection)

    assert result.classification == "divergent_ou_inconnu"
    assert result.revision_alignment == "historique_ambigu"
    assert not result.automatic_conclusion_allowed


@pytest.mark.parametrize(
    ("extra_column", "extra_check"),
    [(True, False), (False, True)],
)
def test_unexpected_offer_column_or_constraint_blocks_classification(
    extra_column: bool,
    extra_check: bool,
):
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        _create_schema(
            connection,
            "conforme_0002",
            "0002_offre_visibility",
            extra_offer_column=extra_column,
            extra_offer_check=extra_check,
        )
        result = _diagnose_without_changes(connection)

    assert result.classification == "divergent_ou_inconnu"
    assert not result.automatic_conclusion_allowed
    assert any("offres" in issue for issue in result.issues)


def test_sqlite_file_is_opened_read_only_and_missing_file_is_not_created(
    tmp_path: Path,
):
    database_path = tmp_path / "existing.sqlite"
    creator = sqlite3.connect(database_path)
    creator.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY)")
    creator.execute("INSERT INTO sample (id) VALUES (7)")
    creator.commit()
    creator.close()
    original_size = database_path.stat().st_size

    url = sa.engine.URL.create("sqlite", database=str(database_path))
    engine = _create_read_only_engine(url.render_as_string(hide_password=False))
    try:
        with engine.connect() as connection:
            with pytest.raises(OperationalError):
                connection.exec_driver_sql("CREATE TABLE forbidden (id INTEGER)")
            assert connection.exec_driver_sql(
                "SELECT id FROM sample"
            ).scalar_one() == 7
    finally:
        engine.dispose()
    assert database_path.stat().st_size == original_size

    missing_path = tmp_path / "must-not-be-created.sqlite"
    missing_url = sa.engine.URL.create("sqlite", database=str(missing_path))
    with pytest.raises(FileNotFoundError):
        _create_read_only_engine(
            missing_url.render_as_string(hide_password=False)
        )
    assert not missing_path.exists()
