"""Tests d'intégration des routes et du simulateur d'entretien CV × Offre."""

from app.core.security import create_access_token, hash_password
from app.models.competence import Competence, CVCompetence, OffreCompetence
from app.models.cv import CV, ElementCV
from app.models.interview import InterviewSession
from app.models.offre import OffreEmploi
from app.models.user import Utilisateur
from app.nlp.embeddings import EmbeddingsManager, EmbeddingsUnavailableError


def _creer_contexte_interview(db_session, email: str = "interview@example.com"):
    user = Utilisateur(
        nom="Candidat Entretien",
        email=email,
        mot_de_passe_hash=hash_password("password123"),
        role="candidat",
    )
    db_session.add(user)
    db_session.flush()

    comp_python = Competence(nom="Python", categorie="technique", synonymes=["py"])
    comp_sql = Competence(nom="SQL", categorie="technique", synonymes=["postgresql"])
    comp_agile = Competence(nom="Agile", categorie="transversale", synonymes=["scrum"])
    db_session.add_all([comp_python, comp_sql, comp_agile])
    db_session.flush()

    cv = CV(
        utilisateur_id=user.id,
        nom_fichier="cv_data_engineer.pdf",
        texte_brut="Expérience Python et SQL chez DataLab pendant 2 ans.",
    )
    db_session.add(cv)
    db_session.flush()
    db_session.add(
        ElementCV(
            cv_id=cv.id,
            type="experience",
            intitule="Développeur Data Python chez DataLab",
            organisme="DataLab",
            periode="2023-2025",
            description="Conception de pipelines Python et optimisation SQL.",
        )
    )

    offre = OffreEmploi(
        titre="Développeur Data Python",
        entreprise="CloudWorks",
        texte_brut=(
            "Nous recherchons un développeur maîtrisant Python, SQL et les méthodes Agile "
            "pour concevoir des pipelines fiables en production."
        ),
    )
    db_session.add(offre)
    db_session.flush()

    db_session.add(CVCompetence(cv_id=cv.id, competence_id=comp_python.id))
    db_session.add_all(
        [
            OffreCompetence(offre_id=offre.id, competence_id=comp_python.id, obligatoire=True),
            OffreCompetence(offre_id=offre.id, competence_id=comp_sql.id, obligatoire=True),
            OffreCompetence(offre_id=offre.id, competence_id=comp_agile.id, obligatoire=False),
        ]
    )
    db_session.commit()
    token = create_access_token({"sub": user.email, "role": user.role})
    return user, cv, offre, token


def test_simulation_interview_complete_sans_dependre_des_embeddings(
    client, db_session, monkeypatch
):
    def _embeddings_indisponibles(*args, **kwargs):
        raise EmbeddingsUnavailableError("hors ligne")

    monkeypatch.setattr(
        EmbeddingsManager, "similarite_cosinus", classmethod(_embeddings_indisponibles)
    )

    _user, cv, offre, token = _creer_contexte_interview(db_session)
    headers = {"Authorization": f"Bearer {token}"}

    r_start = client.post(
        "/api/v1/interviews/",
        json={
            "cv_id": cv.id,
            "offre_id": offre.id,
            "type_entretien": "mixte",
            "nb_questions": 3,
        },
        headers=headers,
    )
    assert r_start.status_code == 201
    session = r_start.json()
    assert session["statut"] == "en_cours"
    assert session["nb_questions"] == 3
    assert session["question_courante_index"] == 0
    assert len(session["messages"]) == 1
    assert session["messages"][0]["role"] == "recruteur"

    reponses = [
        (
            "J'ai 2 ans d'expérience en Python sur des projets data chez DataLab, "
            "avec un résultat mesuré de 30% de gain de temps sur les pipelines."
        ),
        (
            "Sur notre projet Python, j'ai conçu l'architecture modulaire, corrigé un problème "
            "de latence en production et livré une solution testée avec un fort impact."
        ),
        (
            "Je souhaite rejoindre CloudWorks sur ce poste de Développeur Data Python pour "
            "contribuer avec l'équipe dès les premiers mois sur des objectifs mesurables."
        ),
    ]

    for idx, rep in enumerate(reponses, start=1):
        r_rep = client.post(
            f"/api/v1/interviews/{session['id']}/repondre",
            json={"reponse": rep},
            headers=headers,
        )
        assert r_rep.status_code == 200
        session = r_rep.json()
        assert session["question_courante_index"] == idx

    assert session["statut"] == "termine"
    assert session["score_global"] is not None
    assert 0.0 <= session["score_global"] <= 100.0
    assert session["bilan_final"]
    roles = [m["role"] for m in session["messages"]]
    assert roles.count("candidat") == 3
    assert roles.count("feedback") == 3
    assert session["messages"][-1]["role"] == "recruteur"

    # Répondre après clôture doit échouer
    r_after = client.post(
        f"/api/v1/interviews/{session['id']}/repondre",
        json={"reponse": "Réponse tardive supplémentaire."},
        headers=headers,
    )
    assert r_after.status_code == 400


def test_terminer_interview_et_supprimer(client, db_session, monkeypatch):
    def _embeddings_indisponibles(*args, **kwargs):
        raise EmbeddingsUnavailableError("hors ligne")

    monkeypatch.setattr(
        EmbeddingsManager, "similarite_cosinus", classmethod(_embeddings_indisponibles)
    )

    _user, cv, offre, token = _creer_contexte_interview(db_session, "iv2@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    r_start = client.post(
        "/api/v1/interviews/",
        json={"cv_id": cv.id, "offre_id": offre.id, "type_entretien": "rh", "nb_questions": 4},
        headers=headers,
    )
    assert r_start.status_code == 201
    session_id = r_start.json()["id"]

    r_stop = client.post(
        f"/api/v1/interviews/{session_id}/terminer",
        headers=headers,
    )
    assert r_stop.status_code == 200
    assert r_stop.json()["statut"] == "termine"
    assert r_stop.json()["score_global"] == 0.0

    r_list = client.get("/api/v1/interviews/", headers=headers)
    assert r_list.status_code == 200
    assert len(r_list.json()) == 1

    r_del = client.delete(f"/api/v1/interviews/{session_id}", headers=headers)
    assert r_del.status_code == 204
    assert db_session.query(InterviewSession).count() == 0
