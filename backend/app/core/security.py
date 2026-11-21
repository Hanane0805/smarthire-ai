"""Sécurité : hachage des mots de passe et JWT."""

from datetime import datetime, timedelta, timezone
from typing import Any
from jose import jwt, JWTError
from passlib.context import CryptContext

from app.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(mot_de_passe: str) -> str:
    """Hache un mot de passe avec bcrypt."""
    return pwd_context.hash(mot_de_passe)


def verify_password(mot_de_passe_clair: str, mot_de_passe_hash: str) -> bool:
    """Vérifie un mot de passe par rapport à son hash."""
    return pwd_context.verify(mot_de_passe_clair, mot_de_passe_hash)


def create_access_token(data: dict[str, Any], expires_delta: timedelta | None = None) -> str:
    """Crée un jeton JWT signé."""
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)


def decode_access_token(token: str) -> dict[str, Any] | None:
    """Décode un jeton JWT. Retourne None si invalide."""
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    except JWTError:
        return None
