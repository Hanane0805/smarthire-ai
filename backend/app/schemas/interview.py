"""Schémas Pydantic pour la simulation d'entretien basée sur CV × Offre."""

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


class InterviewCreate(BaseModel):
    cv_id: int
    offre_id: int
    type_entretien: Literal["mixte", "technique", "rh"] = "mixte"
    nb_questions: int = Field(default=5, ge=3, le=10)


class InterviewReponseCreate(BaseModel):
    reponse: str = Field(..., min_length=5, max_length=5000)


class InterviewMessageRead(BaseModel):
    id: int
    ordre: int
    role: str
    contenu: str
    question_index: int | None = None
    note: float | None = None
    date_creation: datetime

    model_config = {"from_attributes": True}


class InterviewSessionRead(BaseModel):
    id: int
    utilisateur_id: int
    cv_id: int
    offre_id: int
    cv_nom: str
    offre_titre: str
    titre: str
    type_entretien: str
    nb_questions: int
    question_courante_index: int
    statut: str
    score_global: float | None = None
    bilan_final: str | None = None
    date_creation: datetime
    date_fin: datetime | None = None
    messages: list[InterviewMessageRead] = []

    model_config = {"from_attributes": True}


class InterviewSessionResume(BaseModel):
    id: int
    cv_id: int
    offre_id: int
    cv_nom: str
    offre_titre: str
    titre: str
    type_entretien: str
    nb_questions: int
    question_courante_index: int
    statut: str
    score_global: float | None = None
    date_creation: datetime
    date_fin: datetime | None = None

    model_config = {"from_attributes": True}
