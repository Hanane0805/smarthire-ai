"""Read-only inspection of known SmartHire AI database schemas."""

from __future__ import annotations

import re
import sqlite3
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Connection, URL, make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool
from sqlalchemy.sql import sqltypes

from app.config import DatabaseConfigurationError, resolve_database_url


REVISION_PRE_0002 = "0001_initial"
REVISION_0002 = "0002_offre_visibility"
REVISION_0003 = "0003_quiz_and_interview"


@dataclass(frozen=True)
class ColumnSpec:
    type_name: str
    nullable: bool
    length: int | None = None
    server_default: str | None = None


@dataclass(frozen=True)
class ForeignKeySpec:
    columns: tuple[str, ...]
    referred_table: str
    referred_columns: tuple[str, ...]
    ondelete: str | None = None


@dataclass(frozen=True)
class TableSpec:
    columns: Mapping[str, ColumnSpec]
    primary_key: tuple[str, ...]
    indexes: tuple[tuple[tuple[str, ...], bool], ...] = ()
    foreign_keys: tuple[ForeignKeySpec, ...] = ()
    checks: tuple[str, ...] = ()


def _column(
    type_name: str,
    nullable: bool = True,
    length: int | None = None,
    server_default: str | None = None,
) -> ColumnSpec:
    return ColumnSpec(type_name, nullable, length, server_default)


def _table(
    columns: Mapping[str, ColumnSpec],
    primary_key: tuple[str, ...],
    *,
    indexes: tuple[tuple[tuple[str, ...], bool], ...] = (),
    foreign_keys: tuple[ForeignKeySpec, ...] = (),
    checks: tuple[str, ...] = (),
) -> TableSpec:
    return TableSpec(columns, primary_key, indexes, foreign_keys, checks)


