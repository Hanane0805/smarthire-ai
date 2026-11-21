"""Dépendances FastAPI : utilisateur courant, session DB."""

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.core.security import decode_access_token
from app.models.user import Utilisateur

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.api_v1_prefix}/auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> Utilisateur:
    """Récupère l'utilisateur authentifié à partir du jeton JWT."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Identifiants invalides",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception
    email = payload.get("sub")
    if email is None:
        raise credentials_exception
    user = db.query(Utilisateur).filter(Utilisateur.email == email).first()
    if user is None:
        raise credentials_exception
    if not user.actif:
        raise HTTPException(status_code=403, detail="Compte désactivé")
    return user


def require_administrateur(user: Utilisateur = Depends(get_current_user)) -> Utilisateur:
    """Exige un compte administrateur."""
    if not user.est_administrateur():
        raise HTTPException(status_code=403, detail="Accès réservé aux administrateurs")
    return user
