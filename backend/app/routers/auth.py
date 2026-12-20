"""Routes d'authentification : inscription et connexion."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import Utilisateur
from app.core.security import hash_password, verify_password, create_access_token
from app.core.dependencies import get_current_user, require_administrateur
from app.schemas.user import (
    UtilisateurCreate,
    UtilisateurLogin,
    UtilisateurRead,
    UtilisateurUpdate,
    MotDePasseUpdate,
    UtilisateurAdminUpdate,
    Token,
)

router = APIRouter()


@router.post("/register", response_model=UtilisateurRead, status_code=201)
def register(payload: UtilisateurCreate, db: Session = Depends(get_db)):
    """Crée un compte utilisateur."""
    existing = db.query(Utilisateur).filter(Utilisateur.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email déjà utilisé")
    user = Utilisateur(
        nom=payload.nom,
        email=payload.email,
        mot_de_passe_hash=hash_password(payload.mot_de_passe),
        role="candidat",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=Token)
def login(payload: UtilisateurLogin, db: Session = Depends(get_db)):
    """Authentifie un utilisateur et renvoie un jeton JWT."""
    user = db.query(Utilisateur).filter(Utilisateur.email == payload.email).first()
    if not user or not verify_password(payload.mot_de_passe, user.mot_de_passe_hash):
        raise HTTPException(status_code=401, detail="Email ou mot de passe incorrect")
    if not user.actif:
        raise HTTPException(status_code=403, detail="Compte désactivé")
    token = create_access_token({"sub": user.email, "role": user.role})
    return Token(access_token=token, utilisateur=user)


@router.get("/me", response_model=UtilisateurRead)
def me(current_user: Utilisateur = Depends(get_current_user)):
    """Renvoie l'utilisateur authentifié."""
    return current_user


@router.put("/me", response_model=UtilisateurRead)
def modifier_profil(
    payload: UtilisateurUpdate,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Met à jour les informations du profil utilisateur connecté."""
    if payload.email and payload.email != current_user.email:
        existant = db.query(Utilisateur).filter(Utilisateur.email == payload.email).first()
        if existant:
            raise HTTPException(status_code=400, detail="Cette adresse email est déjà utilisée")
        current_user.email = payload.email

    if payload.nom:
        current_user.nom = payload.nom.strip()

    db.commit()
    db.refresh(current_user)
    return current_user


@router.put("/me/password")
def changer_mot_de_passe(
    payload: MotDePasseUpdate,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Permet à l'utilisateur connecté de modifier son mot de passe."""
    if not verify_password(payload.ancien_mot_de_passe, current_user.mot_de_passe_hash):
        raise HTTPException(status_code=400, detail="L'ancien mot de passe est incorrect")

    current_user.mot_de_passe_hash = hash_password(payload.nouveau_mot_de_passe)
    db.commit()
    return {"status": "ok", "detail": "Mot de passe modifié avec succès"}


@router.get("/users", response_model=list[UtilisateurRead])
def lister_utilisateurs(
    db: Session = Depends(get_db),
    admin: Utilisateur = Depends(require_administrateur),
):
    """Liste tous les comptes utilisateurs (réservé aux administrateurs)."""
    return db.query(Utilisateur).order_by(Utilisateur.date_creation.desc()).all()


@router.put("/users/{user_id}", response_model=UtilisateurRead)
def modifier_utilisateur_admin(
    user_id: int,
    payload: UtilisateurAdminUpdate,
    db: Session = Depends(get_db),
    admin: Utilisateur = Depends(require_administrateur),
):
    """Modifie le rôle ou le statut actif d'un utilisateur (admin seulement)."""
    u = db.query(Utilisateur).filter(Utilisateur.id == user_id).first()
    if not u:
        raise HTTPException(status_code=404, detail="Utilisateur introuvable")

    if payload.role is not None:
        u.role = payload.role
    if payload.actif is not None:
        u.actif = payload.actif

    db.commit()
    db.refresh(u)
    return u


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def supprimer_utilisateur(
    user_id: int,
    db: Session = Depends(get_db),
    admin: Utilisateur = Depends(require_administrateur),
):
    """Supprime un compte utilisateur (admin seulement)."""
    if user_id == admin.id:
        raise HTTPException(status_code=400, detail="Impossible de supprimer votre propre compte administrateur")

    u = db.query(Utilisateur).filter(Utilisateur.id == user_id).first()
    if not u:
        raise HTTPException(status_code=404, detail="Utilisateur introuvable")

    db.delete(u)
    db.commit()