_PRE_0002: dict[str, TableSpec] = {
    "utilisateurs": _table(
        {
            "id": _column("integer", False),
            "nom": _column("varchar", False, 150),
            "email": _column("varchar", False, 255),
            "mot_de_passe_hash": _column("varchar", False, 255),
            "role": _column("varchar", False, 20),
            "actif": _column("boolean"),
            "date_creation": _column("datetime"),
        },
        ("id",),
        # 0001_initial creates the PK, but no separate non-unique id index.
        indexes=((("email",), True),),
    ),
    "cvs": _table(
        {
            "id": _column("integer", False),
            "utilisateur_id": _column("integer", False),
            "nom_fichier": _column("varchar", False, 255),
            "texte_brut": _column("text"),
            "date_import": _column("datetime"),
        },
        ("id",),
        indexes=((("id",), False), (("utilisateur_id",), False)),
        foreign_keys=(
            ForeignKeySpec(("utilisateur_id",), "utilisateurs", ("id",)),
        ),
    ),
    "cv_elements": _table(
        {
            "id": _column("integer", False),
            "cv_id": _column("integer", False),
            "type": _column("varchar", False, 20),
            "intitule": _column("varchar", False, 300),
            "organisme": _column("varchar", length=255),
            "periode": _column("varchar", length=100),
            "description": _column("text"),
        },
        ("id",),
        indexes=((("id",), False), (("cv_id",), False)),
        foreign_keys=(
            ForeignKeySpec(("cv_id",), "cvs", ("id",), "CASCADE"),
        ),
    ),
    "offres": _table(
        {
            "id": _column("integer", False),
            "titre": _column("varchar", False, 300),
            "entreprise": _column("varchar", length=255),
            "texte_brut": _column("text", False),
            "date_saisie": _column("datetime"),
        },
        ("id",),
        indexes=((("id",), False),),
    ),
    "competences": _table(
        {
            "id": _column("integer", False),
            "nom": _column("varchar", False, 200),
            "categorie": _column("varchar", False, 20),
            "synonymes": _column("json"),
        },
        ("id",),
        indexes=((("id",), False), (("nom",), True)),
    ),
    "cv_competences": _table(
        {
            "cv_id": _column("integer", False),
            "competence_id": _column("integer", False),
        },
        ("cv_id", "competence_id"),
        indexes=((("cv_id",), False), (("competence_id",), False)),
        foreign_keys=(
            ForeignKeySpec(("cv_id",), "cvs", ("id",), "CASCADE"),
            ForeignKeySpec(
                ("competence_id",), "competences", ("id",), "CASCADE"
            ),
        ),
    ),
    "offre_competences": _table(
        {
            "offre_id": _column("integer", False),
            "competence_id": _column("integer", False),
            "obligatoire": _column("boolean"),
        },
        ("offre_id", "competence_id"),
        indexes=((("offre_id",), False), (("competence_id",), False)),
        foreign_keys=(
            ForeignKeySpec(("offre_id",), "offres", ("id",), "CASCADE"),
            ForeignKeySpec(
                ("competence_id",), "competences", ("id",), "CASCADE"
            ),
        ),
    ),
    "analyses": _table(
        {
            "id": _column("integer", False),
            "utilisateur_id": _column("integer", False),
            "cv_id": _column("integer", False),
            "offre_id": _column("integer", False),
            "score": _column("float", False),
            "version_modele": _column("varchar", length=50),
            "date_analyse": _column("datetime"),
        },
        ("id",),
        indexes=(
            (("id",), False),
            (("utilisateur_id",), False),
            (("cv_id",), False),
            (("offre_id",), False),
        ),
        foreign_keys=(
            ForeignKeySpec(("utilisateur_id",), "utilisateurs", ("id",)),
            ForeignKeySpec(("cv_id",), "cvs", ("id",)),
            ForeignKeySpec(("offre_id",), "offres", ("id",)),
        ),
    ),
    "analyse_details": _table(
        {
            "id": _column("integer", False),
            "analyse_id": _column("integer", False),
            "competence_id": _column("integer", False),
            "statut": _column("varchar", False, 20),
            "similarite": _column("float"),
            "poids": _column("float"),
        },
        ("id",),
        indexes=((("id",), False), (("analyse_id",), False)),
        foreign_keys=(
            ForeignKeySpec(("analyse_id",), "analyses", ("id",), "CASCADE"),
            ForeignKeySpec(("competence_id",), "competences", ("id",)),
        ),
    ),
    "recommandations": _table(
        {
            "id": _column("integer", False),
            "analyse_id": _column("integer", False),
            "type": _column("varchar", False, 40),
            "texte": _column("text", False),
            "priorite": _column("varchar", length=20),
        },
        ("id",),
        indexes=((("id",), False), (("analyse_id",), False)),
        foreign_keys=(
            ForeignKeySpec(("analyse_id",), "analyses", ("id",), "CASCADE"),
        ),
    ),
    "notifications": _table(
        {
            "id": _column("integer", False),
            "analyse_id": _column("integer", False),
            "canal": _column("varchar", length=30),
            "statut": _column("varchar", length=30),
            "date_envoi": _column("datetime"),
            "message_id": _column("varchar", length=255),
        },
        ("id",),
        indexes=((("id",), False), (("analyse_id",), False)),
        foreign_keys=(
            ForeignKeySpec(("analyse_id",), "analyses", ("id",), "CASCADE"),
        ),
    ),
}

_OFFRES_0002 = TableSpec(
    columns={
        **_PRE_0002["offres"].columns,
        "visibilite": _column(
            "varchar",
            False,
            20,
            server_default="partagee",
        ),
        "proprietaire_id": _column("integer"),
        "provenance": _column("varchar", length=30),
        "source_url": _column("text"),
        "archivee_le": _column("datetime"),
    },
    primary_key=("id",),
    indexes=(
        (("id",), False),
        (("proprietaire_id",), False),
    ),
    foreign_keys=(
        ForeignKeySpec(("proprietaire_id",), "utilisateurs", ("id",)),
    ),
    checks=(
        "(visibilite = 'partagee' AND proprietaire_id IS NULL) OR "
        "(visibilite = 'personnelle' AND proprietaire_id IS NOT NULL)",
        "provenance IS NULL OR provenance IN "
        "('linkedin', 'indeed', 'site_entreprise', 'autre')",
    ),
)

