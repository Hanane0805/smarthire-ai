"""Tests de l'analyseur d'offre et de la route /offres."""

from app.models.user import Utilisateur
from app.models.competence import Competence
from app.services.analyseur_offre import AnalyseurOffre
from app.core.security import hash_password, create_access_token


def test_analyseur_offre_exigences_et_statut(db_session):
    # Ajouter des compétences
    db_session.add(Competence(nom="Python", categorie="technique", synonymes=["py"]))
    db_session.add(Competence(nom="Docker", categorie="technique", synonymes=["conteneurs"]))
    db_session.add(Competence(nom="React", categorie="technique", synonymes=["reactjs"]))
    db_session.commit()

    texte_offre = """
    Entreprise: DataCorp
    Nous recherchons un Développeur Backend Confirmé.

    PROFIL RECHERCHÉ :
    • Solide maîtrise de Python et SQL.
    • Expérience opérationnelle des conteneurs Docker indispensable.
    • La connaissance de React serait un atout apprécié.
    """

    analyseur = AnalyseurOffre()
    exigences = analyseur.extraire_exigences(texte_offre)
    assert len(exigences) > 0

    ent = analyseur.extraire_entreprise(texte_offre)
    assert ent == "DataCorp"

    comps_statut = analyseur.extraire_competences_avec_statut(texte_offre, db_session)
    noms_obligatoires = {c.nom for c, obl in comps_statut if obl}
    noms_souhaites = {c.nom for c, obl in comps_statut if not obl}

    assert "Python" in noms_obligatoires
    assert "Docker" in noms_obligatoires
    assert "React" in noms_souhaites


def test_analyseur_classe_chaque_competence_selon_son_contexte_local(db_session):
    python = Competence(nom="Python", categorie="technique", synonymes=["py"])
    docker = Competence(nom="Docker", categorie="technique")
    react = Competence(nom="React", categorie="technique")
    flask = Competence(nom="Flask", categorie="technique")
    db_session.add_all([python, docker, react, flask])
    db_session.commit()

    texte_offre = (
        "Python est obligatoire, Docker serait un atout. "
        "React est souhaité. Flask est indispensable."
    )

    resultats = AnalyseurOffre().extraire_competences_avec_statut(
        texte_offre, db_session
    )

    statuts = {competence.nom: obligatoire for competence, obligatoire in resultats}
    assert statuts == {
        "Python": True,
        "Docker": False,
        "React": False,
        "Flask": True,
    }


def test_analyseur_ne_traite_pas_une_obligation_niee_comme_obligatoire(db_session):
    python = Competence(nom="Python", categorie="technique")
    docker = Competence(nom="Docker", categorie="technique")
    react = Competence(nom="React", categorie="technique")
    java = Competence(nom="Java", categorie="technique")
    db_session.add_all([python, docker, react, java])
    db_session.commit()

    texte_offre = (
        "Python n'est pas obligatoire. Docker n'est pas souhaité. "
        "React est requis. Java ne doit pas être obligatoire."
    )

    resultats = AnalyseurOffre().extraire_competences_avec_statut(
        texte_offre, db_session
    )

    statuts = {competence.nom: obligatoire for competence, obligatoire in resultats}
    assert statuts == {
        "Python": False,
        "Docker": False,
        "React": True,
        "Java": False,
    }


def test_analyseur_applique_un_indice_pluriel_a_une_liste_de_competences(
    db_session,
):
    python = Competence(nom="Python", categorie="technique")
    docker = Competence(nom="Docker", categorie="technique")
    db_session.add_all([python, docker])
    db_session.commit()

    resultats = AnalyseurOffre().extraire_competences_avec_statut(
        "Python et Docker sont obligatoires.", db_session
    )

    statuts = {competence.nom: obligatoire for competence, obligatoire in resultats}
    assert statuts == {"Python": True, "Docker": True}


def test_analyseur_traite_les_indices_contradictoires_avec_prudence(db_session):
    python = Competence(nom="Python", categorie="technique")
    docker = Competence(nom="Docker", categorie="technique")
    db_session.add_all([python, docker])
    db_session.commit()

    texte_offre = (
        "Python est obligatoire mais souhaité. "
        "Docker n'est pas obligatoire mais souhaité."
    )

    resultats = AnalyseurOffre().extraire_competences_avec_statut(
        texte_offre, db_session
    )

    statuts = {competence.nom: obligatoire for competence, obligatoire in resultats}
    assert statuts == {"Python": False, "Docker": False}


def test_analyseur_traite_une_mention_descriptive_comme_ambigue(db_session):
    docker = Competence(nom="Docker", categorie="technique")
    db_session.add(docker)
    db_session.commit()

    resultats = AnalyseurOffre().extraire_competences_avec_statut(
        "Notre équipe utilise Docker dans son infrastructure.", db_session
    )

    assert resultats == [(docker, False)]


def test_analyseur_conserve_les_synonymes_pour_classifier_le_statut(db_session):
    python = Competence(nom="Python", categorie="technique", synonymes=["py"])
    db_session.add(python)
    db_session.commit()

    resultats = AnalyseurOffre().extraire_competences_avec_statut(
        "La maîtrise de py est indispensable.", db_session
    )

    assert resultats == [(python, True)]


def test_route_creer_offre(client, db_session):
    # 1. Créer utilisateur et token
    user = Utilisateur(
        nom="Recruteur Test",
        email="recruteur@example.com",
        mot_de_passe_hash=hash_password("password123"),
        role="candidat",
    )
    db_session.add(user)

    # 2. Compétences
    db_session.add(Competence(nom="Python", categorie="technique", synonymes=["py"]))
    db_session.add(Competence(nom="Machine Learning", categorie="technique", synonymes=["ml"]))
    db_session.commit()

    token = create_access_token({"sub": user.email, "role": user.role})
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "titre": "Ingénieur Machine Learning",
        "entreprise": "IA Solutions",
        "texte_brut": "Nous recrutons un ingénieur maîtrisant Python et le Machine Learning pour concevoir des modèles prédictifs innovants.",
    }

    response = client.post("/api/v1/offres/", json=payload, headers=headers)
    assert response.status_code == 201
    data = response.json()

    assert data["titre"] == "Ingénieur Machine Learning"
    assert data["entreprise"] == "IA Solutions"
    assert len(data["competences"]) == 2
    noms = {c["nom"] for c in data["competences"]}
    assert "Python" in noms
    assert "Machine Learning" in noms


def test_creer_offre_trop_courte(client, db_session):
    user = Utilisateur(
        nom="Test",
        email="user_short@example.com",
        mot_de_passe_hash=hash_password("password123"),
        role="candidat",
    )
    db_session.add(user)
    db_session.commit()
    token = create_access_token({"sub": user.email, "role": user.role})
    headers = {"Authorization": f"Bearer {token}"}

    payload = {"titre": "Stage", "texte_brut": "Court"}
    response = client.post("/api/v1/offres/", json=payload, headers=headers)
    assert response.status_code in (400, 422)
