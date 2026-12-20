"""Tests du normaliseur de compétences."""

from app.nlp.normalisation import NormaliseurCompetences


def test_normaliser_casse_et_accents():
    n = NormaliseurCompetences()
    assert n.normaliser("Python") == "python"
    assert n.normaliser("  Machine  Learning ") == "machine learning"
    assert n.normaliser("Développeur") == "developpeur"
    assert n.normaliser("DE\u0301PLOIEMENT\tCONTINU") == "deploiement continu"
    assert n.normaliser("Machine\n   Learning") == "machine learning"
    assert n.normaliser("Machine-\nLearning") == "machine learning"


def test_correspond_synonymes():
    n = NormaliseurCompetences()
    assert n.correspond("Python", "python")
    assert n.correspond("Machine Learning", "machine learning")
    assert n.correspond("Apprentissage", "apprentissage")
    assert not n.correspond("Python", "Java")
    assert n.correspond("Déploiement continu", "deploiement   continu")
    assert n.correspond("C++", "c++")
    assert n.correspond(".NET", ".net")


def test_dedupliquer():
    n = NormaliseurCompetences()
    termes = ["Python", "python", "PYTHON", "Java", "java"]
    result = n.dedupliquer(termes)
    assert len(result) == 2
