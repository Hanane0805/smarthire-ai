"""Routes de gestion des CV : import PDF, extraction, consultation."""

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import Utilisateur
from app.models.cv import CV
from app.models.competence import CVCompetence
from app.core.dependencies import get_current_user
from app.schemas.cv import CVRead, CVUpdate
from app.services.extracteur_pdf import ExtracteurPDF
from app.services.extracteur_cv import ExtracteurCV
from app.services.extracteur_competences import ExtracteurCompetences

router = APIRouter()
extracteur_pdf = ExtracteurPDF()
extracteur_sections = ExtracteurCV()
extracteur_competences = ExtracteurCompetences()


@router.post("/", response_model=CVRead, status_code=201)
async def importer_cv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Importe un CV PDF, extrait le texte, découpe les sections et associe les compétences."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Le fichier doit être un PDF")

    contenu = await file.read()
    if not contenu:
        raise HTTPException(status_code=400, detail="PDF vide ou illisible")

    try:
        texte_brut = extracteur_pdf.extraire_texte(contenu)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Échec d'extraction : {e}")

    # Création de l'entité CV
    cv = CV(
        utilisateur_id=current_user.id,
        nom_fichier=file.filename,
        texte_brut=texte_brut,
    )
    db.add(cv)
    db.flush()

    # 1. Extraction et persistance des éléments (expériences, formations, certifications)
    elements = extracteur_sections.extraire_elements(cv)
    for elem in elements:
        elem.cv_id = cv.id
        db.add(elem)

    # 2. Détection et liaison des compétences présentes
    comps = extracteur_competences.extraire_depuis_texte(texte_brut, db)
    for c in comps:
        db.add(CVCompetence(cv_id=cv.id, competence_id=c.id))

    db.commit()
    db.refresh(cv)
    return cv


@router.get("/", response_model=list[CVRead])
def lister_cvs(
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Liste les CV de l'utilisateur courant avec éléments et compétences."""
    return db.query(CV).filter(CV.utilisateur_id == current_user.id).order_by(CV.date_import.desc()).all()


@router.get("/{cv_id}", response_model=CVRead)
def get_cv(
    cv_id: int,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Récupère le détail complet d'un CV."""
    cv = db.query(CV).filter(CV.id == cv_id, CV.utilisateur_id == current_user.id).first()
    if not cv:
        raise HTTPException(status_code=404, detail="CV introuvable")
    return cv


@router.put("/{cv_id}", response_model=CVRead)
def modifier_cv(
    cv_id: int,
    payload: CVUpdate,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Met à jour les informations d'un CV (ex: renommage du fichier)."""
    cv = db.query(CV).filter(CV.id == cv_id, CV.utilisateur_id == current_user.id).first()
    if not cv:
        raise HTTPException(status_code=404, detail="CV introuvable")

    if payload.nom_fichier:
        cv.nom_fichier = payload.nom_fichier.strip()

    db.commit()
    db.refresh(cv)
    return cv


@router.delete("/{cv_id}", status_code=status.HTTP_204_NO_CONTENT)
def supprimer_cv(
    cv_id: int,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Supprime un CV et l'ensemble de ses éléments en cascade."""
    cv = db.query(CV).filter(CV.id == cv_id, CV.utilisateur_id == current_user.id).first()
    if not cv:
        raise HTTPException(status_code=404, detail="CV introuvable")
    db.delete(cv)
    db.commit()
