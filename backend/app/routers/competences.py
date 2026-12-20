"""Routes de gestion du référentiel de compétences (admin)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import Utilisateur
from app.models.competence import Competence
from app.core.dependencies import get_current_user, require_administrateur
from app.schemas.competence import CompetenceCreate, CompetenceUpdate, CompetenceRead

router = APIRouter()


@router.get("/", response_model=list[CompetenceRead])
def lister_competences(
    categorie: str | None = None,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Liste les compétences du référentiel (tous les utilisateurs connectés)."""
    q = db.query(Competence)
    if categorie:
        q = q.filter(Competence.categorie == categorie)
    return q.order_by(Competence.nom).all()


@router.get("/categories", response_model=list[str])
def lister_categories(
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Retourne la liste des catégories distinctes de compétences."""
    cats = db.query(Competence.categorie).distinct().all()
    return sorted([c[0] for c in cats if c[0]])


@router.get("/{competence_id}", response_model=CompetenceRead)
def get_competence(
    competence_id: int,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Récupère une compétence par son ID."""
    c = db.query(Competence).filter(Competence.id == competence_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Compétence introuvable")
    return c


@router.post("/", response_model=CompetenceRead, status_code=201)
def creer_competence(
    payload: CompetenceCreate,
    db: Session = Depends(get_db),
    admin: Utilisateur = Depends(require_administrateur),
):
    """Ajoute une compétence au référentiel (admin seulement)."""
    existing = db.query(Competence).filter(Competence.nom == payload.nom).first()
    if existing:
        raise HTTPException(status_code=400, detail="Compétence déjà présente")
    c = Competence(
        nom=payload.nom,
        categorie=payload.categorie,
        synonymes=payload.synonymes,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


@router.put("/{competence_id}", response_model=CompetenceRead)
def modifier_competence(
    competence_id: int,
    payload: CompetenceUpdate,
    db: Session = Depends(get_db),
    admin: Utilisateur = Depends(require_administrateur),
):
    c = db.query(Competence).filter(Competence.id == competence_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Compétence introuvable")
    for champ, val in payload.model_dump(exclude_unset=True).items():
        setattr(c, champ, val)
    db.commit()
    db.refresh(c)
    return c


@router.delete("/{competence_id}", status_code=status.HTTP_204_NO_CONTENT)
def supprimer_competence(
    competence_id: int,
    db: Session = Depends(get_db),
    admin: Utilisateur = Depends(require_administrateur),
):
    c = db.query(Competence).filter(Competence.id == competence_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Compétence introuvable")
    db.delete(c)
    db.commit()
