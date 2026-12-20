"""Point d'entrée de l'API FastAPI SmartHire AI."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import MetaData, inspect
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.config import settings
from app.routers import auth, cv, offres, analyses, competences, internal, stats, quiz, interview

logger = logging.getLogger(__name__)


def _verifier_schema_prepare(engine: Engine, metadata: MetaData) -> None:
    required_tables = set(metadata.tables)
    if engine.dialect.name == "sqlite":
        database_path = engine.url.database
        if (
            database_path not in (None, "", ":memory:")
            and not Path(database_path).is_file()
        ):
            raise RuntimeError(
                "La base SQLite configurée n'existe pas. Préparez son schéma "
                "explicitement avant de démarrer l'API."
            )

    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    missing_tables = sorted(required_tables - existing_tables)
    missing_columns = {}
    for table_name in sorted(required_tables & existing_tables):
        actual_columns = {
            column["name"] for column in inspector.get_columns(table_name)
        }
        expected_columns = set(metadata.tables[table_name].columns.keys())
        absent_columns = sorted(expected_columns - actual_columns)
        if absent_columns:
            missing_columns[table_name] = absent_columns

    if missing_tables or missing_columns:
        details = []
        if missing_tables:
            details.append(f"tables absentes : {', '.join(missing_tables)}")
        if missing_columns:
            details.extend(
                f"colonnes absentes dans {table_name} : {', '.join(columns)}"
                for table_name, columns in missing_columns.items()
            )
        raise RuntimeError(
            "Le schéma de la base est absent ou incomplet ("
            f"{'; '.join(details)}). Aucun schéma ni donnée initiale n'a été "
            "créé; préparez la base avant de démarrer l'API."
        )


def _initialiser_administrateur(
    db: Session, email: str | None, password: str | None
) -> None:
    """Crée le compte administrateur initial uniquement avec une configuration explicite."""
    from app.core.security import hash_password
    from app.models.user import Utilisateur

    if not email and not password:
        logger.info("ADMIN_EMAIL et ADMIN_PASSWORD absents : aucun administrateur initial créé.")
        return
    email = email.strip() if email else ""
    if not email or not password:
        logger.warning("ADMIN_EMAIL et ADMIN_PASSWORD doivent être définis ensemble.")
        return

    existing_user = db.query(Utilisateur).filter(Utilisateur.email == email).first()
    if existing_user:
        logger.info("Le compte configuré existe déjà ; il reste inchangé.")
        return
    if len(password) < 8:
        logger.error("ADMIN_PASSWORD doit contenir au moins 8 caractères ; aucun compte créé.")
        return

    admin_user = Utilisateur(
        nom="Administrateur",
        email=email,
        mot_de_passe_hash=hash_password(password),
        role="administrateur",
        actif=True,
    )
    db.add(admin_user)
    db.commit()


def _initialiser_candidat(
    db: Session,
    nom: str | None,
    email: str | None,
    password: str | None,
) -> None:
    """Crée un compte candidat initial si configuré et inexistant."""
    from app.core.security import hash_password
    from app.models.user import Utilisateur

    if not email and not password:
        return
    email_clean = email.strip() if email else ""
    if not email_clean or not password:
        logger.warning("CANDIDAT_EMAIL et CANDIDAT_PASSWORD doivent être définis ensemble.")
        return
    if db.query(Utilisateur).filter(Utilisateur.email == email_clean).first():
        return
    if len(password) < 8:
        logger.error("CANDIDAT_PASSWORD doit contenir au moins 8 caractères ; aucun compte créé.")
        return

    candidat_nom = (nom or "").strip() or email_clean.split("@", 1)[0].capitalize()
    candidat = Utilisateur(
        nom=candidat_nom,
        email=email_clean,
        mot_de_passe_hash=hash_password(password),
        role="candidat",
        actif=True,
    )
    db.add(candidat)
    db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Les modèles doivent être importés avant le contrôle du schéma.
    from app.database import engine, Base, SessionLocal
    from app.models import user, cv, offre, competence, analyse, notification, quiz as quiz_model, interview as interview_model
    from app.models.competence import Competence
    from app.nlp.referentiel import REFERENTIEL_INITIAL

    try:
        _verifier_schema_prepare(engine, Base.metadata)
        db = SessionLocal()
        try:
            # Seeder les compétences initiales si vide
            if db.query(Competence).count() == 0:
                for nom, cat, syn in REFERENTIEL_INITIAL:
                    db.add(Competence(nom=nom, categorie=cat, synonymes=syn))
                db.commit()

            admin_password = (
                settings.admin_password.get_secret_value()
                if settings.admin_password
                else None
            )
            _initialiser_administrateur(db, settings.admin_email, admin_password)
            candidat_password = (
                settings.candidat_password.get_secret_value()
                if settings.candidat_password
                else None
            )
            _initialiser_candidat(
                db,
                settings.candidat_nom,
                settings.candidat_email,
                candidat_password,
            )
        finally:
            db.close()
    except SQLAlchemyError as exc:
        logger.error(
            "Initialisation de la base configurée impossible (%s); "
            "aucun repli vers une autre base n'a été effectué.",
            type(exc).__name__,
        )
        raise RuntimeError(
            "Initialisation de la base configurée impossible."
        ) from None

    yield
    # Nettoyage à l'arrêt


app = FastAPI(
    title="SmartHire AI",
    description="Système intelligent de correspondance CV–offre d'emploi",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# CORS : autoriser le frontend Streamlit
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://frontend:8501"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Inclusion des routes
api_prefix = settings.api_v1_prefix
app.include_router(auth.router, prefix=f"{api_prefix}/auth", tags=["Authentification"])
app.include_router(cv.router, prefix=f"{api_prefix}/cv", tags=["CV"])
app.include_router(offres.router, prefix=f"{api_prefix}/offres", tags=["Offres"])
app.include_router(analyses.router, prefix=f"{api_prefix}/analyses", tags=["Analyses"])
app.include_router(competences.router, prefix=f"{api_prefix}/competences", tags=["Compétences"])
app.include_router(stats.router, prefix=f"{api_prefix}/stats", tags=["Statistiques & Dashboard"])
app.include_router(quiz.router, prefix=f"{api_prefix}/quiz", tags=["Quiz CV × Offre"])
app.include_router(interview.router, prefix=f"{api_prefix}/interviews", tags=["Simulation d'entretien"])
app.include_router(internal.router, prefix="/internal", tags=["Interne / Webhooks n8n"])


@app.get("/", tags=["Santé"])
def healthcheck():
    """Vérifie que l'API répond."""
    return {"status": "ok", "service": "SmartHire AI", "version": "0.1.0"}
