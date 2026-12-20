"""Page : Génération de Quiz technique & métier basé sur le CV et l'offre."""

import os
import httpx
import streamlit as st

from components.ui import (
    configure_page,
    render_destructive_button,
    render_empty_state,
    render_metric_cards,
    render_page_header,
    render_section_heading,
    render_sidebar_navigation,
)

configure_page("Quiz CV × Offre", "🧠")
render_page_header(
    "Quiz personnalisé CV × Offre",
    "Testez vos connaissances sur les compétences attendues par l'offre et les écarts identifiés dans votre CV.",
    "ENTRAÎNEMENT · QUIZ",
)

if "token" not in st.session_state or not st.session_state.token:
    st.warning("Veuillez vous connecter depuis la page d'accueil pour accéder aux quiz.")
    st.stop()

render_sidebar_navigation(st.session_state.get("user"))

try:
    from config import API_BASE_URL
except ImportError:
    API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")

headers = {"Authorization": f"Bearer {st.session_state.token}"}


def _charger_ressources():
    cvs, offres, llm_info = [], [], None
    try:
        r_cv = httpx.get(f"{API_BASE_URL}/cv/", headers=headers, timeout=15.0)
        if r_cv.status_code == 200:
            cvs = r_cv.json()
        r_off = httpx.get(f"{API_BASE_URL}/offres/", headers=headers, timeout=15.0)
        if r_off.status_code == 200:
            offres = r_off.json()
        r_llm = httpx.get(f"{API_BASE_URL}/stats/llm-status", headers=headers, timeout=5.0)
        if r_llm.status_code == 200:
            llm_info = r_llm.json()
    except httpx.ConnectError:
        st.error("Serveur Backend injoignable. Vérifiez que FastAPI est démarré.")
    except Exception as exc:
        st.error(f"Erreur de communication : {exc}")
    return cvs, offres, llm_info


cvs, offres, llm_info = _charger_ressources()

if llm_info and llm_info.get("actif"):
    st.caption(
        f"Mode IA Générative actif : **{llm_info.get('provider')}** "
        f"(`{llm_info.get('model')}`) — génération sur mesure CV × Offre."
    )
elif llm_info is not None:
    st.caption(
        "Mode hybride local actif (banque sémantique CV × Offre). "
        "Ajoutez `LLM_API_KEY` (Gemini / Groq / OpenAI) dans `.env` pour activer le LLM cloud."
    )

tab_quiz, tab_historique = st.tabs(["Générer & Passer un Quiz", "Mes Quiz enregistrés"])