_QUIZ_INTERVIEW_0003: dict[str, TableSpec] = {
    "quiz_sessions": _table(
        {
            "id": _column("integer", False),
            "utilisateur_id": _column("integer", False),
            "cv_id": _column("integer", False),
            "offre_id": _column("integer", False),
            "titre": _column("varchar", False, 300),
            "difficulte": _column("varchar", False, 30),
            "nb_questions": _column("integer", False),
            "score": _column("float"),
            "nb_bonnes_reponses": _column("integer", False),
            "statut": _column("varchar", False, 20),
            "resume_feedback": _column("text"),
            "date_creation": _column("datetime"),
            "date_completion": _column("datetime"),
        },
        ("id",),
        indexes=(
            (("id",), False),
            (("utilisateur_id",), False),
            (("cv_id",), False),
            (("offre_id",), False),
        ),
        foreign_keys=(
            ForeignKeySpec(("utilisateur_id",), "utilisateurs", ("id",), "CASCADE"),
            ForeignKeySpec(("cv_id",), "cvs", ("id",), "CASCADE"),
            ForeignKeySpec(("offre_id",), "offres", ("id",), "CASCADE"),
        ),
    ),
    "quiz_questions": _table(
        {
            "id": _column("integer", False),
            "quiz_id": _column("integer", False),
            "ordre": _column("integer", False),
            "competence_nom": _column("varchar", length=200),
            "statut_cv": _column("varchar", length=30),
            "categorie": _column("varchar", False, 40),
            "difficulte": _column("varchar", False, 20),
            "enonce": _column("text", False),
            "options": _column("json", False),
            "bonne_reponse_index": _column("integer", False),
            "reponse_utilisateur_index": _column("integer"),
            "est_correcte": _column("boolean"),
            "explication": _column("text", False),
        },
        ("id",),
        indexes=((("id",), False), (("quiz_id",), False)),
        foreign_keys=(
            ForeignKeySpec(("quiz_id",), "quiz_sessions", ("id",), "CASCADE"),
        ),
    ),
    "interview_sessions": _table(
        {
            "id": _column("integer", False),
            "utilisateur_id": _column("integer", False),
            "cv_id": _column("integer", False),
            "offre_id": _column("integer", False),
            "titre": _column("varchar", False, 300),
            "type_entretien": _column("varchar", False, 30),
            "nb_questions": _column("integer", False),
            "question_courante_index": _column("integer", False),
            "statut": _column("varchar", False, 20),
            "score_global": _column("float"),
            "plan_questions": _column("json", False),
            "bilan_final": _column("text"),
            "date_creation": _column("datetime"),
            "date_fin": _column("datetime"),
        },
        ("id",),
        indexes=(
            (("id",), False),
            (("utilisateur_id",), False),
            (("cv_id",), False),
            (("offre_id",), False),
        ),
        foreign_keys=(
            ForeignKeySpec(("utilisateur_id",), "utilisateurs", ("id",), "CASCADE"),
            ForeignKeySpec(("cv_id",), "cvs", ("id",), "CASCADE"),
            ForeignKeySpec(("offre_id",), "offres", ("id",), "CASCADE"),
        ),
    ),
    "interview_messages": _table(
        {
            "id": _column("integer", False),
            "session_id": _column("integer", False),
            "ordre": _column("integer", False),
            "role": _column("varchar", False, 20),
            "contenu": _column("text", False),
            "question_index": _column("integer"),
            "note": _column("float"),
            "date_creation": _column("datetime"),
        },
        ("id",),
        indexes=((("id",), False), (("session_id",), False)),
        foreign_keys=(
            ForeignKeySpec(("session_id",), "interview_sessions", ("id",), "CASCADE"),
        ),
    ),
}

_SCHEMAS = {
    "historique_pre_0002": _PRE_0002,
    "conforme_0002": {
        **_PRE_0002,
        "offres": _OFFRES_0002,
    },
    "conforme_0003": {
        **_PRE_0002,
        "offres": _OFFRES_0002,
        **_QUIZ_INTERVIEW_0003,
    },
}
_APPLICATION_TABLES = frozenset(_SCHEMAS["conforme_0003"])


@dataclass
class SchemaDiagnostic:
    dialect: str
    classification: str
    schema_profile: str
    revision: str | None
    revision_table_present: bool
    revision_values: list[str]
    revision_alignment: str
    tables_present: list[str]
    tables_missing: list[str]
    tables_unexpected: list[str]
    table_details: dict[str, dict[str, Any]] = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)
    automatic_conclusion_allowed: bool = False


