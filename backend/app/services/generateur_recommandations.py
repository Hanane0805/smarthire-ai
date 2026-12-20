"""GenerateurRecommandations — pistes d'amélioration à partir des écarts."""

from typing import List
from app.models.analyse import Analyse, DetailCritere, Recommandation
from app.services.llm_client import LLMClient


class GenerateurRecommandations:
    """Produit des recommandations d'amélioration du CV et de développement de compétences."""

    def __init__(self):
        self.llm = LLMClient()

    def generer(
        self,
        analyse: Analyse,
        details: List[DetailCritere],
        *,
        cv_texte: str | None = None,
        offre_titre: str | None = None,
    ) -> List[Recommandation]:
        if not details:
            return []

        recommandations = []
        # Compétences non détectées (priorité selon obligatoire)
        non_detectees = [d for d in details if d.statut == "non detectee"]
        partielles = [d for d in details if d.statut == "partielle"]

        for d in non_detectees:
            comp = d.competence or None
            nom = comp.nom if comp else f"compétence #{d.competence_id}"
            priorite = "haute" if d.poids >= 2.0 else "moyenne"
            recommandations.append(Recommandation(
                analyse_id=analyse.id,
                type="competence_a_developper",
                texte=f"La compétence « {nom} » est demandée par l'offre mais absente du CV. "
                      f"Ajoutez des expériences ou formations qui la mettent en valeur.",
                priorite=priorite,
            ))
            recommandations.append(Recommandation(
                analyse_id=analyse.id,
                type="amelioration_cv",
                texte=f"Mettez en avant des projets où vous avez utilisé « {nom} », "
                      f"même de façon transversale (académique, perso, associatif).",
                priorite=priorite,
            ))

        for d in partielles:
            comp = d.competence or None
            nom = comp.nom if comp else f"compétence #{d.competence_id}"
            recommandations.append(Recommandation(
                analyse_id=analyse.id,
                type="amelioration_cv",
                texte=f"« {nom} » semble partiellement couverte. Précisez le contexte, "
                      f"les outils et les résultats obtenus.",
                priorite="moyenne",
            ))

        if not non_detectees and not partielles:
            recommandations.append(Recommandation(
                analyse_id=analyse.id,
                type="amelioration_cv",
                texte="Excellent : toutes les compétences requises sont présentes. "
                      "Vous pouvez axer le CV sur les réalisations et les impacts mesurés.",
                priorite="basse",
            ))

        if self.llm.est_configure() and cv_texte and offre_titre:
            gaps = [
                (d.competence.nom if d.competence else f"#{d.competence_id}")
                for d in (non_detectees + partielles)
            ]
            recs_llm = self.llm.generer_recommandations_enrichies(
                cv_texte=cv_texte,
                offre_titre=offre_titre,
                score=analyse.score,
                gaps=gaps,
            )
            if recs_llm:
                for item in recs_llm:
                    recommandations.append(
                        Recommandation(
                            analyse_id=analyse.id,
                            type=item["type"],
                            texte=f"[Conseil IA] {item['texte']}",
                            priorite=item["priorite"],
                        )
                    )
        return recommandations