with tab_quiz:
    if not cvs or not offres:
        render_empty_state(
            "CV et offre requis",
            "Importez au moins un CV (étape 1) et sélectionnez ou créez une offre (étape 2) pour générer un quiz.",
        )
    else:
        with st.container(border=True):
            render_section_heading(
                "Configurer le quiz",
                "Le moteur cible en priorité les compétences manquantes, partielles et clés de l'offre.",
            )
            cv_options = {f"#{c['id']} — {c['nom_fichier']}": c["id"] for c in cvs}
            offre_options = {
                f"#{o['id']} — {o['titre']} ({o.get('entreprise') or 'Entreprise N/C'})": o["id"]
                for o in offres
            }

            cv_labels = list(cv_options.keys())
            offre_labels = list(offre_options.keys())

            default_cv_idx = next(
                (i for i, lbl in enumerate(cv_labels) if cv_options[lbl] == st.session_state.get("cv_id")),
                0,
            )
            default_offre_idx = next(
                (i for i, lbl in enumerate(offre_labels) if offre_options[lbl] == st.session_state.get("offre_id")),
                0,
            )

            col1, col2 = st.columns(2)
            with col1:
                sel_cv_label = st.selectbox("CV du candidat", cv_labels, index=default_cv_idx)
            with col2:
                sel_offre_label = st.selectbox("Offre ciblée", offre_labels, index=default_offre_idx)

            col3, col4, col5 = st.columns([2, 2, 2])
            with col3:
                nb_questions = st.slider("Nombre de questions", min_value=3, max_value=15, value=6)
            with col4:
                difficulte = st.selectbox(
                    "Niveau de difficulté",
                    ["adaptatif", "debutant", "intermediaire", "avance"],
                    format_func=lambda x: {
                        "adaptatif": "Adaptatif (selon écarts CV)",
                        "debutant": "Débutant",
                        "intermediaire": "Intermédiaire",
                        "avance": "Avancé",
                    }[x],
                )
            with col5:
                st.write("")
                st.write("")
                if st.button(
                    "Générer le quiz",
                    type="primary",
                    icon=":material/quiz:",
                    use_container_width=True,
                ):
                    st.session_state.cv_id = cv_options[sel_cv_label]
                    st.session_state.offre_id = offre_options[sel_offre_label]
                    with st.spinner("Génération du quiz personnalisé en cours..."):
                        try:
                            r = httpx.post(
                                f"{API_BASE_URL}/quiz/",
                                json={
                                    "cv_id": cv_options[sel_cv_label],
                                    "offre_id": offre_options[sel_offre_label],
                                    "nb_questions": nb_questions,
                                    "difficulte": difficulte,
                                },
                                headers=headers,
                                timeout=30.0,
                            )
                            if r.status_code == 201:
                                st.session_state.quiz_data = r.json()
                                st.session_state.quiz_id = r.json()["id"]
                                st.rerun()
                            else:
                                st.error(r.json().get("detail", "Erreur lors de la génération du quiz."))
                        except Exception as exc:
                            st.error(f"Erreur de communication : {exc}")

    # Chargement du quiz actif
    quiz = st.session_state.get("quiz_data")
    if not quiz and st.session_state.get("quiz_id"):
        try:
            r = httpx.get(f"{API_BASE_URL}/quiz/{st.session_state.quiz_id}", headers=headers, timeout=15.0)
            if r.status_code == 200:
                quiz = r.json()
                st.session_state.quiz_data = quiz
        except Exception:
            pass

    if quiz:
        st.divider()
        render_section_heading(
            quiz["titre"],
            f"CV : {quiz['cv_nom']} · Offre : {quiz['offre_titre']} · Niveau : {quiz['difficulte']}",
        )

        if quiz["statut"] == "termine":
            render_metric_cards(
                [
                    ("Score obtenu", f"{quiz['score']:.1f}%", None),
                    ("Bonnes réponses", f"{quiz['nb_bonnes_reponses']} / {quiz['nb_questions']}", None),
                    ("Statut", "Terminé", None),
                ]
            )
            if quiz.get("resume_feedback"):
                st.info(quiz["resume_feedback"])

            for q in quiz["questions"]:
                est_ok = q.get("est_correcte")
                icone = "✅" if est_ok else "❌"
                with st.container(border=True):
                    st.markdown(
                        f"**{icone} Question {q['ordre']}** · "
                        f"`{q.get('competence_nom') or 'Général'}` · "
                        f"Statut CV : *{q.get('statut_cv') or 'n/c'}*"
                    )
                    st.write(q["enonce"])
                    user_idx = q.get("reponse_utilisateur_index")
                    good_idx = q.get("bonne_reponse_index")
                    for idx, opt in enumerate(q["options"]):
                        marqueur = ""
                        if idx == good_idx:
                            marqueur = " **(Bonne réponse)**"
                        elif idx == user_idx and idx != good_idx:
                            marqueur = " **(Votre choix)**"
                        st.markdown(f"- {opt}{marqueur}")
                    if q.get("explication"):
                        st.caption(f"Explication : {q['explication']}")
        else:
            with st.form(f"quiz_form_{quiz['id']}"):
                reponses = []
                for q in quiz["questions"]:
                    with st.container(border=True):
                        badge_statut = q.get("statut_cv") or "offre"
                        st.markdown(
                            f"**Question {q['ordre']}/{quiz['nb_questions']}** · "
                            f"`{q.get('competence_nom') or 'Général'}` "
                            f"*(cible : {badge_statut} · {q['difficulte']})*"
                        )
                        st.write(q["enonce"])
                        choix = st.radio(
                            "Votre réponse",
                            options=list(range(len(q["options"]))),
                            format_func=lambda idx, opts=q["options"]: opts[idx],
                            key=f"quiz_{quiz['id']}_q_{q['id']}",
                            label_visibility="collapsed",
                        )
                        reponses.append({"question_id": q["id"], "choix_index": choix})

                submitted = st.form_submit_button(
                    "Valider et corriger le quiz",
                    type="primary",
                    use_container_width=True,
                )
                if submitted:
                    try:
                        r = httpx.post(
                            f"{API_BASE_URL}/quiz/{quiz['id']}/soumettre",
                            json={"reponses": reponses},
                            headers=headers,
                            timeout=20.0,
                        )
                        if r.status_code == 200:
                            st.session_state.quiz_data = r.json()
                            st.success("Quiz corrigé !")
                            st.rerun()
                        else:
                            st.error(r.json().get("detail", "Erreur lors de la soumission."))
                    except Exception as exc:
                        st.error(f"Erreur de communication : {exc}")

with tab_historique:
    try:
        r_hist = httpx.get(f"{API_BASE_URL}/quiz/", headers=headers, timeout=15.0)
        quizzes = r_hist.json() if r_hist.status_code == 200 else []
    except Exception:
        quizzes = []

    if not quizzes:
        render_empty_state(
            "Aucun quiz enregistré",
            "Générez votre premier quiz dans l'onglet précédent pour suivre votre progression.",
        )
    else:
        for item in quizzes:
            with st.container(border=True):
                c1, c2, c3, c4 = st.columns([4, 2, 1.5, 1.5])
                with c1:
                    st.markdown(f"**{item['titre']}**")
                    st.caption(
                        f"{item['nb_questions']} questions · Niveau : {item['difficulte']} · "
                        f"Créé le {item['date_creation'][:10]}"
                    )
                with c2:
                    if item["statut"] == "termine" and item["score"] is not None:
                        st.success(f"Score : {item['score']:.1f}% ({item['nb_bonnes_reponses']}/{item['nb_questions']})")
                    else:
                        st.info("En cours")
                with c3:
                    if st.button("Ouvrir", key=f"open_quiz_{item['id']}", use_container_width=True):
                        r_det = httpx.get(f"{API_BASE_URL}/quiz/{item['id']}", headers=headers, timeout=15.0)
                        if r_det.status_code == 200:
                            st.session_state.quiz_data = r_det.json()
                            st.session_state.quiz_id = item["id"]
                            st.rerun()
                with c4:
                    if render_destructive_button("Supprimer", key=f"del_quiz_{item['id']}", use_container_width=True):
                        r_del = httpx.delete(f"{API_BASE_URL}/quiz/{item['id']}", headers=headers, timeout=15.0)
                        if r_del.status_code == 204:
                            if st.session_state.get("quiz_id") == item["id"]:
                                st.session_state.pop("quiz_id", None)
                                st.session_state.pop("quiz_data", None)
                            st.rerun()
