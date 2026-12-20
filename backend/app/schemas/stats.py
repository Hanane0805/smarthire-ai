"""Schémas Pydantic pour les statistiques et le tableau de bord."""

from pydantic import BaseModel


class CompetenceFreq(BaseModel):
    nom: str
    categorie: str
    frequence: int


class StatsDashboard(BaseModel):
    total_cvs: int
    total_offres: int
    total_analyses: int
    score_moyen: float
    meilleur_score: float
    top_competences: list[CompetenceFreq] = []
