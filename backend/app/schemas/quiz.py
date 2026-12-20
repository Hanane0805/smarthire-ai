"""Schémas Pydantic pour la génération et la correction de quiz CV × Offre."""

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


class QuizCreate(BaseModel):
    cv_id: int
    offre_id: int
    nb_questions: int = Field(default=6, ge=3, le=15)
    difficulte: Literal["debutant", "intermediaire", "avance", "adaptatif"] = "adaptatif"


class QuizReponseItem(BaseModel):
    question_id: int
    choix_index: int = Field(..., ge=0, le=3)


class QuizSubmit(BaseModel):
    reponses: list[QuizReponseItem] = Field(..., min_length=1)


class QuizQuestionRead(BaseModel):
    id: int
    ordre: int
    competence_nom: str | None = None
    statut_cv: str | None = None
    categorie: str
    difficulte: str
    enonce: str
    options: list[str]
    reponse_utilisateur_index: int | None = None
    est_correcte: bool | None = None
    bonne_reponse_index: int | None = None
    explication: str | None = None

    model_config = {"from_attributes": True}


class QuizSessionRead(BaseModel):
    id: int
    utilisateur_id: int
    cv_id: int
    offre_id: int
    cv_nom: str
    offre_titre: str
    titre: str
    difficulte: str
    nb_questions: int
    score: float | None = None
    nb_bonnes_reponses: int
    statut: str
    resume_feedback: str | None = None
    date_creation: datetime
    date_completion: datetime | None = None
    questions: list[QuizQuestionRead] = []

    model_config = {"from_attributes": True}


class QuizSessionResume(BaseModel):
    id: int
    cv_id: int
    offre_id: int
    cv_nom: str
    offre_titre: str
    titre: str
    difficulte: str
    nb_questions: int
    score: float | None = None
    nb_bonnes_reponses: int
    statut: str
    date_creation: datetime
    date_completion: datetime | None = None

    model_config = {"from_attributes": True}
