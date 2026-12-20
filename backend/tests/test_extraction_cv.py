"""Tests d'extraction et de persistance des sections et compétences de CV."""

import io
from pypdf import PdfWriter
from app.models.cv import CV
from app.models.user import Utilisateur
from app.models.competence import Competence
from app.nlp.referentiel import REFERENTIEL_INITIAL
from app.services.extracteur_cv import ExtracteurCV
from app.services.extracteur_competences import ExtracteurCompetences
from app.core.security import hash_password, create_access_token


def test_extracteur_cv_sections():
    texte_cv = """
    Alice Dupont
    Ingénieur en Intelligence Artificielle

    EXPÉRIENCES PROFESSIONNELLES :
    • Data Scientist chez TechCorp (2022 - 2024)
    Développement d'algorithmes de machine learning et pipelines de données avec Python et SQL.
    • Stagiaire Machine Learning chez StartupLab (Janvier 2021 - Décembre 2021)
    Entraînement de modèles de deep learning avec PyTorch et Docker.

    FORMATIONS :
    • Master Informatique & Data Science à Université de Paris (2019 - 2021)
    • Licence Informatique (2016 - 2019)

    CERTIFICATIONS :
    • AWS Certified Solutions Architect (2023)
    • TensorFlow Developer Certificate
    """

    cv = CV(id=1, utilisateur_id=1, nom_fichier="cv.pdf", texte_brut=texte_cv)
    extracteur = ExtracteurCV()
    elements = extracteur.extraire_elements(cv)

    assert len(elements) > 0
    types = {e.type for e in elements}
    assert "experience" in types
    assert "formation" in types
    assert "certification" in types

    exp_elems = [e for e in elements if e.type == "experience"]
    assert any("TechCorp" in e.intitule for e in exp_elems)


def test_extracteur_competences_detection(db_session):
    # Ajouter des compétences au référentiel
    db_session.add(Competence(nom="Python", categorie="technique", synonymes=["py"]))
    db_session.add(Competence(nom="Machine Learning", categorie="technique", synonymes=["ml", "apprentissage automatique"]))
    db_session.add(Competence(nom="Docker", categorie="technique", synonymes=["conteneurs"]))
    db_session.commit()

    texte = "Développeuse Python spécialisée en Machine Learning et conteneurs Docker."
    extracteur = ExtracteurCompetences()
    trouvees = extracteur.extraire_depuis_texte(texte, db_session)

    noms = {c.nom for c in trouvees}
    assert "Python" in noms
    assert "Machine Learning" in noms
    assert "Docker" in noms


def test_extracteur_competences_normalise_accents_espaces_et_ponctuation(db_session):
    competences = [
        Competence(nom="CI/CD", categorie="technique", synonymes=["déploiement continu"]),
        Competence(nom="C++", categorie="technique", synonymes=["cpp"]),
        Competence(nom=".NET", categorie="technique", synonymes=["dotnet"]),
        Competence(nom="Machine Learning", categorie="technique", synonymes=["ml"]),
        Competence(nom="Vue.js", categorie="technique", synonymes=["vuejs"]),
        Competence(nom="React", categorie="technique", synonymes=["reactjs"]),
    ]
    db_session.add_all(competences)
    db_session.commit()

    texte = (
        "DE\u0301PLOIEMENT\nCONTINU, C++ et .NET; Machine-\nLearning. "
        "VUE.JS et ReactJS."
    )
    trouvees = ExtracteurCompetences().extraire_depuis_texte(texte, db_session)

    assert {competence.nom for competence in trouvees} == {
        "CI/CD",
        "C++",
        ".NET",
        "Machine Learning",
        "Vue.js",
        "React",
    }


def test_extracteur_competences_priorise_react_native(db_session):
    db_session.add_all(
        [
            Competence(nom="React", categorie="technique", synonymes=["reactjs"]),
            Competence(
                nom="React Native",
                categorie="technique",
                synonymes=["react-native", "reactnative"],
            ),
        ]
    )
    db_session.commit()

    extracteur = ExtracteurCompetences()
    uniquement_react_native = extracteur.extraire_depuis_texte(
        "Développement React Native", db_session
    )
    react_et_react_native = extracteur.extraire_depuis_texte(
        "React Native et React", db_session
    )

    assert {competence.nom for competence in uniquement_react_native} == {"React Native"}
    assert {competence.nom for competence in react_et_react_native} == {
        "React",
        "React Native",
    }


def test_extracteur_competences_ne_reconnait_plus_alias_generiques(db_session):
    db_session.add_all(
        [
            Competence(nom="Vue.js", categorie="technique", synonymes=["vuejs"]),
            Competence(
                nom="CI/CD",
                categorie="technique",
                synonymes=["intégration continue", "déploiement continu"],
            ),
        ]
    )
    db_session.commit()

    trouvees = ExtracteurCompetences().extraire_depuis_texte(
        "Une vue d'ensemble et un pipeline de données", db_session
    )

    assert trouvees == []


def test_referentiel_initial_contient_les_alias_validees():
    referentiel = {nom: synonymes for nom, _, synonymes in REFERENTIEL_INITIAL}

    assert "vue" not in referentiel["Vue.js"]
    assert "pipeline" not in referentiel["CI/CD"]
    assert "React Native" in referentiel
    assert "C++" in referentiel
    assert ".NET" in referentiel
    assert "asp.net" in referentiel[".NET"]


def test_route_importer_cv_elements_et_competences(client, db_session):
    # 1. Créer utilisateur et token
    user = Utilisateur(
        nom="Test User",
        email="test_cv@example.com",
        mot_de_passe_hash=hash_password("password123"),
        role="candidat",
    )
    db_session.add(user)

    # 2. Ajouter compétences
    db_session.add(Competence(nom="Python", categorie="technique", synonymes=["py"]))
    db_session.add(Competence(nom="SQL", categorie="technique", synonymes=["postgres"]))
    db_session.commit()
    db_session.refresh(user)

    token = create_access_token({"sub": user.email, "role": user.role})
    headers = {"Authorization": f"Bearer {token}"}

    # 3. Créer un PDF virtuel en mémoire
    writer = PdfWriter()
    page = writer.add_blank_page(width=72, height=72)
    pdf_bytes = io.BytesIO()
    writer.write(pdf_bytes)
    pdf_bytes.seek(0)

    # On mocke l'extraction de texte sur le PDF pour tester le pipeline
    import app.routers.cv as cv_router
    original_extract = cv_router.extracteur_pdf.extraire_texte
    cv_router.extracteur_pdf.extraire_texte = lambda b: (
        "EXPÉRIENCES PROFESSIONNELLES :\n• Développeur Python chez Acme (2022 - 2024)\n"
        "FORMATIONS :\n• Master Informatique (2020 - 2022)\n"
        "Maîtrise de SQL et Python."
    )

    try:
        response = client.post(
            "/api/v1/cv/",
            files={"file": ("cv_test.pdf", pdf_bytes.getvalue(), "application/pdf")},
            headers=headers,
        )
        assert response.status_code == 201
        data = response.json()

        # Vérifier que les éléments et compétences sont retournés
        assert len(data["elements"]) >= 2
        types = {e["type"] for e in data["elements"]}
        assert "experience" in types
        assert "formation" in types

        # Vérifier les compétences détectées
        comp_noms = {c["nom"] for c in data["competences"]}
        assert "Python" in comp_noms
        assert "SQL" in comp_noms
    finally:
        cv_router.extracteur_pdf.extraire_texte = original_extract
