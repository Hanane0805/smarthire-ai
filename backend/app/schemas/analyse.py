"""Schémas Pydantic pour les analyses et résultats."""

from datetime import datetime
from pydantic import BaseModel, Field


class AnalyseCreate(BaseModel):
    cv_id: int
    offre_id: int


class DetailCritereRead(BaseModel):
    competence_id: int
    competence_nom: str
    statut: str  # presente | partielle | non detectee
    similarite: float
    poids: float
    meilleur_candidat: str | None = None
    obligatoire: bool = True

    model_config = {"from_attributes": True}


class RecommandationRead(BaseModel):
    id: int
    type: str  # amelioration_cv | competence_a_developper
    texte: str
    priorite: str  # haute | moyenne | basse

    model_config = {"from_attributes": True}


class AnalyseRead(BaseModel):
    id: int
    utilisateur_id: int
    cv_id: int
    offre_id: int
    score: float
    version_modele: str
    date_analyse: datetime
    details: list[DetailCritereRead] = []
    recommandations: list[RecommandationRead] = []

    model_config = {"from_attributes": True}


class AnalyseResume(BaseModel):
    """Version courte pour la liste d'historique."""
    id: int
    cv_nom: str
    offre_titre: str
    score: float
    date_analyse: datetime

    model_config = {"from_attributes": True}
