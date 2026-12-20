"""Tests du client LLM cloud (Gemini/Groq/OpenAI) et du repli local automatique."""

from pydantic import SecretStr

import app.services.llm_client as llm_module
from app.core.security import create_access_token, hash_password
from app.models.competence import Competence, CVCompetence, OffreCompetence
from app.models.cv import CV
from app.models.offre import OffreEmploi
from app.models.user import Utilisateur
from app.services.llm_client import LLMClient, _extraire_json


def test_extraire_json_avec_bloc_markdown():
    brut = '```json\n{"questions": [{"enonce": "Test"}]}\n```'
    assert _extraire_json(brut) == {"questions": [{"enonce": "Test"}]}


def test_resolution_provider_auto_gemini_et_groq(monkeypatch):
    monkeypatch.setattr(llm_module.settings, "llm_provider", "auto")
    monkeypatch.setattr(llm_module.settings, "llm_api_key", SecretStr("AIzaFakeKey123"))
    monkeypatch.setattr(llm_module.settings, "gemini_api_key", None)
    monkeypatch.setattr(llm_module.settings, "groq_api_key", None)
    monkeypatch.setattr(llm_module.settings, "openai_api_key", None)
    monkeypatch.setattr(llm_module.settings, "llm_model", "")

    assert LLMClient.est_configure() is True
    statut = LLMClient.statut()
    assert statut["actif"] is True
    assert statut["provider"] == "gemini"
    assert statut["model"] == "gemini-2.5-flash"

    monkeypatch.setattr(llm_module.settings, "llm_api_key", SecretStr("gsk_FakeGroqKey"))
    statut_groq = LLMClient.statut()
    assert statut_groq["provider"] == "groq"
    assert statut_groq["model"] == "llama-3.3-70b-versatile"