def _type_signature(column_type: Any) -> tuple[str, int | None]:
    if isinstance(column_type, sqltypes.Boolean):
        return "boolean", None
    if isinstance(column_type, sqltypes.Integer):
        return "integer", None
    if isinstance(column_type, sqltypes.Float):
        return "float", None
    if isinstance(column_type, sqltypes.DateTime):
        return "datetime", None
    if isinstance(column_type, sqltypes.JSON):
        return "json", None
    if isinstance(column_type, sqltypes.Text):
        return "text", None
    if isinstance(column_type, sqltypes.String):
        return "varchar", column_type.length
    return column_type.__class__.__name__.lower(), getattr(
        column_type, "length", None
    )


def _display_type(column_type: Any) -> str:
    name, length = _type_signature(column_type)
    return f"{name}({length})" if length is not None else name


def _normalise_sql(value: str) -> str:
    normalized = re.sub(r"\s+", " ", value.strip()).lower()
    normalized = normalized.replace('"', "").replace("`", "")
    while normalized.startswith("(") and normalized.endswith(")"):
        depth = 0
        wraps_all = True
        for index, character in enumerate(normalized):
            if character == "(":
                depth += 1
            elif character == ")":
                depth -= 1
                if depth == 0 and index != len(normalized) - 1:
                    wraps_all = False
                    break
        if not wraps_all:
            break
        normalized = normalized[1:-1].strip()
    return normalized


def _foreign_key_signature(item: Mapping[str, Any]) -> tuple[Any, ...]:
    options = item.get("options") or {}
    ondelete = options.get("ondelete")
    return (
        tuple(item.get("constrained_columns") or ()),
        item.get("referred_table"),
        tuple(item.get("referred_columns") or ()),
        ondelete.upper() if isinstance(ondelete, str) else None,
    )


def _table_details(inspector: Any, table_name: str) -> dict[str, Any]:
    columns = inspector.get_columns(table_name)
    return {
        "columns": [
            {
                "name": column["name"],
                "type": _display_type(column["type"]),
                "nullable": bool(column["nullable"]),
            }
            for column in columns
        ],
        "indexes": [
            {
                "name": index.get("name"),
                "columns": list(index.get("column_names") or ()),
                "unique": bool(index.get("unique")),
            }
            for index in inspector.get_indexes(table_name)
        ],
        "primary_key": inspector.get_pk_constraint(table_name),
        "unique_constraints": inspector.get_unique_constraints(table_name),
        "foreign_keys": inspector.get_foreign_keys(table_name),
        "check_constraints": inspector.get_check_constraints(table_name),
    }


def _table_matches(
    inspector: Any,
    table_name: str,
    expected: TableSpec,
) -> tuple[bool, list[str]]:
    issues: list[str] = []
    actual_columns = {
        column["name"]: column for column in inspector.get_columns(table_name)
    }
    if set(actual_columns) != set(expected.columns):
        missing = sorted(set(expected.columns) - set(actual_columns))
        extra = sorted(set(actual_columns) - set(expected.columns))
        if missing:
            issues.append(f"{table_name}: colonnes absentes {missing}")
        if extra:
            issues.append(f"{table_name}: colonnes inattendues {extra}")

    for name in set(actual_columns).intersection(expected.columns):
        actual = actual_columns[name]
        wanted = expected.columns[name]
        actual_type = _type_signature(actual["type"])
        if actual_type != (wanted.type_name, wanted.length):
            issues.append(
                f"{table_name}.{name}: type {actual_type} au lieu de "
                f"{(wanted.type_name, wanted.length)}"
            )
        if bool(actual["nullable"]) != wanted.nullable:
            issues.append(f"{table_name}.{name}: nullabilité inattendue")
        if wanted.server_default is not None:
            default = actual.get("default")
            normalized_default = (
                re.sub(
                    r"::[a-zA-Z ]+$",
                    "",
                    _normalise_sql(default),
                ).strip("'")
                if isinstance(default, str)
                else None
            )
            if normalized_default != wanted.server_default:
                issues.append(f"{table_name}.{name}: valeur par défaut inattendue")

    primary_key = tuple(
        inspector.get_pk_constraint(table_name).get("constrained_columns") or ()
    )
    if primary_key != expected.primary_key:
        issues.append(f"{table_name}: clé primaire inattendue {primary_key}")

    actual_indexes: set[tuple[tuple[str, ...], bool]] = set()
    for index in inspector.get_indexes(table_name):
        if index.get("duplicates_constraint"):
            continue
        columns = tuple(index.get("column_names") or ())
        if columns:
            actual_indexes.add((columns, bool(index.get("unique"))))
    for unique in inspector.get_unique_constraints(table_name):
        columns = tuple(unique.get("column_names") or ())
        if columns:
            actual_indexes.add((columns, True))
    if actual_indexes != set(expected.indexes):
        issues.append(
            f"{table_name}: index/contraintes uniques inattendus "
            f"{sorted(actual_indexes, key=str)}"
        )

    actual_foreign_keys = {
        _foreign_key_signature(item)
        for item in inspector.get_foreign_keys(table_name)
    }
    expected_foreign_keys = {
        (
            item.columns,
            item.referred_table,
            item.referred_columns,
            item.ondelete,
        )
        for item in expected.foreign_keys
    }
    if actual_foreign_keys != expected_foreign_keys:
        issues.append(f"{table_name}: clés étrangères inattendues")

    actual_checks = {
        _normalise_sql(item.get("sqltext", ""))
        for item in inspector.get_check_constraints(table_name)
    }
    expected_checks = {_normalise_sql(item) for item in expected.checks}
    if actual_checks != expected_checks:
        issues.append(f"{table_name}: contraintes CHECK inattendues")

    return not issues, issues


