"""Tests ciblés du modèle d'offre et de sa migration de visibilité."""

import importlib.util
from datetime import datetime
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.analyse import Analyse
from app.models.cv import CV
from app.models.offre import OffreEmploi
from app.models.user import Utilisateur


MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "0002_offre_visibility.py"
)


def _migration_module():
    spec = importlib.util.spec_from_file_location(
        "migration_0002_offre_visibility",
        MIGRATION_PATH,
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run_migration(connection, name: str) -> None:
    migration = _migration_module()
    context = MigrationContext.configure(connection)
    with Operations.context(context):
        getattr(migration, name)()


def test_offre_visibility_defaults_to_shared_and_personal_offer_has_owner(
    db_session: Session,
):
    user = Utilisateur(
        nom="Candidate",
        email="offre-owner@example.com",
        mot_de_passe_hash="hash",
        role="candidat",
    )
    db_session.add(user)
    db_session.flush()

    shared = OffreEmploi(
        titre="Offre partagée",
        texte_brut="Descriptif suffisamment long pour cette offre partagée.",
    )
    personal = OffreEmploi(
        titre="Offre personnelle",
        texte_brut="Descriptif suffisamment long pour cette offre personnelle.",
        visibilite="personnelle",
        proprietaire=user,
        provenance="linkedin",
        source_url="https://example.com/job",
    )
    db_session.add_all([shared, personal])
    db_session.commit()

    assert shared.visibilite == "partagee"
    assert shared.proprietaire_id is None
    assert personal.proprietaire_id == user.id
    assert personal in user.offres_personnelles


@pytest.mark.parametrize(
    ("visibilite", "avec_proprietaire"),
    [("personnelle", False), ("partagee", True)],
)
def test_offre_rejects_inconsistent_visibility_and_owner(
    db_session: Session,
    visibilite: str,
    avec_proprietaire: bool,
):
    user = Utilisateur(
        nom="Candidate",
        email=f"invalid-owner-{visibilite}-{avec_proprietaire}@example.com",
        mot_de_passe_hash="hash",
        role="candidat",
    )
    db_session.add(user)
    db_session.flush()

    offre = OffreEmploi(
        titre="Offre invalide",
        texte_brut="Descriptif suffisamment long pour cette offre invalide.",
        visibilite=visibilite,
        proprietaire=user if avec_proprietaire else None,
    )
    db_session.add(offre)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_offre_rejects_unknown_provenance(db_session: Session):
    offre = OffreEmploi(
        titre="Offre source invalide",
        texte_brut="Descriptif suffisamment long pour cette offre source invalide.",
        provenance="source_inconnue",
    )
    db_session.add(offre)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_archiving_offer_keeps_historical_analysis(db_session: Session):
    user = Utilisateur(
        nom="Candidate",
        email="archive-owner@example.com",
        mot_de_passe_hash="hash",
        role="candidat",
    )
    db_session.add(user)
    db_session.flush()

    cv = CV(
        utilisateur_id=user.id,
        nom_fichier="cv.pdf",
        texte_brut="Expérience professionnelle.",
    )
    offre = OffreEmploi(
        titre="Offre personnelle",
        texte_brut="Descriptif suffisamment long pour cette offre personnelle.",
        visibilite="personnelle",
        proprietaire=user,
    )
    db_session.add_all([cv, offre])
    db_session.flush()

    analyse = Analyse(
        utilisateur_id=user.id,
        cv_id=cv.id,
        offre_id=offre.id,
        score=72.5,
    )
    db_session.add(analyse)
    db_session.commit()
    analyse_id = analyse.id

    offre.archivee_le = datetime(2026, 12, 10, 12, 0)
    db_session.commit()

    assert db_session.get(Analyse, analyse_id) is not None
    assert db_session.get(OffreEmploi, offre.id).archivee_le is not None


def _create_legacy_schema(connection) -> None:
    metadata = sa.MetaData()
    utilisateurs = sa.Table(
        "utilisateurs",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
    )
    offres = sa.Table(
        "offres",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("titre", sa.String(300), nullable=False),
        sa.Column("entreprise", sa.String(255)),
        sa.Column("texte_brut", sa.Text, nullable=False),
        sa.Column("date_saisie", sa.DateTime),
    )
    analyses = sa.Table(
        "analyses",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("offre_id", sa.Integer, sa.ForeignKey("offres.id"), nullable=False),
    )
    offre_competences = sa.Table(
        "offre_competences",
        metadata,
        sa.Column("offre_id", sa.Integer, sa.ForeignKey("offres.id"), primary_key=True),
        sa.Column("competence_id", sa.Integer, primary_key=True),
    )
    metadata.create_all(connection)
    connection.execute(utilisateurs.insert().values(id=1))
    connection.execute(
        offres.insert().values(
            id=17,
            titre="Offre historique",
            entreprise="Entreprise",
            texte_brut="Texte historique conservé.",
            date_saisie=datetime(2024, 1, 2),
        )
    )
    connection.execute(analyses.insert().values(id=29, offre_id=17))
    connection.execute(
        offre_competences.insert().values(offre_id=17, competence_id=5)
    )


def test_migration_backfills_shared_and_roundtrips_without_losing_history():
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        _create_legacy_schema(connection)

        _run_migration(connection, "upgrade")

        row = connection.execute(
            sa.text(
                "SELECT id, titre, texte_brut, visibilite, proprietaire_id "
                "FROM offres WHERE id = 17"
            )
        ).one()
        assert row == (
            17,
            "Offre historique",
            "Texte historique conservé.",
            "partagee",
            None,
        )
        assert connection.execute(
            sa.text("SELECT offre_id FROM analyses WHERE id = 29")
        ).scalar_one() == 17
        assert connection.execute(
            sa.text("SELECT offre_id FROM offre_competences")
        ).scalar_one() == 17

        _run_migration(connection, "downgrade")

        assert "visibilite" not in {
            column["name"]
            for column in sa.inspect(connection).get_columns("offres")
        }
        assert connection.execute(
            sa.text("SELECT offre_id FROM analyses WHERE id = 29")
        ).scalar_one() == 17
        assert connection.execute(
            sa.text("SELECT offre_id FROM offre_competences")
        ).scalar_one() == 17


def test_migration_downgrade_refuses_to_discard_private_offer_data():
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        _create_legacy_schema(connection)
        _run_migration(connection, "upgrade")
        connection.execute(
            sa.text(
                "INSERT INTO offres "
                "(id, titre, entreprise, texte_brut, visibilite, proprietaire_id) "
                "VALUES (18, 'Offre privée', 'Entreprise', 'Descriptif privé', "
                "'personnelle', 1)"
            )
        )

        with pytest.raises(RuntimeError, match="Downgrade refusé"):
            _run_migration(connection, "downgrade")

        assert connection.execute(
            sa.text("SELECT visibilite FROM offres WHERE id = 18")
        ).scalar_one() == "personnelle"
