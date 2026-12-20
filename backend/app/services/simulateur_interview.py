"""SimulateurInterview — simulateur d'entretien interactif basé sur CV et offre."""

from __future__ import annotations

from datetime import datetime
import re
from typing import Dict, List, Tuple
from sqlalchemy.orm import Session

from app.models.analyse import Analyse
from app.models.competence import Competence, OffreCompetence
from app.models.cv import CV
from app.models.interview import InterviewMessage, InterviewSession
from app.models.offre import OffreEmploi
from app.nlp.embeddings import EmbeddingsManager, EmbeddingsUnavailableError
from app.services.analyseur_offre import AnalyseurOffre
from app.services.extracteur_competences import ExtracteurCompetences
from app.services.llm_client import LLMClient


_MARQUEURS_STAR = (
    "projet",
    "contexte",
    "situation",
    "objectif",
    "mission",
    "mis en place",
    "développé",
    "conçu",
    "architecture",
    "équipe",
    "résultat",
    "impact",
    "réduit",
    "amélioré",
    "mesuré",
    "production",
    "test",
    "client",
)


class SimulateurInterview:
    """Construit un plan d'entretien personnalisé et évalue chaque réponse candidat."""

    def __init__(self):
        self.extracteur_cv = ExtracteurCompetences()
        self.analyseur_offre = AnalyseurOffre()
        self.llm = LLMClient()

    def demarrer(
        self,
        cv: CV,
        offre: OffreEmploi,
        db: Session,
        *,
        utilisateur_id: int,
        type_entretien: str = "mixte",
        nb_questions: int = 5,
    ) -> InterviewSession:
        """Crée une session d'entretien, son plan de questions et le message d'ouverture."""
        plan = self._construire_plan(
            cv=cv,
            offre=offre,
            db=db,
            utilisateur_id=utilisateur_id,
            type_entretien=type_entretien,
            nb_questions=nb_questions,
        )

        entreprise_txt = f" chez {offre.entreprise}" if offre.entreprise else ""
        session = InterviewSession(
            utilisateur_id=utilisateur_id,
            cv_id=cv.id,
            offre_id=offre.id,
            titre=f"Entretien {offre.titre}{entreprise_txt}",
            type_entretien=type_entretien,
            nb_questions=len(plan),
            question_courante_index=0,
            statut="en_cours",
            plan_questions=plan,
        )
        db.add(session)
        db.flush()

        premiere = plan[0]
        accueil = (
            f"Bonjour ! Bienvenue dans cette simulation d'entretien ({type_entretien}) "
            f"pour le poste « {offre.titre} »{entreprise_txt}, basée sur votre CV « {cv.nom_fichier} ».\n\n"
            f"**Question 1/{len(plan)}** : {premiere['question']}"
        )
        db.add(
            InterviewMessage(
                session_id=session.id,
                ordre=1,
                role="recruteur",
                contenu=accueil,
                question_index=0,
            )
        )
        return session

    def _construire_plan(
        self,
        *,
        cv: CV,
        offre: OffreEmploi,
        db: Session,
        utilisateur_id: int,
        type_entretien: str,
        nb_questions: int,
    ) -> List[Dict]:
        comps_cv = list(cv.competences) if cv.competences else []
        if not comps_cv and cv.texte_brut:
            comps_cv = self.extracteur_cv.extraire_depuis_texte(cv.texte_brut, db)
        noms_cv = {c.nom.lower() for c in comps_cv}

        offres_comps = (
            db.query(OffreCompetence)
            .filter(OffreCompetence.offre_id == offre.id)
            .all()
        )
        if not offres_comps and offre.texte_brut:
            comps_offre = self.analyseur_offre.extraire_competences_avec_statut(
                offre.texte_brut, db
            )
        else:
            comps_offre = []
            for oc in offres_comps:
                comp = db.query(Competence).filter(Competence.id == oc.competence_id).first()
                if comp:
                    comps_offre.append((comp, oc.obligatoire))

        # Dernière analyse pour identifier les écarts exacts
        statuts_analyse: Dict[str, str] = {}
        derniere_analyse = (
            db.query(Analyse)
            .filter(
                Analyse.cv_id == cv.id,
                Analyse.offre_id == offre.id,
                Analyse.utilisateur_id == utilisateur_id,
            )
            .order_by(Analyse.date_analyse.desc())
            .first()
        )
        if derniere_analyse:
            for d in derniere_analyse.details:
                if d.competence:
                    statuts_analyse[d.competence.nom.lower()] = d.statut

        acquises: List[Competence] = []
        manquantes: List[Competence] = []
        transversales: List[Competence] = []

        for comp, _obl in comps_offre:
            key = comp.nom.lower()
            if comp.categorie == "transversale":
                transversales.append(comp)
            statut = statuts_analyse.get(key)
            if statut == "non detectee" or (statut is None and key not in noms_cv):
                manquantes.append(comp)
            else:
                acquises.append(comp)

        experiences = [
            e for e in (cv.elements or []) if e.type == "experience"
        ]

        if self.llm.est_configure():
            plan_llm = self.llm.generer_plan_interview(
                cv_texte=cv.texte_brut or "",
                offre_titre=offre.titre,
                offre_entreprise=offre.entreprise,
                offre_texte=offre.texte_brut or "",
                acquises=[c.nom for c in acquises],
                manquantes=[c.nom for c in manquantes],
                type_entretien=type_entretien,
                nb_questions=nb_questions,
            )
            if plan_llm:
                for idx, item in enumerate(plan_llm):
                    item["index"] = idx
                return plan_llm[:nb_questions]

        exp_ref = (
            experiences[0].intitule
            if experiences
            else (comps_cv[0].nom if comps_cv else cv.nom_fichier)
        )
        exigences = self.analyseur_offre.extraire_exigences(offre.texte_brut or "")
        entreprise_txt = offre.entreprise or "notre équipe"

        plan: List[Dict] = []

        # Q1 : Présentation ancrée sur CV + Offre
        plan.append(
            {
                "index": 0,
                "theme": "presentation",
                "competence": "Parcours & Adéquation",
                "question": (
                    f"Pouvez-vous vous présenter en 2 minutes et expliquer en quoi votre parcours "
                    f"(notamment « {exp_ref[:120]} ») vous prépare au poste de « {offre.titre} » ?"
                ),
                "criteres_attendus": [
                    offre.titre.lower(),
                    *[c.nom.lower() for c in acquises[:3]],
                    "expérience",
                    "projet",
                    "résultat",
                ],
                "piste_reponse": (
                    "Structurez votre réponse en 3 temps : parcours clé, réalisations mesurables "
                    "en lien avec l'offre, et valeur ajoutée pour l'équipe."
                ),
            }
        )

        # Questions techniques sur compétences acquises (CV ∩ Offre)
        if type_entretien in ("mixte", "technique"):
            for comp in acquises:
                if len(plan) >= nb_questions - 1:
                    break
                if comp.categorie == "transversale" and type_entretien == "technique":
                    continue
                syns = [s.lower() for s in (comp.synonymes or [])[:3]]
                plan.append(
                    {
                        "index": len(plan),
                        "theme": "competence_acquise",
                        "competence": comp.nom,
                        "question": (
                            f"Votre CV mentionne « {comp.nom} », une compétence clé pour « {offre.titre} ». "
                            f"Décrivez un projet concret où vous l'avez utilisée : quels choix techniques avez-vous faits, "
                            f"quelles difficultés avez-vous rencontrées et quel a été l'impact final ?"
                        ),
                        "criteres_attendus": [
                            comp.nom.lower(),
                            *syns,
                            "architecture",
                            "problème",
                            "solution",
                            "résultat",
                        ],
                        "piste_reponse": (
                            f"Utilisez la méthode STAR autour de « {comp.nom} » : contexte du projet, "
                            "architecture/outils retenus, arbitrages et indicateurs de succès."
                        ),
                    }
                )

            # Questions sur écarts détectés (compétences de l'offre absentes du CV)
            for comp in manquantes:
                if len(plan) >= nb_questions - 1:
                    break
                syns = [s.lower() for s in (comp.synonymes or [])[:3]]
                plan.append(
                    {
                        "index": len(plan),
                        "theme": "ecart_competence",
                        "competence": comp.nom,
                        "question": (
                            f"L'offre requiert « {comp.nom} », mais cet élément apparaît peu dans votre CV. "
                            f"Quelle est votre compréhension actuelle de « {comp.nom} » et comment comptez-vous "
                            f"monter rapidement en compétence pour répondre aux besoins du poste ?"
                        ),
                        "criteres_attendus": [
                            comp.nom.lower(),
                            *syns,
                            "apprentissage",
                            "pratique",
                            "projet",
                            "transférable",
                        ],
                        "piste_reponse": (
                            f"Soyez transparent sur votre niveau actuel en « {comp.nom} », reliez-le à une "
                            "compétence proche de votre CV et décrivez un plan concret de montée en compétence."
                        ),
                    }
                )

        # Questions RH / comportementales (STAR)
        if type_entretien in ("mixte", "rh"):
            for comp in transversales:
                if len(plan) >= nb_questions - 1:
                    break
                plan.append(
                    {
                        "index": len(plan),
                        "theme": "comportemental",
                        "competence": comp.nom,
                        "question": (
                            f"Sur ce poste, la compétence « {comp.nom} » est importante. "
                            f"Racontez une situation professionnelle ou académique exigeante où vous avez dû "
                            f"la mobiliser et expliquez ce que cela a changé pour l'équipe."
                        ),
                        "criteres_attendus": [
                            comp.nom.lower(),
                            "équipe",
                            "communication",
                            "action",
                            "résultat",
                        ],
                        "piste_reponse": (
                            "Appuyez-vous sur un exemple vécu précis (Situation, Tâche, Action personnelle, Résultat)."
                        ),
                    }
                )

        # Compléter avec les exigences de l'offre si besoin
        idx_ex = 0
        while len(plan) < nb_questions - 1:
            if idx_ex < len(exigences):
                exigence = exigences[idx_ex]
                idx_ex += 1
                q_txt = (
                    f"Une exigence clé de l'offre indique : « {exigence} ». "
                    f"Comment votre expérience vous permet-elle d'y répondre dès les premières semaines ?"
                )
                criteres = [
                    w.lower()
                    for w in re.findall(r"[a-zA-ZÀ-ÿ0-9+#.-]{4,}", exigence)[:5]
                ]
            else:
                idx_ex += 1
                q_txt = (
                    f"Face à une priorité urgente ou un blocage technique sur le poste « {offre.titre} », "
                    f"comment organisez-vous votre diagnostic et la communication avec l'équipe ?"
                )
                criteres = ["diagnostic", "priorité", "équipe", "solution", "délai"]

            plan.append(
                {
                    "index": len(plan),
                    "theme": "mise_en_situation",
                    "competence": "Exigence du poste",
                    "question": q_txt,
                    "criteres_attendus": criteres or ["solution", "équipe", "résultat"],
                    "piste_reponse": (
                        "Montrez votre méthode de travail étape par étape et reliez-la aux attentes de l'offre."
                    ),
                }
            )

        # Dernière question : projection et motivation
        if len(plan) < nb_questions:
            plan.append(
                {
                    "index": len(plan),
                    "theme": "projection",
                    "competence": "Motivation & Projection",
                    "question": (
                        f"Pour conclure, qu'est-ce qui vous motive particulièrement à rejoindre {entreprise_txt} "
                        f"sur ce poste de « {offre.titre} », et quel objectif aimeriez-vous atteindre lors des 3 premiers mois ?"
                    ),
                    "criteres_attendus": [
                        offre.titre.lower(),
                        entreprise_txt.lower(),
                        "objectif",
                        "équipe",
                        "contribution",
                    ],
                    "piste_reponse": (
                        "Reliez vos aspirations professionnelles aux enjeux du poste et proposez un plan d'intégration concret à 90 jours."
                    ),
                }
            )

        for idx, item in enumerate(plan):
            item["index"] = idx
        return plan[:nb_questions]

    def traiter_reponse(
        self,
        session: InterviewSession,
        reponse_texte: str,
        db: Session,
    ) -> InterviewSession:
        """Enregistre la réponse, produit le feedback noté et avance l'entretien."""
        idx = session.question_courante_index
        plan = list(session.plan_questions or [])
        if session.statut == "termine" or idx >= len(plan):
            raise ValueError("La simulation d'entretien est déjà terminée.")

        question_item = plan[idx]
        prochain_ordre = (
            max((m.ordre for m in session.messages), default=0) + 1
        )

        # 1. Message candidat
        msg_candidat = InterviewMessage(
            session_id=session.id,
            ordre=prochain_ordre,
            role="candidat",
            contenu=reponse_texte.strip(),
            question_index=idx,
        )
        db.add(msg_candidat)

        # 2. Évaluation et feedback
        offre_titre = session.offre.titre if session.offre else session.titre
        note, feedback_texte = self._evaluer_reponse(
            reponse_texte,
            question_item,
            offre_titre=offre_titre,
        )
        msg_feedback = InterviewMessage(
            session_id=session.id,
            ordre=prochain_ordre + 1,
            role="feedback",
            contenu=feedback_texte,
            question_index=idx,
            note=note,
        )
        db.add(msg_feedback)

        # 3. Avancement vers question suivante ou clôture
        prochain_idx = idx + 1
        session.question_courante_index = prochain_idx
        db.flush()

        if prochain_idx < len(plan):
            suivante = plan[prochain_idx]
            db.add(
                InterviewMessage(
                    session_id=session.id,
                    ordre=prochain_ordre + 2,
                    role="recruteur",
                    contenu=f"**Question {prochain_idx + 1}/{len(plan)}** : {suivante['question']}",
                    question_index=prochain_idx,
                )
            )
        else:
            self._finaliser_session(session, db, prochain_ordre + 2)

        return session

    def terminer_session(self, session: InterviewSession, db: Session) -> InterviewSession:
        """Clôture manuellement une session en calculant le bilan sur les réponses existantes."""
        if session.statut == "termine":
            return session
        prochain_ordre = max((m.ordre for m in session.messages), default=0) + 1
        self._finaliser_session(session, db, prochain_ordre)
        return session

    def _finaliser_session(
        self,
        session: InterviewSession,
        db: Session,
        ordre_cloture: int,
    ) -> None:
        notes = [
            m.note
            for m in session.messages
            if m.role == "feedback" and m.note is not None
        ]
        score_global = (
            round((sum(notes) / len(notes)) * 10.0, 1) if notes else 0.0
        )
        session.score_global = score_global
        session.statut = "termine"
        session.date_fin = datetime.utcnow()

        if score_global >= 75:
            verdict = "Très bonne préparation : vos réponses sont structurées et alignées avec l'offre."
        elif score_global >= 55:
            verdict = "Bonne base : approfondissez vos exemples concrets (méthode STAR) et chiffres d'impact."
        else:
            verdict = "Préparation à renforcer : détaillez davantage vos réalisations techniques et vos connaissances du poste."

        session.bilan_final = (
            f"Score global de simulation : {score_global:.1f}/100 "
            f"({len(notes)}/{session.nb_questions} questions évaluées). {verdict}"
        )
        db.add(
            InterviewMessage(
                session_id=session.id,
                ordre=ordre_cloture,
                role="recruteur",
                contenu=f"Merci pour cet échange ! **Entretien terminé.**\n\n{session.bilan_final}",
                question_index=None,
            )
        )

    def _evaluer_reponse(
        self,
        reponse: str,
        question_item: Dict,
        *,
        offre_titre: str = "",
    ) -> Tuple[float, str]:
        if self.llm.est_configure():
            res_llm = self.llm.evaluer_reponse_interview(
                question_item=question_item,
                reponse_candidat=reponse,
                offre_titre=offre_titre,
            )
            if res_llm is not None:
                return res_llm

        texte = reponse.strip()
        texte_lower = texte.lower()
        mots = re.findall(r"\w+", texte_lower)
        nb_mots = len(mots)

        # 1. Score de richesse/développement (0 à 3.5 pts)
        if nb_mots >= 45:
            score_longueur = 3.5
        elif nb_mots >= 25:
            score_longueur = 2.7
        elif nb_mots >= 12:
            score_longueur = 1.8
        else:
            score_longueur = 0.8

        # 2. Score structure STAR / concret (0 à 3.0 pts)
        nb_star = sum(1 for m in _MARQUEURS_STAR if m in texte_lower)
        a_chiffre = bool(re.search(r"\d", texte_lower))
        score_star = min(3.0, nb_star * 0.7 + (0.6 if a_chiffre else 0.0))

        # 3. Couverture des critères attendus (0 à 3.5 pts), enrichie par embeddings si dispo
        criteres = [str(c).lower() for c in question_item.get("criteres_attendus", []) if c]
        trouves = [c for c in criteres if c in texte_lower]
        ratio_criteres = (len(trouves) / len(criteres)) if criteres else 0.5
        score_criteres = min(3.5, ratio_criteres * 4.5)

        try:
            sim = EmbeddingsManager.similarite_cosinus(
                texte,
                f"{question_item.get('question', '')} {' '.join(criteres)}",
            )
            score_criteres = max(score_criteres, min(3.5, sim * 4.0))
        except EmbeddingsUnavailableError:
            pass

        note = round(min(10.0, max(1.0, score_longueur + score_star + score_criteres)), 1)

        points_forts: List[str] = []
        ameliorations: List[str] = []

        if nb_mots >= 25:
            points_forts.append("réponse développée")
        else:
            ameliorations.append("développez davantage votre réponse (visez 3-5 phrases structurées)")

        if nb_star >= 2:
            points_forts.append("exemples et actions concrets")
        else:
            ameliorations.append("illustrez par un exemple concret (Situation, Action, Résultat)")

        if trouves:
            points_forts.append(f"mots-clés pertinents abordés ({', '.join(trouves[:3])})")
        else:
            competence = question_item.get("competence", "le sujet demandé")
            ameliorations.append(f"reliez explicitement votre réponse à « {competence} »")

        lignes = [f"**Évaluation ({note}/10)** — Thème : *{question_item.get('competence', 'Général')}*"]
        if points_forts:
            lignes.append(f"- **Points forts** : {', '.join(points_forts)}.")
        if ameliorations:
            lignes.append(f"- **À améliorer** : {', '.join(ameliorations)}.")
        piste = question_item.get("piste_reponse")
        if piste:
            lignes.append(f"- **Conseil recruteur** : {piste}")

        return note, "\n".join(lignes)