def _revision_info(
    connection: Connection,
    inspector: Any,
    tables: set[str],
) -> tuple[bool, list[str], str | None]:
    if "alembic_version" not in tables:
        return False, [], None

    columns = inspector.get_columns("alembic_version")
    if [column["name"] for column in columns] != ["version_num"]:
        return True, [], "Structure alembic_version inattendue"

    version_column = columns[0]
    additional_indexes = [
        index
        for index in inspector.get_indexes("alembic_version")
        if not index.get("duplicates_constraint")
    ]
    if (
        _type_signature(version_column["type"]) != ("varchar", 32)
        or version_column["nullable"]
        or version_column.get("default") is not None
        or tuple(
            inspector.get_pk_constraint("alembic_version").get(
                "constrained_columns"
            )
            or ()
        )
        != ("version_num",)
        or additional_indexes
        or inspector.get_unique_constraints("alembic_version")
        or inspector.get_foreign_keys("alembic_version")
        or inspector.get_check_constraints("alembic_version")
    ):
        return True, [], "Structure alembic_version inattendue"

    try:
        values = [
            str(row[0])
            for row in connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).fetchall()
        ]
    except SQLAlchemyError:
        return True, [], "Lecture de alembic_version impossible"

    if len(values) > 1:
        return True, values, "Plusieurs révisions Alembic sont présentes"
    if not values:
        return True, [], "alembic_version existe sans révision enregistrée"
    return True, values, None


def _matches_profile(
    inspector: Any,
    application_tables: set[str],
    profile: Mapping[str, TableSpec],
) -> tuple[bool, list[str]]:
    issues: list[str] = []
    missing = set(profile) - application_tables
    unexpected = application_tables - set(profile)
    if missing:
        issues.append(f"Tables absentes: {sorted(missing)}")
    if unexpected:
        issues.append(f"Tables inattendues: {sorted(unexpected)}")
    for table_name in set(profile).intersection(application_tables):
        _, table_issues = _table_matches(
            inspector,
            table_name,
            profile[table_name],
        )
        issues.extend(table_issues)
    return not issues, issues


