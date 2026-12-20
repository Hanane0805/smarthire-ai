"""Configuration de la base de données SQLAlchemy."""

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, URL
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import resolve_database_url


def create_database_engine(database_url: URL | None = None) -> Engine:
    """Create an engine for an explicitly resolved database URL."""
    url = database_url or resolve_database_url()
    if url.get_backend_name() == "sqlite":
        return create_engine(
            url,
            connect_args={"check_same_thread": False},
            hide_parameters=True,
            pool_pre_ping=True,
        )
    if url.get_backend_name() == "postgresql":
        return create_engine(
            url,
            hide_parameters=True,
            max_overflow=20,
            pool_pre_ping=True,
            pool_size=10,
        )
    raise ValueError("Seuls SQLite et PostgreSQL sont pris en charge.")


engine = create_database_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """Dépendance FastAPI pour obtenir une session de base de données."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
