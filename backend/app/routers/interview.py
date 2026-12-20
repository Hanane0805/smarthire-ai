"""Routes API pour la simulation d'entretien basée sur un CV et une offre."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.cv import CV
from app.models.interview import InterviewSession
from app.models.offre import OffreEmploi
from app.models.user import Utilisateur
from app.schemas.interview import (
    InterviewCreate,
    InterviewMessageRead,
    InterviewReponseCreate,
    InterviewSessionRead,
    InterviewSessionResume,
)
from app.services.simulateur_interview import SimulateurInterview

router = APIRouter()
simulateur = SimulateurInterview()


def _serialize_session(session: InterviewSession) -> InterviewSessionRead:
    return InterviewSessionRead(
        id=session.id,
        utilisateur_id=session.utilisateur_id,
        cv_id=session.cv_id,
        offre_id=session.offre_id,
        cv_nom=session.cv.nom_fichier if session.cv else f"CV #{session.cv_id}",
        offre_titre=session.offre.titre if session.offre else f"Offre #{session.offre_id}",
        titre=session.titre,
        type_entretien=session.type_entretien,
        nb_questions=session.nb_questions,
        question_courante_index=session.question_courante_index,
        statut=session.statut,
        score_global=session.score_global,
        bilan_final=session.bilan_final,
        date_creation=session.date_creation,
        date_fin=session.date_fin,
        messages=[InterviewMessageRead.model_validate(m) for m in session.messages],
    )


@router.post(
    "/",
    response_model=InterviewSessionRead,
    status_code=status.HTTP_201_CREATED,
)
def demarrer_interview(
    payload: InterviewCreate,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Démarre une simulation d'entretien basée sur un CV et une offre d'emploi."""
    cv = (
        db.query(CV)
        .filter(CV.id == payload.cv_id, CV.utilisateur_id == current_user.id)
        .first()
    )
    if not cv:
        raise HTTPException(status_code=404, detail="CV introuvable")

    offre = db.query(OffreEmploi).filter(OffreEmploi.id == payload.offre_id).first()
    if not offre or (
        offre.visibilite == "personnelle"
        and offre.proprietaire_id != current_user.id
        and not current_user.est_administrateur()
    ):
        raise HTTPException(status_code=404, detail="Offre introuvable")

    session = simulateur.demarrer(
        cv,
        offre,
        db,
        utilisateur_id=current_user.id,
        type_entretien=payload.type_entretien,
        nb_questions=payload.nb_questions,
    )
    db.commit()
    db.refresh(session)
    return _serialize_session(session)


@router.get("/", response_model=list[InterviewSessionResume])
def lister_interviews(
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Liste les simulations d'entretien de l'utilisateur connecté."""
    sessions = (
        db.query(InterviewSession)
        .filter(InterviewSession.utilisateur_id == current_user.id)
        .order_by(InterviewSession.date_creation.desc())
        .all()
    )
    return [
        InterviewSessionResume(
            id=s.id,
            cv_id=s.cv_id,
            offre_id=s.offre_id,
            cv_nom=s.cv.nom_fichier if s.cv else f"CV #{s.cv_id}",
            offre_titre=s.offre.titre if s.offre else f"Offre #{s.offre_id}",
            titre=s.titre,
            type_entretien=s.type_entretien,
            nb_questions=s.nb_questions,
            question_courante_index=s.question_courante_index,
            statut=s.statut,
            score_global=s.score_global,
            date_creation=s.date_creation,
            date_fin=s.date_fin,
        )
        for s in sessions
    ]


@router.get("/{session_id}", response_model=InterviewSessionRead)
def get_interview(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Récupère une simulation d'entretien avec tout son historique de messages."""
    session = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.id == session_id,
            InterviewSession.utilisateur_id == current_user.id,
        )
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Simulation d'entretien introuvable")
    return _serialize_session(session)


@router.post("/{session_id}/repondre", response_model=InterviewSessionRead)
def repondre_interview(
    session_id: int,
    payload: InterviewReponseCreate,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Envoie une réponse du candidat et reçoit l'évaluation + question suivante."""
    session = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.id == session_id,
            InterviewSession.utilisateur_id == current_user.id,
        )
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Simulation d'entretien introuvable")
    if session.statut == "termine":
        raise HTTPException(
            status_code=400,
            detail="Cette simulation d'entretien est déjà terminée",
        )

    simulateur.traiter_reponse(session, payload.reponse, db)
    db.commit()
    db.refresh(session)
    return _serialize_session(session)


@router.post("/{session_id}/terminer", response_model=InterviewSessionRead)
def terminer_interview(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Clôture une simulation d'entretien en cours et calcule le bilan final."""
    session = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.id == session_id,
            InterviewSession.utilisateur_id == current_user.id,
        )
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Simulation d'entretien introuvable")

    simulateur.terminer_session(session, db)
    db.commit()
    db.refresh(session)
    return _serialize_session(session)


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def supprimer_interview(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Supprime une simulation d'entretien."""
    session = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.id == session_id,
            InterviewSession.utilisateur_id == current_user.id,
        )
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Simulation d'entretien introuvable")
    db.delete(session)
    db.commit()