def diagnose_schema(connection: Connection) -> SchemaDiagnostic:
    """Inspect an already-open SQLAlchemy connection without changing it."""
    inspector = inspect(connection)
    all_tables = set(inspector.get_table_names())
    application_tables = all_tables & _APPLICATION_TABLES
    tables_present = sorted(application_tables)
    tables_missing = sorted(_APPLICATION_TABLES - application_tables)
    tables_unexpected = sorted(all_tables - _APPLICATION_TABLES - {"alembic_version"})
    version_table_present, revision_values, revision_issue = _revision_info(
        connection,
        inspector,
        all_tables,
    )
    revision = revision_values[0] if len(revision_values) == 1 else None
    details = {
        table_name: _table_details(inspector, table_name)
        for table_name in sorted(all_tables)
    }
    issues: list[str] = []
    if revision_issue:
        issues.append(revision_issue)
    if tables_unexpected:
        issues.append(f"Tables inattendues: {tables_unexpected}")

    if not all_tables:
        return SchemaDiagnostic(
            dialect=connection.dialect.name,
            classification="base_vierge",
            schema_profile="aucun",
            revision=None,
            revision_table_present=False,
            revision_values=[],
            revision_alignment="sans_historique",
            tables_present=tables_present,
            tables_missing=tables_missing,
            tables_unexpected=tables_unexpected,
            table_details=details,
            issues=issues,
            automatic_conclusion_allowed=True,
        )

    if (
        application_tables == {"utilisateurs"}
        and revision == REVISION_PRE_0002
        and not revision_issue
        and not tables_unexpected
    ):
        users_match, users_issues = _table_matches(
            inspector,
            "utilisateurs",
            _PRE_0002["utilisateurs"],
        )
        if users_match:
            return SchemaDiagnostic(
                dialect=connection.dialect.name,
                classification="intermediaire_0001",
                schema_profile="migration_0001",
                revision=revision,
                revision_table_present=version_table_present,
                revision_values=revision_values,
                revision_alignment="revision_alignee_0001",
                tables_present=tables_present,
                tables_missing=tables_missing,
                tables_unexpected=tables_unexpected,
                table_details=details,
                issues=[
                    "État intermédiaire connu après 0001_initial; "
                    "les dix autres tables ne sont pas encore créées."
                ],
                automatic_conclusion_allowed=True,
            )
        issues.extend(users_issues)

    matching_profiles = []
    profile_issues: dict[str, list[str]] = {}
    for name, profile in _SCHEMAS.items():
        matches, profile_errors = _matches_profile(
            inspector,
            application_tables,
            profile,
        )
        if matches:
            matching_profiles.append(name)
        else:
            profile_issues[name] = profile_errors

    schema_profile = matching_profiles[0] if len(matching_profiles) == 1 else "inconnu"
    classification = "divergent_ou_inconnu"
    alignment = "revision_ou_schema_non_reconnu"
    automatic_allowed = False

    if revision_issue:
        alignment = "historique_ambigu"
    elif schema_profile == "historique_pre_0002":
        classification = "historique_pre_0002"
        if revision is None:
            alignment = "revision_absente"
            issues.append(
                "La structure pré-0002 est reconnue, mais l'absence de révision "
                "ne permet pas d'établir son historique Alembic."
            )
        else:
            if revision == REVISION_PRE_0002:
                alignment = "revision_alignee_0001"
                automatic_allowed = True
                issues.append(
                    "Le profil pré-0002 est utilisé comme spécification de "
                    "reconstruction; son origine historique n'est pas vérifiée."
                )
            else:
                issues.append(
                    f"Le schéma pré-0002 ne peut pas être validé par la révision "
                    f"{revision}."
                )
                alignment = "revision_incompatible"
    elif schema_profile == "conforme_0002":
        if revision == REVISION_0002:
            classification = "conforme_0002"
            alignment = "revision_alignee_0002"
            automatic_allowed = True
        else:
            issues.append(
                "Le schéma correspond à 0002, mais alembic_version est absent "
                "ou ne déclare pas cette révision."
            )
            alignment = "revision_incompatible"
    elif schema_profile == "conforme_0003":
        if revision == REVISION_0003:
            classification = "conforme_0003"
            alignment = "revision_alignee_0003"
            automatic_allowed = True
        else:
            issues.append(
                "Le schéma correspond à 0003, mais alembic_version est absent "
                "ou ne déclare pas cette révision."
            )
            alignment = "revision_incompatible"
    else:
        if not issues:
            issues.extend(profile_issues.get("historique_pre_0002", []))
        if revision and revision not in {REVISION_PRE_0002, REVISION_0002, REVISION_0003}:
            issues.append(f"Révision Alembic inconnue: {revision}")

    return SchemaDiagnostic(
        dialect=connection.dialect.name,
        classification=classification,
        schema_profile=schema_profile,
        revision=revision,
        revision_table_present=version_table_present,
        revision_values=revision_values,
        revision_alignment=alignment,
        tables_present=tables_present,
        tables_missing=tables_missing,
        tables_unexpected=tables_unexpected,
        table_details=details,
        issues=issues,
        automatic_conclusion_allowed=automatic_allowed,
    )