def test_quiz_et_interview_utilisent_llm_puis_repli_si_echec(
    client, db_session, monkeypatch
):
    user = Utilisateur(
        nom="Hanane",
        email="llm-hanane@example.com",
        mot_de_passe_hash=hash_password("hanane123"),
        role="candidat",
    )
    db_session.add(user)
    db_session.flush()

    comp = Competence(nom="Python", categorie="technique", synonymes=["py"])
    db_session.add(comp)
    db_session.flush()

    cv = CV(
        utilisateur_id=user.id,
        nom_fichier="cv_hanane.pdf",
        texte_brut="Développeuse Python FastAPI avec 2 ans d'expérience.",
    )
    offre = OffreEmploi(
        titre="Ingénieur Python IA",
        entreprise="DataCorp",
        texte_brut="Poste Python FastAPI et PostgreSQL avec bonnes pratiques.",
    )
    db_session.add_all([cv, offre])
    db_session.flush()
    db_session.add(CVCompetence(cv_id=cv.id, competence_id=comp.id))
    db_session.add(OffreCompetence(offre_id=offre.id, competence_id=comp.id, obligatoire=True))
    db_session.commit()

    token = create_access_token({"sub": user.email, "role": user.role})
    headers = {"Authorization": f"Bearer {token}"}

    monkeypatch.setattr(llm_module.settings, "llm_provider", "gemini")
    monkeypatch.setattr(llm_module.settings, "llm_api_key", SecretStr("AIzaTestKey"))

    class FakeResp:
        def __init__(self, payload):
            self._payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    def fake_post(url, **kwargs):
        prompt_text = kwargs["json"]["contents"][0]["parts"][0]["text"]
        if '"options"' in prompt_text:
            return FakeResp(
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "text": (
                                            '{"questions": ['
                                            '{"competence_nom": "Python", "statut_cv": "acquise", '
                                            '"categorie": "technique", "difficulte": "intermediaire", '
                                            '"enonce": "Question LLM sur FastAPI ?", '
                                            '"options": ["Opt A", "Opt B", "Opt C", "Opt D"], '
                                            '"bonne_reponse_index": 1, "explication": "Expl LLM"},'
                                            '{"competence_nom": "Python", "statut_cv": "acquise", '
                                            '"categorie": "technique", "difficulte": "avance", '
                                            '"enonce": "Question LLM 2 ?", '
                                            '"options": ["Opt 1", "Opt 2", "Opt 3", "Opt 4"], '
                                            '"bonne_reponse_index": 2, "explication": "Expl LLM 2"},'
                                            '{"competence_nom": "PostgreSQL", "statut_cv": "manquante", '
                                            '"categorie": "technique", "difficulte": "debutant", '
                                            '"enonce": "Question LLM 3 ?", '
                                            '"options": ["A", "B", "C", "D"], '
                                            '"bonne_reponse_index": 0, "explication": "Expl LLM 3"}'
                                            "]}"
                                        )
                                    }
                                ]
                            }
                        }
                    ]
                }
            )
        if '"plan"' in prompt_text or '"criteres_attendus"' in prompt_text:
            return FakeResp(
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "text": (
                                            '{"questions": ['
                                            '{"theme": "presentation", "competence": "Python", '
                                            '"question": "Question entretien LLM 1 ?", '
                                            '"criteres_attendus": ["python", "fastapi"], '
                                            '"piste_reponse": "Détaillez votre API."},'
                                            '{"theme": "technique", "competence": "SQL", '
                                            '"question": "Question entretien LLM 2 ?", '
                                            '"criteres_attendus": ["index", "postgresql"], '
                                            '"piste_reponse": "Parlez des index."},'
                                            '{"theme": "projection", "competence": "Motivation", '
                                            '"question": "Question entretien LLM 3 ?", '
                                            '"criteres_attendus": ["équipe", "objectif"], '
                                            '"piste_reponse": "Plan à 90 jours."}'
                                            "]}"
                                        )
                                    }
                                ]
                            }
                        }
                    ]
                }
            )
        return FakeResp(
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": (
                                        '{"note": 8.5, "points_forts": ["Explication claire"], '
                                        '"ameliorations": ["Ajouter une métrique"], '
                                        '"conseil": "Très bien structuré."}'
                                    )
                                }
                            ]
                        }
                    }
                ]
            }
        )

    monkeypatch.setattr(llm_module.httpx, "post", fake_post)

    # 1. Endpoint llm-status
    r_status = client.get("/api/v1/stats/llm-status", headers=headers)
    assert r_status.status_code == 200
    assert r_status.json()["actif"] is True
    assert r_status.json()["provider"] == "gemini"

    # 2. Quiz généré par LLM
    r_quiz = client.post(
        "/api/v1/quiz/",
        json={"cv_id": cv.id, "offre_id": offre.id, "nb_questions": 3},
        headers=headers,
    )
    assert r_quiz.status_code == 201
    assert r_quiz.json()["questions"][0]["enonce"] == "Question LLM sur FastAPI ?"

    # 3. Interview démarrée & évaluée par LLM
    r_iv = client.post(
        "/api/v1/interviews/",
        json={"cv_id": cv.id, "offre_id": offre.id, "nb_questions": 3},
        headers=headers,
    )
    assert r_iv.status_code == 201
    assert "Question entretien LLM 1 ?" in r_iv.json()["messages"][0]["contenu"]

    r_rep = client.post(
        f"/api/v1/interviews/{r_iv.json()['id']}/repondre",
        json={"reponse": "J'ai utilisé Python et FastAPI en production."},
        headers=headers,
    )
    assert r_rep.status_code == 200
    feedback_msg = [m for m in r_rep.json()["messages"] if m["role"] == "feedback"][0]
    assert feedback_msg["note"] == 8.5
    assert "Évaluation IA (8.5/10)" in feedback_msg["contenu"]

    # 4. Repli automatique si le réseau/API échoue
    def fake_post_error(*args, **kwargs):
        raise RuntimeError("API indisponible")

    monkeypatch.setattr(llm_module.httpx, "post", fake_post_error)
    r_quiz_fallback = client.post(
        "/api/v1/quiz/",
        json={"cv_id": cv.id, "offre_id": offre.id, "nb_questions": 3},
        headers=headers,
    )
    assert r_quiz_fallback.status_code == 201
    assert len(r_quiz_fallback.json()["questions"]) == 3
