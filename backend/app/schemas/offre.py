"""Schémas Pydantic pour les offres d'emploi."""

from datetime import datetime
from pydantic import BaseModel, Field


class OffreCreate(BaseModel):
    titre: str = Field(..., min_length=3, max_length=300)
    entreprise: str | None = None
    texte_brut: str = Field(..., min_length=50)


class OffreUpdate(BaseModel):
    titre: str | None = Field(None, min_length=3, max_length=300)
    entreprise: str | None = None
    texte_brut: str | None = Field(None, min_length=50)


class OffreCompetenceRead(BaseModel):
    competence_id: int
    nom: str
    categorie: str
    obligatoire: bool

    model_config = {"from_attributes": True}


class OffreRead(OffreCreate):
    id: int
    date_saisie: datetime
    competences: list[OffreCompetenceRead] = []
    exigences: list[str] = []

    model_config = {"from_attributes": True}