def format_report(result: SchemaDiagnostic) -> str:
    revision = (
        ", ".join(result.revision_values)
        if result.revision_values
        else "absente"
    )
    lines = [
        "Diagnostic du schéma SmartHire AI (lecture seule)",
        f"Dialecte : {result.dialect}",
        f"Révision Alembic : {revision}",
        f"Classification : {result.classification}",
        f"Profil physique : {result.schema_profile}",
        f"Alignement révision/schéma : {result.revision_alignment}",
        "Conclusion automatique : "
        + ("autorisée pour cet état connu" if result.automatic_conclusion_allowed else "bloquée"),
        f"Tables présentes : {', '.join(result.tables_present) or '(aucune)'}",
        f"Tables absentes : {', '.join(result.tables_missing) or '(aucune)'}",
        f"Tables inattendues : {', '.join(result.tables_unexpected) or '(aucune)'}",
    ]
    for table_name, detail in result.table_details.items():
        lines.append(f"\n[{table_name}]")
        for column in detail["columns"]:
            nullability = "NULL" if column["nullable"] else "NOT NULL"
            lines.append(
                f"  colonne {column['name']}: {column['type']} {nullability}"
            )
        lines.append(f"  index : {detail['indexes']}")
        lines.append(f"  clé primaire : {detail['primary_key']}")
        lines.append(f"  contraintes uniques : {detail['unique_constraints']}")
        lines.append(f"  clés étrangères : {detail['foreign_keys']}")
        lines.append(f"  contraintes CHECK : {detail['check_constraints']}")
    if result.issues:
        lines.append("\nÉcarts et réserves :")
        lines.extend(f"- {issue}" for issue in result.issues)
    lines.append("\nAucune donnée ni structure n'a été modifiée.")
    return "\n".join(lines)


def _create_read_only_engine(url_value: str | URL):
    url = url_value if isinstance(url_value, URL) else make_url(url_value)
    if url.get_backend_name() == "sqlite":
        database = url.database
        if database in (None, "", ":memory:"):
            return create_engine(url, hide_parameters=True)
        if database.startswith("file:"):
            raise ValueError("Les URI SQLite personnalisées ne sont pas prises en charge.")
        path = Path(database).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError
        sqlite_uri = f"{path.as_uri()}?mode=ro"
        return create_engine(
            "sqlite+pysqlite://",
            creator=lambda: sqlite3.connect(sqlite_uri, uri=True),
        )
    if url.get_backend_name() == "postgresql":
        return create_engine(url, poolclass=NullPool, hide_parameters=True)
    raise ValueError("Seuls SQLite et PostgreSQL sont pris en charge.")


def _diagnose_url(url_value: str | URL) -> SchemaDiagnostic:
    engine = _create_read_only_engine(url_value)
    try:
        with engine.connect() as connection:
            if connection.dialect.name == "sqlite":
                connection.exec_driver_sql("PRAGMA query_only = ON")
                return diagnose_schema(connection)
            with connection.begin():
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                return diagnose_schema(connection)
    finally:
        engine.dispose()


def main() -> int:
    """CLI entry point using the same explicit URL as FastAPI and Alembic."""
    database_url: URL | None = None
    try:
        database_url = resolve_database_url()
        result = _diagnose_url(database_url)
    except DatabaseConfigurationError as exc:
        print(f"Configuration de base invalide : {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError:
        print(
            "La base SQLite configurée est introuvable; aucun fichier n'a été créé.",
            file=sys.stderr,
        )
        return 2
    except SQLAlchemyError as exc:
        backend = (
            database_url.get_backend_name()
            if database_url is not None
            else "configurée"
        )
        print(
            f"Connexion à {backend} impossible ({type(exc).__name__}); "
            "aucun repli vers une autre base n'a été effectué.",
            file=sys.stderr,
        )
        return 2
    except Exception as exc:
        print(
            f"Diagnostic impossible ({type(exc).__name__}); "
            "l'URL et ses identifiants ne sont pas affichés.",
            file=sys.stderr,
        )
        return 2

    print(format_report(result))
    return 0 if result.classification != "divergent_ou_inconnu" else 2


if __name__ == "__main__":
    raise SystemExit(main())
