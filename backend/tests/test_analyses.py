"""Tests for the analysis API."""

from app.core.security import create_access_token, hash_password
from app.models.analyse import Analyse
from app.models.competence import Competence, OffreCompetence
from app.models.cv import CV
from app.models.offre import OffreEmploi
from app.models.user import Utilisateur
from app.nlp.embeddings import EmbeddingsManager, EmbeddingsUnavailableError
from app.services.calculateur_score import CalculateurScore


def test_analyse_retourne_503_si_le_modele_embeddings_est_indisponible(
    client, db_session, monkeypatch
):
    user = Utilisateur(
        nom="Candidat test",
        email="candidate@example.com",
        mot_de_passe_hash=hash_password("password123"),
        role="candidat",
    )
    db_session.add(user)
    db_session.flush()

    cv = CV(
        utilisateur_id=user.id,
        nom_fichier="cv_test.pdf",
        texte_brut="Expérience professionnelle.",
    )
    offre = OffreEmploi(
        titre="Développeur",
        entreprise="Entreprise test",
        texte_brut="Recherche un développeur.",
    )
    db_session.add_all([cv, offre])
    db_session.commit()

    def echec_calcul(*args, **kwargs):
        raise EmbeddingsUnavailableError("modèle non chargé")

    monkeypatch.setattr(CalculateurScore, "calculer", echec_calcul)
    token = create_access_token({"sub": user.email, "role": user.role})

    response = client.post(
        "/api/v1/analyses/",
        json={"cv_id": cv.id, "offre_id": offre.id},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 503
    assert "temporairement indisponible" in response.json()["detail"]
    assert db_session.query(Analyse).count() == 0


def test_analyse_sans_criteres_retourne_422_sans_persister(
    client, db_session
):
    user = Utilisateur(
        nom="Candidat test",
        email="no-criteria@example.com",
        mot_de_passe_hash=hash_password("password123"),
        role="candidat",
    )
    db_session.add(user)
    db_session.flush()

    competence = Competence(nom="Python", categorie="technique")
    cv = CV(
        utilisateur_id=user.id,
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
    token = create_access_token({"sub": user.email, "role": user.role})

    response = client.post(
        "/api/v1/analyses/",
        json={"cv_id": cv.id, "offre_id": offre.id},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422
    assert "Aucun critère exploitable" in response.json()["detail"]
    assert db_session.query(Analyse).count() == 0


def test_analyse_valide_avec_score_zero_est_persistee(
    client, db_session, monkeypatch
):
    user = Utilisateur(
        nom="Candidat test",
        email="zero-score@example.com",
        mot_de_passe_hash=hash_password("password123"),
        role="candidat",
    )
    db_session.add(user)
    db_session.flush()

    competence = Competence(nom="Kubernetes", categorie="technique")
    cv = CV(
        utilisateur_id=user.id,
        nom_fichier="cv_test.pdf",
        texte_brut="Expérience professionnelle en gestion de projets.",
    )
    offre = OffreEmploi(
        titre="Ingénieur plateforme",
        entreprise="Entreprise test",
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

    monkeypatch.setattr(
        EmbeddingsManager,
        "max_similarite_avec_candidats",
        lambda *args, **kwargs: (0.2, "expérience professionnelle en gestion"),
    )
    token = create_access_token({"sub": user.email, "role": user.role})
    response = client.post(
        "/api/v1/analyses/",
        json={"cv_id": cv.id, "offre_id": offre.id},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 201
    assert response.json()["score"] == 0
    assert len(response.json()["details"]) == 1
    assert response.json()["details"][0]["statut"] == "non detectee"
    assert db_session.query(Analyse).count() == 1
