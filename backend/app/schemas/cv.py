"""Schémas Pydantic pour les CV."""

from datetime import datetime
from pydantic import BaseModel, Field
from app.schemas.competence import CompetenceRead


class CVCreate(BaseModel):
    """Réponse attendue après envoi d'un PDF (le PDF est multipart/form-data)."""


class CVUpdate(BaseModel):
    nom_fichier: str = Field(..., min_length=1, max_length=255)


class ElementCVRead(BaseModel):
    id: int
    type: str  # experience | formation | certification
    intitule: str
    organisme: str | None = None
    periode: str | None = None
    description: str | None = None

    model_config = {"from_attributes": True}


class CVRead(BaseModel):
    id: int
    utilisateur_id: int
    nom_fichier: str
    texte_brut: str | None = None
    date_import: datetime
    elements: list[ElementCVRead] = []
    competences: list[CompetenceRead] = []

    model_config = {"from_attributes": True}
