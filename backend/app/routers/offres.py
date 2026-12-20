"""Routes de gestion des offres d'emploi."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import Utilisateur
from app.models.offre import OffreEmploi
from app.models.competence import OffreCompetence
from app.core.dependencies import get_current_user
from app.schemas.offre import OffreCreate, OffreUpdate, OffreRead
from app.services.analyseur_offre import AnalyseurOffre

router = APIRouter()
analyseur = AnalyseurOffre()


@router.post("/", response_model=OffreRead, status_code=201)
def creer_offre(
    payload: OffreCreate,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Enregistre une offre, extrait les exigences et classe les compétences requises/souhaitées."""
    if len(payload.texte_brut.strip()) < 50:
        raise HTTPException(status_code=400, detail="Offre trop courte (minimum 50 caractères)")

    entreprise = payload.entreprise
    if not entreprise or not entreprise.strip():
        entreprise = analyseur.extraire_entreprise(payload.texte_brut)

    offre = OffreEmploi(
        titre=payload.titre.strip(),
        entreprise=entreprise,
        texte_brut=payload.texte_brut.strip(),
    )
    db.add(offre)
    db.flush()

    # Extraction et association des compétences avec statut obligatoire vs souhaité
    comps_avec_statut = analyseur.extraire_competences_avec_statut(payload.texte_brut, db)
    for comp, obligatoire in comps_avec_statut:
        db.add(OffreCompetence(offre_id=offre.id, competence_id=comp.id, obligatoire=obligatoire))

    db.commit()
    db.refresh(offre)

    # Compléter avec les exigences extraites
    exigences = analyseur.extraire_exigences(offre.texte_brut)
    return OffreRead(
        id=offre.id,
        titre=offre.titre,
        entreprise=offre.entreprise,
        texte_brut=offre.texte_brut,
        date_saisie=offre.date_saisie,
        competences=offre.competences,
        exigences=exigences,
    )


@router.get("/", response_model=list[OffreRead])
def lister_offres(
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Liste l'ensemble des offres d'emploi enregistrées."""
    offres = db.query(OffreEmploi).order_by(OffreEmploi.date_saisie.desc()).all()
    resultats = []
    for o in offres:
        resultats.append(
            OffreRead(
                id=o.id,
                titre=o.titre,
                entreprise=o.entreprise,
                texte_brut=o.texte_brut,
                date_saisie=o.date_saisie,
                competences=o.competences,
                exigences=analyseur.extraire_exigences(o.texte_brut),
            )
        )
    return resultats


@router.get("/{offre_id}", response_model=OffreRead)
def get_offre(
    offre_id: int,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Détail complet d'une offre avec compétences et exigences."""
    offre = db.query(OffreEmploi).filter(OffreEmploi.id == offre_id).first()
    if not offre:
        raise HTTPException(status_code=404, detail="Offre introuvable")

    return OffreRead(
        id=offre.id,
        titre=offre.titre,
        entreprise=offre.entreprise,
        texte_brut=offre.texte_brut,
        date_saisie=offre.date_saisie,
        competences=offre.competences,
        exigences=analyseur.extraire_exigences(offre.texte_brut),
    )


@router.put("/{offre_id}", response_model=OffreRead)
def modifier_offre(
    offre_id: int,
    payload: OffreUpdate,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Met à jour une offre d'emploi existante et ré-évalue les compétences requises."""
    offre = db.query(OffreEmploi).filter(OffreEmploi.id == offre_id).first()
    if not offre:
        raise HTTPException(status_code=404, detail="Offre introuvable")

    if payload.titre is not None:
        offre.titre = payload.titre.strip()
    if payload.entreprise is not None:
        offre.entreprise = payload.entreprise.strip()

    if payload.texte_brut is not None:
        nouveau_texte = payload.texte_brut.strip()
        offre.texte_brut = nouveau_texte
        if not offre.entreprise:
            offre.entreprise = analyseur.extraire_entreprise(nouveau_texte)

        # Mettre à jour les compétences associées
        db.query(OffreCompetence).filter(OffreCompetence.offre_id == offre.id).delete()
        comps_avec_statut = analyseur.extraire_competences_avec_statut(nouveau_texte, db)
        for comp, obligatoire in comps_avec_statut:
            db.add(OffreCompetence(offre_id=offre.id, competence_id=comp.id, obligatoire=obligatoire))

    db.commit()
    db.refresh(offre)

    return OffreRead(
        id=offre.id,
        titre=offre.titre,
        entreprise=offre.entreprise,
        texte_brut=offre.texte_brut,
        date_saisie=offre.date_saisie,
        competences=offre.competences,
        exigences=analyseur.extraire_exigences(offre.texte_brut),
    )


@router.delete("/{offre_id}", status_code=status.HTTP_204_NO_CONTENT)
def supprimer_offre(
    offre_id: int,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Supprime une offre d'emploi et ses analyses associées en cascade."""
    offre = db.query(OffreEmploi).filter(OffreEmploi.id == offre_id).first()
    if not offre:
        raise HTTPException(status_code=404, detail="Offre introuvable")

    db.delete(offre)
    db.commit()
