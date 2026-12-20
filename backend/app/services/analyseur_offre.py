"""AnalyseurOffre — extrait les exigences et compétences d'une offre d'emploi."""

import re
from typing import List, Tuple
from sqlalchemy.orm import Session

from app.models.competence import Competence
from app.services.extracteur_competences import ExtracteurCompetences


class AnalyseurOffre:
    """Découpe une offre d'emploi, extrait les exigences et classe les compétences (obligatoires vs souhaitées)."""

    SECTIONS_EXIGENCES = [
        r"profil\s+recherch[ée]",
        r"comp[ée]tences?\s+(?:requises?|attendues?|techniques?|cl[ée]s?)",
        r"pr[ée]-?requis",
        r"vous\s+(?:ma[îi]trisez|avez|disposez)",
        r"ce\s+que\s+nous\s+recherchons",
        r"requirements?",
        r"qualifications?",
        r"missions?\s*(?:et\s+responsabilit[ée]s)?",
    ]

    MOTIFS_SOUHAITE = re.compile(
        r"(?i)\b(?:un\s+plus|atout|appr[ée]ci[ée]e?s?|souhait[ée]e?s?|bonus|id[ée]alement|optionnel(?:le)?s?|facultatif(?:ve)?s?|serait\s+un\s+plus|nice\s+to\s+have|optional|preferred|desirable)\b"
    )
    MOTIFS_OBLIGATOIRE = re.compile(
        r"(?i)\b(?:obligatoire?s?|requis(?:e|es|s)?|indispensable?s?|"
        r"exig[ée]e?s?|n[ée]cessaire?s?|doit|doivent|devez|devra|devront|"
        r"ma[îi]triser|ma[îi]trisez|ma[îi]trise|mandatory|required|essential|must)\b"
    )
    MOTIFS_NEGATION = re.compile(
        r"(?i)(?:\bnon|\bpas(?:\s+(?:un|une|le|la|l['’]))?|"
        r"\bne\s+\w+\s+pas(?:\s+\w+){0,3}|\bn['’]\w+\s+pas(?:\s+\w+){0,3}|"
        r"\bnot(?:\s+(?:a|an))?)\s*$"
    )
    DISTANCE_INDICE = 50

    def __init__(self):
        self.extracteur_competences = ExtracteurCompetences()

    def extraire_exigences(self, texte_offre: str) -> List[str]:
        """Retourne la liste des phrases ou puces identifiées comme exigences clés."""
        if not texte_offre or len(texte_offre.strip()) < 50:
            return []

        blocs = []
        for motif in self.SECTIONS_EXIGENCES:
            match = re.search(
                rf"(?i)(?:^|\n)\s*{motif}\s*[:\n\-](.*?)(?=\n\s*(?:missions?|profil|nous|avantages?|contact|r[ée]mun[ée]ration)s?\s*[:\n\-]|\Z)",
                texte_offre,
                re.DOTALL,
            )
            if match:
                blocs.append(match.group(1))

        # Si aucune section spécifique n'est trouvée, analyser l'ensemble du texte
        if not blocs:
            blocs = [texte_offre]

        phrases = []
        for bloc in blocs:
            for ligne in re.split(r"[\n;•\-]\s*", bloc):
                p = ligne.strip(" •\t-*–")
                if 12 <= len(p) <= 250:
                    phrases.append(p)

        # Déduplication tout en conservant l'ordre
        vus = set()
        uniques = []
        for p in phrases:
            p_norm = p.lower()
            if p_norm not in vus:
                vus.add(p_norm)
                uniques.append(p)
        return uniques

    def extraire_entreprise(self, texte_offre: str) -> str | None:
        """Tente d'extraire le nom de l'entreprise si non renseigné."""
        match = re.search(r"(?im)^\s*(?:entreprise|soci[ée]t[ée]|chez|rejoindre)\s*[:\-]?\s*([A-Za-z0-9][^\n\r]{1,35})", texte_offre)
        if not match:
            match = re.search(r"(?i)\b(?:chez|rejoindre)\s+([A-Z0-9][A-Za-z0-9&.-]{1,30})", texte_offre)
        return match.group(1).strip() if match else None

    def extraire_competences_avec_statut(
        self, texte_offre: str, db: Session
    ) -> List[Tuple[Competence, bool]]:
        """
        Détecte les compétences du référentiel et détermine si elles sont :
        - Obligatoires (True)
        - Souhaitées / Atout (False)

        Seuls les indices explicites et non niés rendent une mention obligatoire.
        Les mentions souhaitées, contradictoires ou ambiguës restent non obligatoires.
        """
        competences_detectees = self.extracteur_competences.extraire_depuis_texte(texte_offre, db)
        resultats: List[Tuple[Competence, bool]] = []

        aliases = {
            comp.id: [comp.nom.lower()] + [s.lower() for s in (comp.synonymes or [])]
            for comp in competences_detectees
        }

        segments_mentions = []
        for segment in self._segments_contexte(texte_offre):
            mentions_segment = set()
            for competence in competences_detectees:
                for alias in aliases[competence.id]:
                    if not alias:
                        continue
                    pattern = re.compile(
                        rf"(?<!\w){re.escape(alias)}(?!\w)", re.IGNORECASE
                    )
                    mentions_segment.update(
                        (competence.id, match.start(), match.end())
                        for match in pattern.finditer(segment)
                    )
            segments_mentions.append((segment, sorted(mentions_segment)))

        for comp in competences_detectees:
            statuts_mentions = []
            for segment, mentions_segment in segments_mentions:
                for competence_id, debut, fin in mentions_segment:
                    if competence_id == comp.id:
                        statut = self._classer_mention(
                            segment, comp.id, debut, fin, mentions_segment
                        )
                        if statut is not None:
                            statuts_mentions.append(statut)

            # En cas de mentions contradictoires, conserver le statut prudent.
            obligatoire = True in statuts_mentions and False not in statuts_mentions
            resultats.append((comp, obligatoire))

        return resultats

    @classmethod
    def _segments_contexte(cls, texte: str) -> List[str]:
        """Sépare les phrases et groupes de ponctuation forte."""
        segments = []
        debut = 0
        separateurs = re.compile(r"[.!?;\n•]+")
        for separateur in separateurs.finditer(texte):
            segment = texte[debut:separateur.start()]
            if segment.strip():
                segments.append(segment)
            debut = separateur.end()
        segment = texte[debut:]
        if segment.strip():
            segments.append(segment)
        return segments

    @classmethod
    def _classer_mention(
        cls,
        segment: str,
        competence_id: int,
        debut_mention: int,
        fin_mention: int,
        mentions: List[Tuple[int, int, int]],
    ) -> bool | None:
        """Classe une mention à partir de l'indice local le plus proche."""
        debut = max(0, debut_mention - cls.DISTANCE_INDICE)
        fin = min(len(segment), fin_mention + cls.DISTANCE_INDICE)
        contexte = segment[debut:fin]

        indices = []
        for est_obligatoire, motif in (
            (True, cls.MOTIFS_OBLIGATOIRE),
            (False, cls.MOTIFS_SOUHAITE),
        ):
            for indice in motif.finditer(contexte):
                prefixe = contexte[max(0, indice.start() - 30):indice.start()]
                suffixe = contexte[indice.end():indice.end() + 16]
                est_nie = bool(cls.MOTIFS_NEGATION.search(prefixe))
                if (
                    est_obligatoire
                    and re.search(r"(?i)\bne\s*$", prefixe)
                    and re.match(r"(?i)\s+pas\b", suffixe)
                ):
                    est_nie = True
                if not est_nie:
                    position_indice = debut + indice.start()
                    distances = {}
                    for autre_id, autre_debut, autre_fin in mentions:
                        if autre_id == competence_id:
                            continue
                        distance_autre = (
                            autre_debut - position_indice
                            if position_indice < autre_debut
                            else position_indice - autre_fin
                            if position_indice > autre_fin
                            else 0
                        )
                        distances[autre_id] = min(
                            distance_autre,
                            distances.get(autre_id, distance_autre),
                        )

                    distance = (
                        debut_mention - position_indice
                        if position_indice < debut_mention
                        else position_indice - fin_mention
                        if position_indice > fin_mention
                        else 0
                    )
                    minimum_autre = min(distances.values(), default=None)
                    mot_indice = indice.group(0).lower()
                    prefixe_indice = contexte[max(0, indice.start() - 16):indice.start()]
                    marqueur_collectif = mot_indice in {
                        "obligatoires",
                        "indispensables",
                        "exigés",
                        "exigées",
                        "nécessaires",
                        "souhaités",
                        "souhaitées",
                        "appréciés",
                        "appréciées",
                        "optionnels",
                        "optionnelles",
                        "facultatifs",
                        "facultatives",
                        "doivent",
                        "devront",
                    } or (
                        mot_indice == "requis"
                        and bool(
                            re.search(
                                r"(?i)\b(?:sont|seront|étaient|restent)\s+$",
                                prefixe_indice,
                            )
                        )
                    )
                    if (
                        minimum_autre is not None
                        and distance > minimum_autre
                        and not marqueur_collectif
                    ):
                        continue
                    if (
                        minimum_autre is not None
                        and distance == minimum_autre
                        and not marqueur_collectif
                    ):
                        continue
                    indices.append((distance, est_obligatoire))

        if not indices:
            return None

        if len({obligatoire for _, obligatoire in indices}) > 1:
            return None

        distance_min = min(distance for distance, _ in indices)
        statuts_proches = {
            obligatoire
            for distance, obligatoire in indices
            if distance == distance_min
        }
        if len(statuts_proches) != 1:
            return None
        return statuts_proches.pop()
