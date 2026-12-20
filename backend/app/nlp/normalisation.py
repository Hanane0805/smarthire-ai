"""Normalisation lexicale des compétences."""

import re
import unicodedata
from typing import List


class NormaliseurCompetences:
    """
    Normalise la casse, les accents et les espaces sans supprimer la ponctuation
    significative des noms de technologies.
    """

    def normaliser(self, terme: str) -> str:
        if not terme:
            return terme
        sans_cesure = re.sub(r"(?<=\w)-[ \t]*\r?\n[ \t]*(?=\w)", " ", terme)
        decomposed = unicodedata.normalize("NFKD", sans_cesure.casefold())
        sans_accents = "".join(
            caractere
            for caractere in decomposed
            if not unicodedata.combining(caractere)
        )
        return " ".join(sans_accents.split())

    def desaccentuer(self, terme: str) -> str:
        decomposed = unicodedata.normalize("NFD", terme)
        return "".join(
            caractere
            for caractere in decomposed
            if not unicodedata.combining(caractere)
        )

    def correspond(self, terme_a: str, terme_b: str) -> bool:
        """Comparaison insensible à la casse et aux accents."""
        return self.normaliser(terme_a) == self.normaliser(terme_b)

    def dedupliquer(self, termes: List[str]) -> List[str]:
        """Supprime les doublons après normalisation."""
        vus = set()
        result = []
        for t in termes:
            n = self.normaliser(t)
            if n not in vus:
                vus.add(n)
                result.append(t.strip())
        return result
