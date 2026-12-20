"""Schémas Pydantic pour le référentiel de compétences."""

from pydantic import BaseModel, Field


class CompetenceCreate(BaseModel):
    nom: str = Field(..., min_length=2, max_length=200)
    categorie: str = Field("technique", pattern="^(technique|transversale)$")
    synonymes: list[str] = []


class CompetenceUpdate(BaseModel):
    nom: str | None = None
    categorie: str | None = Field(None, pattern="^(technique|transversale)$")
    synonymes: list[str] | None = None


class CompetenceRead(BaseModel):
    id: int
    nom: str
    categorie: str
    synonymes: list[str] = []

    model_config = {"from_attributes": True}
