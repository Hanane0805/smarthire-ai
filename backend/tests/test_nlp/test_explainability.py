"""Tests for transient explanations of CV-to-offer matching."""

from types import SimpleNamespace

import pytest

from app.models.analyse import DetailCritere
from app.models.competence import Competence, OffreCompetence
from app.nlp.embeddings import EmbeddingsManager
from app.schemas.analyse import DetailCritereRead
from app.services.calculateur_score import CalculateurScore


class FakeQuery:
    def __init__(self, model, competence, offer_competence):
        self.model = model
        self.competence = competence
        self.offer_competence = offer_competence

    def filter(self, *_conditions):
        return self

    def all(self):
        if self.model is OffreCompetence:
            return [self.offer_competence]
        return []

    def first(self):
        if self.model is Competence:
            return self.competence
        return None


class FakeSession:
    def __init__(self, competence, offer_competence):
        self.competence = competence
        self.offer_competence = offer_competence

    def query(self, model):
        return FakeQuery(model, self.competence, self.offer_competence)


def _calculer(comp_cv, texte_cv, monkeypatch, similarite=None, candidat=None):
    competence_offre = Competence(
        id=10, nom="Python", categorie="technique", synonymes=["py"]
    )
    association = OffreCompetence(
        offre_id=20, competence_id=10, obligatoire=True
    )
    cv = SimpleNamespace(
        competences=comp_cv,
        elements=[],
        texte_brut=texte_cv,
    )
    offre = SimpleNamespace(id=20, texte_brut="Python")
    calculateur = CalculateurScore()
    monkeypatch.setattr(
        calculateur.extracteur,
        "extraire_depuis_texte",
        lambda *_args, **_kwargs: [],
    )

    if similarite is not None:
        monkeypatch.setattr(
            EmbeddingsManager,
            "max_similarite_avec_candidats",
            lambda *_args, **_kwargs: (similarite, candidat),
        )

    return calculateur.calculer(
        cv, offre, FakeSession(competence_offre, association)
    )


def test_correspondance_exacte_conserve_la_competence_du_cv(monkeypatch):
    competence_cv = Competence(
        id=1, nom="Python", categorie="technique", synonymes=[]
    )

    score, details = _calculer(
        [competence_cv],
        "Expérience confirmée en Python.",
        monkeypatch,
    )

    assert score == 100
    assert details[0].statut == "presente"
    assert details[0].similarite == 1.0
    assert details[0].meilleur_candidat == "Python"


@pytest.mark.parametrize(
    ("similarite", "statut", "score", "candidat"),
    [
        (0.82, "partielle", 82, "développement de scripts Python"),
        (0.31, "non detectee", 0, "notions de Python"),
    ],
)
def test_correspondance_semantique_conserve_le_meilleur_candidat(
    monkeypatch, similarite, statut, score, candidat
):
    score_calcule, details = _calculer(
        [],
        "Expérience en développement de scripts et automatisation logicielle.",
        monkeypatch,
        similarite=similarite,
        candidat=candidat,
    )

    assert score_calcule == score
    assert details[0].statut == statut
    assert details[0].similarite == round(similarite, 2)
    assert details[0].meilleur_candidat == candidat


def test_absence_de_candidat_conserve_le_comportement_non_detecte(monkeypatch):
    score, details = _calculer([], "", monkeypatch)

    assert score == 0
    assert details[0].statut == "non detectee"
    assert details[0].similarite == 0
    assert details[0].meilleur_candidat is None


def test_meilleur_candidat_est_optionnel_et_non_persistant():
    competence = Competence(
        id=10, nom="Python", categorie="technique", synonymes=[]
    )
    detail = DetailCritere(
        competence_id=10,
        statut="partielle",
        similarite=0.82,
        poids=2.0,
    )
    detail.competence = competence
    detail.meilleur_candidat = "développement de scripts Python"

    response = DetailCritereRead.model_validate(detail)

    assert response.meilleur_candidat == "développement de scripts Python"
    assert "meilleur_candidat" not in DetailCritere.__table__.columns
