"""Configuration de l'application chargée depuis les variables d'environnement."""

from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError


_BACKEND_DIR = Path(__file__).resolve().parents[1]
_PROJECT_DIR = (
    _BACKEND_DIR.parent
    if _BACKEND_DIR.name.lower() == "backend"
    else _BACKEND_DIR
)
_ENV_FILES = tuple(
    dict.fromkeys(
        (
            str(_PROJECT_DIR / ".env"),
            str(_BACKEND_DIR / ".env"),
        )
    )
)


class DatabaseConfigurationError(ValueError):
    """Raised when DATABASE_URL is missing or unsupported."""


class Settings(BaseSettings):
    # Base de données
    database_url: SecretStr | None = None

    # Sécurité / JWT
    secret_key: str = "change-me-to-a-long-random-string"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    admin_email: str | None = None
    admin_password: SecretStr | None = None
    candidat_nom: str | None = None
    candidat_email: str | None = None
    candidat_password: SecretStr | None = None

    # API
    api_v1_prefix: str = "/api/v1"
    debug: bool = True

    # NLP
    spacy_model: str = "fr_core_news_md"
    embeddings_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    similarity_threshold: float = 0.65

    # n8n
    n8n_webhook_url: str = "http://n8n:5678/webhook"

    # LLM / IA Générative (API cloud optionnelle, 0 Mo sur disque)
    llm_provider: str = "auto"  # auto | gemini | groq | openai | none
    llm_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    groq_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    llm_model: str = ""
    llm_base_url: str = ""
    llm_timeout_seconds: float = 20.0

    model_config = SettingsConfigDict(
        env_file=_ENV_FILES,
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


def resolve_database_url(settings: Settings | None = None) -> URL:
    """Return the one validated, canonical database URL used by all components."""
    source = settings if settings is not None else get_settings()
    configured_url = source.database_url
    if configured_url is None:
        raise DatabaseConfigurationError(
            "DATABASE_URL n'est pas défini. Configurez explicitement SQLite "
            "ou PostgreSQL dans l'environnement ou un fichier .env."
        )

    raw_url = configured_url.get_secret_value().strip()
    if not raw_url:
        raise DatabaseConfigurationError(
            "DATABASE_URL est vide. Configurez explicitement SQLite ou PostgreSQL."
        )

    try:
        url = make_url(raw_url)
    except (ArgumentError, TypeError, ValueError):
        raise DatabaseConfigurationError(
            "DATABASE_URL n'est pas une URL SQLAlchemy valide."
        ) from None

    backend = url.get_backend_name()
    if backend == "sqlite":
        if not url.database or url.database == ":memory:":
            return url
        if url.database.startswith("file:"):
            raise DatabaseConfigurationError(
                "Les URI SQLite personnalisées ne sont pas prises en charge."
            )
        database_path = Path(url.database).expanduser()
        if not database_path.is_absolute():
            database_path = _PROJECT_DIR / database_path
        return url.set(database=str(database_path.resolve()))

    if backend == "postgresql":
        if not url.host or not url.database:
            raise DatabaseConfigurationError(
                "DATABASE_URL PostgreSQL doit préciser un hôte et une base."
            )
        return url

    raise DatabaseConfigurationError(
        "DATABASE_URL doit utiliser SQLite ou PostgreSQL."
    )


def configure_alembic_url(
    config: Any,
    settings: Settings | None = None,
) -> URL:
    """Set Alembic's in-memory URL from the shared resolver without logging it."""
    url = resolve_database_url(settings)
    escaped_url = url.render_as_string(hide_password=False).replace("%", "%%")
    config.set_main_option("sqlalchemy.url", escaped_url)
    return url


settings = get_settings()
