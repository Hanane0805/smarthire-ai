"""Schémas Pydantic pour l'authentification et les utilisateurs."""

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, EmailStr, Field


class UtilisateurBase(BaseModel):
    nom: str = Field(..., min_length=2, max_length=150)
    email: EmailStr


class UtilisateurCreate(UtilisateurBase):
    mot_de_passe: str = Field(..., min_length=8, max_length=128)
    role: Literal["candidat"] = "candidat"


class UtilisateurLogin(BaseModel):
    email: EmailStr
    mot_de_passe: str


class UtilisateurRead(UtilisateurBase):
    id: int
    role: str
    date_creation: datetime

    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    utilisateur: UtilisateurRead


class TokenData(BaseModel):
    email: str | None = None
    role: str | None = None


class UtilisateurUpdate(BaseModel):
    nom: str | None = Field(None, min_length=2, max_length=150)
    email: EmailStr | None = None


class MotDePasseUpdate(BaseModel):
    ancien_mot_de_passe: str
    nouveau_mot_de_passe: str = Field(..., min_length=8, max_length=128)


class UtilisateurAdminUpdate(BaseModel):
    role: str | None = Field(None, pattern="^(candidat|administrateur|recruteur)$")
    actif: bool | None = None
