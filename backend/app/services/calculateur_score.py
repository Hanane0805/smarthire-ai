"""CalculateurScore — similarité sémantique vectorielle et score de correspondance CV-Offre."""

import re
from typing import Tuple, List
from sqlalchemy.orm import Session

from app.models.cv import CV
from app.models.offre import OffreEmploi
from app.models.competence import Competence, OffreCompetence
from app.models.analyse import DetailCritere
from app.services.extracteur_competences import ExtracteurCompetences
from app.nlp.embeddings import EmbeddingsManager
from app.config import settings


class NoCriteriaAvailableError(RuntimeError):
    """Raised when an offer yields no criteria that can be scored."""


class CalculateurScore:
    """
    Calcule le score de correspondance explicable entre un CV et une offre d'emploi.

    Formule (Cahier des charges section 8) :
        Score = 100 * Σ(w_i * s_i) / Σ(w_i)
        w_i = 2.0 si obligatoire, 1.0 si souhaitée.
        s_i = 1.0 si trouvée explicitement, similarité cosinus si >= seuil, 0 sinon.
    """

    def __init__(self):
        self.extracteur = ExtracteurCompetences()

    def calculer(self, cv: CV, offre: OffreEmploi, db: Session) -> Tuple[float, List[DetailCritere]]:
        # 1. Récupération des compétences du CV
        comp_cv = list(cv.competences) if hasattr(cv, "competences") and cv.competences else []
        if not comp_cv:
            comp_cv = self.extracteur.extraire_depuis_texte(cv.texte_brut or "", db)

        comp_cv_noms = {c.nom.lower(): c for c in comp_cv}

        # 2. Construction des candidats textuels du CV pour l'analyse sémantique
        candidats_cv: List[str] = [c.nom for c in comp_cv]
        for c in comp_cv:
            if c.synonymes:
                candidats_cv.extend(c.synonymes)

        # Ajout des éléments du CV (intitulés de postes, formations, projets)
        if hasattr(cv, "elements") and cv.elements:
            for elem in cv.elements:
                if elem.intitule:
                    candidats_cv.append(elem.intitule)
                if elem.description:
                    # Découpage en phrases courtes
                    for phrase in re.split(r"[\n;•\-]", elem.description):
                        p = phrase.strip()
                        if 10 <= len(p) <= 120:
                            candidats_cv.append(p)
        elif cv.texte_brut:
            for phrase in re.split(r"[\n;•\-]", cv.texte_brut):
                p = phrase.strip()
                if 10 <= len(p) <= 120:
                    candidats_cv.append(p)

        # 3. Compétences exigées par l'offre
        offres_comps = (
            db.query(OffreCompetence)
            .filter(OffreCompetence.offre_id == offre.id)
            .all()
        )
        if not offres_comps:
            # Fallback si pas encore extrait en base
            from app.services.analyseur_offre import AnalyseurOffre
            analyseur = AnalyseurOffre()
            comps_statut = analyseur.extraire_competences_avec_statut(offre.texte_brut or "", db)
            offres_comps = [
                OffreCompetence(offre_id=offre.id, competence_id=c.id, obligatoire=obl)
                for c, obl in comps_statut
            ]

        # 4. Calcul du score et classification (Présente / Partielle / Non détectée)
        somme_ponderee = 0.0
        somme_poids = 0.0
        details: List[DetailCritere] = []
        seuil = getattr(settings, "similarity_threshold", 0.60)

        for oc in offres_comps:
            comp = db.query(Competence).filter(Competence.id == oc.competence_id).first()
            if not comp:
                continue

            poids = 2.0 if oc.obligatoire else 1.0  # obligatoire > souhaité

            # A. Correspondance explicite directe (nom ou synonyme exact)
            mots_cles = [comp.nom.lower()] + [s.lower() for s in (comp.synonymes or [])]
            trouvee_exacte = any(m in comp_cv_noms for m in mots_cles)
            meilleur_candidat = None

            if trouvee_exacte:
                competence_cv = next(
                    comp_cv_noms[m] for m in mots_cles if m in comp_cv_noms
                )
                meilleur_candidat = competence_cv.nom
                statut = "presente"
                similarite = 1.0
                valeur_s = 1.0
            else:
                # B. Comparaison sémantique vectorielle via SentenceTransformers
                max_sim = 0.0
                if candidats_cv:
                    max_sim, meilleur_candidat = EmbeddingsManager.max_similarite_avec_candidats(
                        comp.nom, candidats_cv
                    )

                if max_sim >= seuil:
                    statut = "partielle"
                    similarite = round(max_sim, 2)
                    valeur_s = similarite
                else:
                    statut = "non detectee"
                    similarite = round(max_sim, 2)  # valeur indicative explicative
                    valeur_s = 0.0

            somme_ponderee += poids * valeur_s
            somme_poids += poids

            detail = DetailCritere(
                competence_id=comp.id,
                statut=statut,
                similarite=similarite,
                poids=poids,
            )
            detail.competence = comp
            detail.meilleur_candidat = meilleur_candidat
            details.append(detail)

        if not details:
            raise NoCriteriaAvailableError(
                "Aucun critère exploitable n'a été extrait de l'offre."
            )

        # Calcul final selon la formule
        score = 100 * somme_ponderee / somme_poids
        score_arrondi = round(score, 2)

        # Tri : présentes d'abord, puis partielles, puis non détectées
        ordre_statut = {"presente": 0, "partielle": 1, "non detectee": 2}
        details.sort(key=lambda d: (ordre_statut.get(d.statut, 3), -d.poids))

        return score_arrondi, details
