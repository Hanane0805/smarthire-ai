"""Prépare la base PostgreSQL/SQL au démarrage du conteneur Docker backend."""

from __future__ import annotations

import logging
from pathlib import Path
import time

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.exc import OperationalError

from app.config import configure_alembic_url
from app.database import Base, engine
from app.models import (  # noqa: F401
    analyse,
    competence,
    cv,
    interview,
    notification,
    offre,
    quiz,
    user,
)

logger = logging.getLogger(__name__)
_BACKEND_DIR = Path(__file__).resolve().parents[1]


def _attendre_base(max_tentatives: int = 30, delai_secondes: float = 1.0) -> None:
    for tentative in range(1, max_tentatives + 1):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return
        except OperationalError:
            if tentative == max_tentatives:
                raise
            logger.info(
                "En attente de la base de données (%s/%s)...",
                tentative,
                max_tentatives,
            )
            time.sleep(delai_secondes)


def _alembic_config() -> Config:
    cfg = Config(str(_BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(_BACKEND_DIR / "alembic"))
    configure_alembic_url(cfg)
    return cfg


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    _attendre_base()

    tables = set(inspect(engine).get_table_names())
    cfg = _alembic_config()

    if "utilisateurs" not in tables:
        logger.info("Base vierge détectée : création de toutes les tables...")
        Base.metadata.create_all(bind=engine)
        command.stamp(cfg, "head")
    elif "alembic_version" in tables:
        logger.info("Application des migrations Alembic en attente...")
        command.upgrade(cfg, "head")
    else:
        logger.info("Complément du schéma et marquage Alembic...")
        Base.metadata.create_all(bind=engine)
        command.stamp(cfg, "head")


if __name__ == "__main__":
    main()
