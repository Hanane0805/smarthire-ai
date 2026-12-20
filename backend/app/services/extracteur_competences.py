"""ExtracteurCompetences — détecte et normalise les compétences."""

import re
from typing import List
from sqlalchemy.orm import Session

from app.models.competence import Competence
from app.nlp.normalisation import NormaliseurCompetences


class ExtracteurCompetences:
    """
    Détecte les compétences dans un texte en s'appuyant sur le référentiel
    (noms + synonymes), en privilégiant les expressions les plus spécifiques.
    """

    def __init__(self):
        self.normaliseur = NormaliseurCompetences()

    def extraire_depuis_texte(self, texte: str, db: Session) -> List[Competence]:
        texte_normalise = self.normaliseur.normaliser(texte)
        if not texte_normalise:
            return []

        competences = db.query(Competence).all()
        correspondances = []

        for comp in competences:
            mots_cles = [comp.nom] + (comp.synonymes or [])
            for mot in mots_cles:
                mot_normalise = self.normaliseur.normaliser(mot)
                if not mot_normalise:
                    continue
                suffix_boundary = r"(?!\w)"
                if mot_normalise.endswith(("+", "#")):
                    suffix_boundary = rf"(?![\w{re.escape(mot_normalise[-1])}])"
                pattern = re.compile(
                    rf"(?<!\w){re.escape(mot_normalise)}{suffix_boundary}"
                )
                correspondances.extend(
                    (match.start(), match.end(), comp)
                    for match in pattern.finditer(texte_normalise)
                )

        correspondances.sort(
            key=lambda correspondance: (
                -(correspondance[1] - correspondance[0]),
                correspondance[0],
            )
        )

        plages_retenues = []
        ids_retenus = set()
        for debut, fin, competence in correspondances:
            chevauchement_non_identique = any(
                debut < fin_retenue
                and debut_retenu < fin
                and (debut, fin) != (debut_retenu, fin_retenue)
                for debut_retenu, fin_retenue in plages_retenues
            )
            if chevauchement_non_identique:
                continue

            plages_retenues.append((debut, fin))
            ids_retenus.add(competence.id)

        # Conserver l'ordre des compétences fourni par la requête existante.
        return [competence for competence in competences if competence.id in ids_retenus]
