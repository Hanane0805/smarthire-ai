"""Sécurité : hachage des mots de passe avec bcrypt et génération de jetons JWT."""

from datetime import datetime, timedelta, timezone
from typing import Any
import bcrypt
from jose import jwt, JWTError

from app.config import settings


def hash_password(mot_de_passe: str) -> str:
    """Hache un mot de passe de façon sécurisée avec bcrypt (max 72 octets)."""
    pwd_bytes = mot_de_passe.encode("utf-8")[:72]
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pwd_bytes, salt).decode("utf-8")


def verify_password(mot_de_passe_clair: str, mot_de_passe_hash: str) -> bool:
    """Vérifie un mot de passe en clair par rapport à son hash bcrypt."""
    try:
        pwd_bytes = mot_de_passe_clair.encode("utf-8")[:72]
        hash_bytes = mot_de_passe_hash.encode("utf-8")
        return bcrypt.checkpw(pwd_bytes, hash_bytes)
    except Exception:
        return False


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
