#!/usr/bin/env python3
"""Charge le référentiel de compétences initial dans la base."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.database import SessionLocal
from app.models.competence import Competence
from app.nlp.referentiel import REFERENTIEL_INITIAL


def seed():
    db = SessionLocal()
    try:
        nb_ajoutees = 0
        for nom, categorie, synonymes in REFERENTIEL_INITIAL:
            existing = db.query(Competence).filter(Competence.nom == nom).first()
            if existing:
                continue
            c = Competence(nom=nom, categorie=categorie, synonymes=synonymes)
            db.add(c)
            nb_ajoutees += 1
        db.commit()
        print(f"Référentiel chargé : {nb_ajoutees} compétences ajoutées.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
