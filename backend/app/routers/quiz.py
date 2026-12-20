"""Routes API pour les quiz générés à partir d'un CV et d'une offre."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.cv import CV
from app.models.offre import OffreEmploi
from app.models.quiz import QuizSession
from app.models.user import Utilisateur
from app.schemas.quiz import (
    QuizCreate,
    QuizQuestionRead,
    QuizSessionRead,
    QuizSessionResume,
    QuizSubmit,
)
from app.services.generateur_quiz import GenerateurQuiz

router = APIRouter()
generateur_quiz = GenerateurQuiz()


def _serialize_quiz(quiz: QuizSession) -> QuizSessionRead:
    est_termine = quiz.statut == "termine"
    questions = [
        QuizQuestionRead(
            id=q.id,
            ordre=q.ordre,
            competence_nom=q.competence_nom,
            statut_cv=q.statut_cv,
            categorie=q.categorie,
            difficulte=q.difficulte,
            enonce=q.enonce,
            options=q.options,
            reponse_utilisateur_index=q.reponse_utilisateur_index,
            est_correcte=q.est_correcte if est_termine else None,
            bonne_reponse_index=q.bonne_reponse_index if est_termine else None,
            explication=q.explication if est_termine else None,
        )
        for q in quiz.questions
    ]
    return QuizSessionRead(
        id=quiz.id,
        utilisateur_id=quiz.utilisateur_id,
        cv_id=quiz.cv_id,
        offre_id=quiz.offre_id,
        cv_nom=quiz.cv.nom_fichier if quiz.cv else f"CV #{quiz.cv_id}",
        offre_titre=quiz.offre.titre if quiz.offre else f"Offre #{quiz.offre_id}",
        titre=quiz.titre,
        difficulte=quiz.difficulte,
        nb_questions=quiz.nb_questions,
        score=quiz.score,
        nb_bonnes_reponses=quiz.nb_bonnes_reponses,
        statut=quiz.statut,
        resume_feedback=quiz.resume_feedback,
        date_creation=quiz.date_creation,
        date_completion=quiz.date_completion,
        questions=questions,
    )


@router.post("/", response_model=QuizSessionRead, status_code=status.HTTP_201_CREATED)
def creer_quiz(
    payload: QuizCreate,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Génère un quiz personnalisé à partir d'un CV et d'une offre d'emploi."""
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

    quiz = generateur_quiz.generer(
        cv,
        offre,
        db,
        utilisateur_id=current_user.id,
        nb_questions=payload.nb_questions,
        difficulte=payload.difficulte,
    )
    db.commit()
    db.refresh(quiz)
    return _serialize_quiz(quiz)


@router.get("/", response_model=list[QuizSessionResume])
def lister_quiz(
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Liste les sessions de quiz de l'utilisateur connecté."""
    quizzes = (
        db.query(QuizSession)
        .filter(QuizSession.utilisateur_id == current_user.id)
        .order_by(QuizSession.date_creation.desc())
        .all()
    )
    return [
        QuizSessionResume(
            id=q.id,
            cv_id=q.cv_id,
            offre_id=q.offre_id,
            cv_nom=q.cv.nom_fichier if q.cv else f"CV #{q.cv_id}",
            offre_titre=q.offre.titre if q.offre else f"Offre #{q.offre_id}",
            titre=q.titre,
            difficulte=q.difficulte,
            nb_questions=q.nb_questions,
            score=q.score,
            nb_bonnes_reponses=q.nb_bonnes_reponses,
            statut=q.statut,
            date_creation=q.date_creation,
            date_completion=q.date_completion,
        )
        for q in quizzes
    ]


@router.get("/{quiz_id}", response_model=QuizSessionRead)
def get_quiz(
    quiz_id: int,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Récupère le détail d'un quiz."""
    quiz = (
        db.query(QuizSession)
        .filter(
            QuizSession.id == quiz_id,
            QuizSession.utilisateur_id == current_user.id,
        )
        .first()
    )
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz introuvable")
    return _serialize_quiz(quiz)


@router.post("/{quiz_id}/soumettre", response_model=QuizSessionRead)
def soumettre_quiz(
    quiz_id: int,
    payload: QuizSubmit,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Soumet les réponses d'un quiz et retourne le score avec les explications."""
    quiz = (
        db.query(QuizSession)
        .filter(
            QuizSession.id == quiz_id,
            QuizSession.utilisateur_id == current_user.id,
        )
        .first()
    )
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz introuvable")
    if quiz.statut == "termine":
        raise HTTPException(status_code=400, detail="Ce quiz a déjà été soumis")

    question_ids = {q.id for q in quiz.questions}
    reponses_map = {}
    for item in payload.reponses:
        if item.question_id not in question_ids:
            raise HTTPException(
                status_code=400,
                detail=f"Question #{item.question_id} n'appartient pas à ce quiz",
            )
        reponses_map[item.question_id] = item.choix_index

    generateur_quiz.evaluer(quiz, reponses_map)
    db.commit()
    db.refresh(quiz)
    return _serialize_quiz(quiz)


@router.delete("/{quiz_id}", status_code=status.HTTP_204_NO_CONTENT)
def supprimer_quiz(
    quiz_id: int,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Supprime une session de quiz."""
    quiz = (
        db.query(QuizSession)
        .filter(
            QuizSession.id == quiz_id,
            QuizSession.utilisateur_id == current_user.id,
        )
        .first()
    )
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz introuvable")
    db.delete(quiz)
    db.commit()
