"""ExtracteurCV — découpe un CV en sections et éléments (expériences, formations, certifications)."""

import re
from typing import List

from app.models.cv import CV, ElementCV


class ExtracteurCV:
    """Découpe le texte d'un CV en expériences, formations, certifications."""

    SECTIONS = {
        "experience": [
            r"exp[ée]riences?\s*(?:professionnelles?|pertinentes?)?",
            r"parcours\s+professionnel",
            r"stages?\s*(?:et\s+exp[ée]riences?)?",
            r"work\s+experience",
            r"employment\s+history",
        ],
        "formation": [
            r"formations?\s*(?:acad[ée]miques?|initiales?|continues?)?",
            r"[ée]tudes?\s*(?:sup[ée]rieures?)?",
            r"cursus\s*(?:universitaire)?",
            r"dipl[ôo]mes?\s*(?:et\s+formations?)?",
            r"education",
            r"academic\s+background",
        ],
        "certification": [
            r"certifications?\s*(?:professionnelles?)?",
            r"certifi[ée]s?",
            r"badges?\s*(?:et\s+certificats?)?",
            r"licences?\s+et\s+certifications?",
            r"credentials",
        ],
    }

    # Motifs pour détecter une période (ex: 2020-2023, 2022 - Présent, Janvier 2021...)
    PERIODE_PATTERN = re.compile(
        r"((?:(?:janv|f[ée]vr|mars|avr|mai|juin|juil|ao[ûu]t|sept|oct|nov|d[ée]c)[a-z]*\.?\s*)?(?:19|20)\d{2}\s*(?:-|à|au|\/|\bto\b)\s*(?:(?:(?:janv|f[ée]vr|mars|avr|mai|juin|juil|ao[ûu]t|sept|oct|nov|d[ée]c)[a-z]*\.?\s*)?(?:19|20)\d{2}|pr[ée]sent|actuel|aujourd'hui|\bnow\b))",
        re.IGNORECASE,
    )

    def extraire_elements(self, cv: CV) -> List[ElementCV]:
        """Identifie les sections et retourne une liste d'ElementCV."""
        texte = cv.texte_brut or ""
        elements = []

        for type_section, motifs in self.SECTIONS.items():
            for motif in motifs:
                bloc = self._extraire_section(texte, motif)
                if bloc:
                    entrees = self._separer_entrees(bloc)
                    for ligne in entrees:
                        if len(ligne) < 5:
                            continue

                        # Extraction période si présente
                        periode = None
                        match_periode = self.PERIODE_PATTERN.search(ligne)
                        if match_periode:
                            periode = match_periode.group(1).strip()

                        # Extraction organisme / entreprise si format 'Poste chez Entreprise' ou 'Poste - Entreprise'
                        organisme = None
                        match_org = re.search(r"(?:chez|@|\bà\b|\b-\b|\|)\s*([A-Z0-9][\w\s&.-]{2,30})", ligne)
                        if match_org:
                            organisme = match_org.group(1).strip()

                        elements.append(
                            ElementCV(
                                cv_id=cv.id,
                                type=type_section,
                                intitule=ligne[:250].strip(),
                                organisme=organisme,
                                periode=periode,
                                description=ligne.strip(),
                            )
                        )
                    # Si une section a matché, on ne re-match pas le même type avec un autre synonyme
                    if elements:
                        break

        return elements

    def _extraire_section(self, texte: str, motif: str) -> str:
        """Trouve le bloc de texte sous le titre de section jusqu'au titre suivant ou fin."""
        # Un titre de section est souvent en début de ligne, suivi de deux points ou saut de ligne
        pattern = rf"(?i)(?:^|\n)\s*{motif}\s*[:\n\-](.*?)(?=\n\s*(?:exp[ée]rience|formation|[ée]tude|certification|comp[ée]tence|langue|projet|centres?\s+d['’]int[ée]r[êe]t|loisir)s?\s*[:\n\-]|\Z)"
        match = re.search(pattern, texte, re.DOTALL)
        if match:
            return match.group(1).strip()
        # Fallback : recherche moins stricte
        fallback_pattern = rf"(?i){motif}[\s:.\-]*(.*?)(?:\n\s*\n\s*\n|\Z)"
        match_fb = re.search(fallback_pattern, texte, re.DOTALL)
        return match_fb.group(1).strip() if match_fb else ""

    def _separer_entrees(self, bloc: str) -> List[str]:
        """Découpe un bloc de section en entrées distinctes (puces, sauts de ligne, etc.)."""
        # Séparer par puces ou par retours à la ligne
        lignes = [l.strip(" •\t-*–") for l in bloc.split("\n") if l.strip(" •\t-*–")]
        return [l for l in lignes if len(l) >= 6]
