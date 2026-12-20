"""Tests d'intégration des routes et du générateur de Quiz CV × Offre."""

from app.core.security import create_access_token, hash_password
from app.models.competence import Competence, CVCompetence, OffreCompetence
from app.models.cv import CV
from app.models.offre import OffreEmploi
from app.models.quiz import QuizQuestion, QuizSession
from app.models.user import Utilisateur


def _creer_contexte_quiz(db_session, email: str = "quiz-user@example.com"):
    user = Utilisateur(
        nom="Candidat Quiz",
        email=email,
        mot_de_passe_hash=hash_password("password123"),
        role="candidat",
    )
    db_session.add(user)
    db_session.flush()

    comp_python = Competence(nom="Python", categorie="technique", synonymes=["py"])
    comp_docker = Competence(nom="Docker", categorie="technique", synonymes=["containers"])
    comp_custom = Competence(nom="FastMCP", categorie="technique", synonymes=["mcp"])
    db_session.add_all([comp_python, comp_docker, comp_custom])
    db_session.flush()

    cv = CV(
        utilisateur_id=user.id,
        nom_fichier="cv_python.pdf",
        texte_brut="Développeur Python backend avec 3 ans d'expérience FastAPI.",
    )
    offre = OffreEmploi(
        titre="Ingénieur Backend Python & Docker",
        entreprise="TechCorp",
        texte_brut=(
            "Compétences requises : Python obligatoire, Docker requis et FastMCP souhaité "
            "pour concevoir des APIs robustes en production."
        ),
    )
    db_session.add_all([cv, offre])
    db_session.flush()

    db_session.add(CVCompetence(cv_id=cv.id, competence_id=comp_python.id))
    db_session.add_all(
        [
            OffreCompetence(offre_id=offre.id, competence_id=comp_python.id, obligatoire=True),
            OffreCompetence(offre_id=offre.id, competence_id=comp_docker.id, obligatoire=True),
            OffreCompetence(offre_id=offre.id, competence_id=comp_custom.id, obligatoire=False),
        ]
    )
    db_session.commit()
    token = create_access_token({"sub": user.email, "role": user.role})
    return user, cv, offre, token


def test_creer_et_soumettre_quiz_complet(client, db_session):
    _user, cv, offre, token = _creer_contexte_quiz(db_session)
    headers = {"Authorization": f"Bearer {token}"}

    resp_create = client.post(
        "/api/v1/quiz/",
        json={
            "cv_id": cv.id,
            "offre_id": offre.id,
            "nb_questions": 5,
            "difficulte": "adaptatif",
        },
        headers=headers,
    )
    assert resp_create.status_code == 201
    data = resp_create.json()
    assert data["statut"] == "en_cours"
    assert data["nb_questions"] == 5
    assert len(data["questions"]) == 5

    # Tant que le quiz est en cours, les réponses et explications sont masquées
    assert all(q["bonne_reponse_index"] is None for q in data["questions"])
    assert all(q["explication"] is None for q in data["questions"])

    # La compétence manquante (Docker) doit être ciblée
    statuts_par_comp = {
        q["competence_nom"]: q["statut_cv"] for q in data["questions"]
    }
    assert statuts_par_comp.get("Docker") == "manquante"
    assert statuts_par_comp.get("Python") == "acquise"

    # Lire les bonnes réponses depuis la base pour tester une soumission 100% correcte
    db_questions = (
        db_session.query(QuizQuestion)
        .filter(QuizQuestion.quiz_id == data["id"])
        .order_by(QuizQuestion.ordre)
        .all()
    )
    reponses_payload = [
        {"question_id": q.id, "choix_index": q.bonne_reponse_index}
        for q in db_questions
    ]

    resp_submit = client.post(
        f"/api/v1/quiz/{data['id']}/soumettre",
        json={"reponses": reponses_payload},
        headers=headers,
    )
    assert resp_submit.status_code == 200
    corrige = resp_submit.json()
    assert corrige["statut"] == "termine"
    assert corrige["score"] == 100.0
    assert corrige["nb_bonnes_reponses"] == 5
    assert corrige["resume_feedback"]
    assert all(q["est_correcte"] is True for q in corrige["questions"])
    assert all(q["bonne_reponse_index"] is not None for q in corrige["questions"])
    assert all(q["explication"] for q in corrige["questions"])

    # Une seconde soumission doit être refusée
    resp_resubmit = client.post(
        f"/api/v1/quiz/{data['id']}/soumettre",
        json={"reponses": reponses_payload},
        headers=headers,
    )
    assert resp_resubmit.status_code == 400


def test_lister_et_supprimer_quiz_avec_isolation_utilisateur(client, db_session):
    _user1, cv1, offre1, token1 = _creer_contexte_quiz(db_session, "u1@example.com")
    user2 = Utilisateur(
        nom="Autre",
        email="u2@example.com",
        mot_de_passe_hash=hash_password("password123"),
        role="candidat",
    )
    db_session.add(user2)
    db_session.commit()
    token2 = create_access_token({"sub": user2.email, "role": user2.role})

    r_create = client.post(
        "/api/v1/quiz/",
        json={"cv_id": cv1.id, "offre_id": offre1.id, "nb_questions": 3},
        headers={"Authorization": f"Bearer {token1}"},
    )
    assert r_create.status_code == 201
    quiz_id = r_create.json()["id"]

    # Utilisateur 2 ne peut pas voir ou supprimer le quiz de l'utilisateur 1
    r_forbidden = client.get(
        f"/api/v1/quiz/{quiz_id}",
        headers={"Authorization": f"Bearer {token2}"},
    )
    assert r_forbidden.status_code == 404

    r_list = client.get(
        "/api/v1/quiz/",
        headers={"Authorization": f"Bearer {token1}"},
    )
    assert r_list.status_code == 200
    assert len(r_list.json()) == 1

    r_del = client.delete(
        f"/api/v1/quiz/{quiz_id}",
        headers={"Authorization": f"Bearer {token1}"},
    )
    assert r_del.status_code == 204
    assert db_session.query(QuizSession).count() == 0
