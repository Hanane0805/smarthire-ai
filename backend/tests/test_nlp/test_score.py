"""Tests du calculateur de score et similarité vectorielle."""

import pytest

from app.nlp.embeddings import EmbeddingsUnavailableError, EmbeddingsManager
from app.models.cv import CV
from app.models.offre import OffreEmploi
from app.models.competence import Competence, OffreCompetence
from app.models.analyse import Analyse
from app.services.calculateur_score import (
    CalculateurScore,
    NoCriteriaAvailableError,
)
from app.services.generateur_recommandations import GenerateurRecommandations


def test_score_formule_base():
    """Vérifie la formule Score = 100 * Σ(w_i * s_i) / Σ(w_i)."""
    poids = [2.0, 2.0, 1.0]  # 2 obligatoires + 1 souhaitée
    similarites = [1.0, 1.0, 0.0]  # trouvées trouvées non détectée
    somme_ponderee = sum(p * s for p, s in zip(poids, similarites))
    somme_poids = sum(poids)
    score = 100 * somme_ponderee / somme_poids
    assert score == 80.0


def test_score_tout_present():
    poids = [2.0, 2.0, 1.0]
    similarites = [1.0, 1.0, 1.0]
    score = 100 * sum(p * s for p, s in zip(poids, similarites)) / sum(poids)
    assert score == 100.0


def test_score_aucune_competence():
    poids = [2.0, 2.0, 1.0]
    similarites = [0.0, 0.0, 0.0]
    score = 100 * sum(p * s for p, s in zip(poids, similarites)) / sum(poids)
    assert score == 0.0


def test_calculateur_score_utilise_les_scores_semantiques(db_session, monkeypatch):
    # 1. Compétences en base
    comp_py = Competence(nom="Python", categorie="technique", synonymes=["py"])
    comp_ml = Competence(nom="Machine Learning", categorie="technique", synonymes=["apprentissage automatique"])
    comp_k8s = Competence(nom="Kubernetes", categorie="technique", synonymes=["k8s"])
    db_session.add_all([comp_py, comp_ml, comp_k8s])
    db_session.commit()

    # 2. CV avec Python et une phrase sur le machine learning
    cv = CV(
        utilisateur_id=1,
        nom_fichier="cv_test.pdf",
        texte_brut="Développeur avec 4 ans d'expérience en Python. Réalisation de pipelines de données et apprentissage automatique.",
    )
    db_session.add(cv)

    # 3. Offre requérant Python (obligatoire), Machine Learning (souhaité), Kubernetes (obligatoire)
    offre = OffreEmploi(
        titre="Data Engineer",
        entreprise="CloudCorp",
        texte_brut="Recherche Data Engineer maîtrisant Python et Kubernetes. Machine Learning est un atout.",
    )
    db_session.add(offre)
    db_session.commit()

    db_session.add(OffreCompetence(offre_id=offre.id, competence_id=comp_py.id, obligatoire=True))
    db_session.add(OffreCompetence(offre_id=offre.id, competence_id=comp_ml.id, obligatoire=False))
    db_session.add(OffreCompetence(offre_id=offre.id, competence_id=comp_k8s.id, obligatoire=True))
    db_session.commit()

    appels_semantiques = []

    def calculer_similarite(cible, candidats):
        appels_semantiques.append((cible, candidats))
        return 0.42, candidats[0]

    monkeypatch.setattr(
        EmbeddingsManager, "max_similarite_avec_candidats", calculer_similarite
    )
    calculateur = CalculateurScore()
    score, details = calculateur.calculer(cv, offre, db_session)

    assert 0.0 < score < 100.0
    assert len(details) == 3
    assert appels_semantiques

    detail_py = next(d for d in details if d.competence_id == comp_py.id)
    assert detail_py.statut == "presente"
    assert detail_py.similarite == 1.0

    detail_k8s = next(d for d in details if d.competence_id == comp_k8s.id)
    assert detail_k8s.statut == "non detectee"


def test_calculateur_score_ne_masque_pas_une_panne_des_embeddings(
    db_session, monkeypatch
):
    competence = Competence(nom="Kubernetes", categorie="technique")
    cv = CV(
        utilisateur_id=1,
        nom_fichier="cv_test.pdf",
        texte_brut="Expérience professionnelle en déploiement d'applications cloud.",
    )
    offre = OffreEmploi(
        titre="Ingénieur plateforme",
        entreprise="CloudCorp",
        texte_brut="Recherche une expérience de Kubernetes.",
    )
    db_session.add_all([competence, cv, offre])
    db_session.commit()
    db_session.add(
        OffreCompetence(
            offre_id=offre.id,
            competence_id=competence.id,
            obligatoire=True,
        )
    )
    db_session.commit()

    def embeddings_indisponibles(*args, **kwargs):
        raise EmbeddingsUnavailableError("modèle indisponible")

    monkeypatch.setattr(
        EmbeddingsManager,
        "max_similarite_avec_candidats",
        embeddings_indisponibles,
    )

    with pytest.raises(EmbeddingsUnavailableError, match="modèle indisponible"):
        CalculateurScore().calculer(cv, offre, db_session)


def test_calculateur_score_signale_une_offre_sans_criteres_exploitables(db_session):
    competence = Competence(nom="Python", categorie="technique")
    cv = CV(
        utilisateur_id=1,
        nom_fichier="cv_test.pdf",
        texte_brut="Expérience professionnelle en gestion de projets.",
    )
    offre = OffreEmploi(
        titre="Responsable de projet",
        entreprise="Entreprise test",
        texte_brut="Nous recherchons une personne expérimentée pour notre équipe.",
    )
    db_session.add_all([competence, cv, offre])
    db_session.commit()

    with pytest.raises(NoCriteriaAvailableError, match="Aucun critère exploitable"):
        CalculateurScore().calculer(cv, offre, db_session)


def test_generateur_recommandations_ne_traite_pas_une_liste_vide_comme_un_succes():
    recommandations = GenerateurRecommandations().generer(Analyse(), [])

    assert recommandations == []
