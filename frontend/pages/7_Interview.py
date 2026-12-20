"""Page : Simulation d'entretien interactif basée sur le CV et l'offre."""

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

configure_page("Simulation d'entretien", "🎤")
render_page_header(
    "Simulation d'entretien IA",
    "Entraînez-vous avec un recruteur virtuel qui adapte ses questions à votre CV, aux exigences de l'offre et aux écarts détectés.",
    "ENTRAÎNEMENT · ENTRETIEN",
)

if "token" not in st.session_state or not st.session_state.token:
    st.warning("Veuillez vous connecter depuis la page d'accueil pour accéder au simulateur d'entretien.")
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
        f"Recruteur IA Générative actif : **{llm_info.get('provider')}** "
        f"(`{llm_info.get('model')}`)."
    )
elif llm_info is not None:
    st.caption(
        "Simulateur local hybride actif (STAR + embeddings). "
        "Ajoutez `LLM_API_KEY` (Gemini / Groq / OpenAI) dans `.env` pour activer le LLM cloud."
    )

tab_sim, tab_hist = st.tabs(["Simulateur en direct", "Historique des entretiens"])

with tab_sim:
    if not cvs or not offres:
        render_empty_state(
            "CV et offre requis",
            "Importez au moins un CV (étape 1) et sélectionnez ou créez une offre (étape 2) pour démarrer une simulation.",
        )
    else:
        with st.container(border=True):
            render_section_heading(
                "Paramètres de l'entretien",
                "Choisissez le profil CV, le poste visé et le format de simulation.",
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

            c1, c2 = st.columns(2)
            with c1:
                sel_cv_label = st.selectbox("CV du candidat", cv_labels, index=default_cv_idx, key="iv_cv_select")
            with c2:
                sel_offre_label = st.selectbox("Offre d'emploi", offre_labels, index=default_offre_idx, key="iv_offre_select")

            c3, c4, c5 = st.columns([2, 2, 2])
            with c3:
                type_entretien = st.selectbox(
                    "Type d'entretien",
                    ["mixte", "technique", "rh"],
                    format_func=lambda x: {
                        "mixte": "Mixte (Technique + RH)",
                        "technique": "Technique approfondi",
                        "rh": "RH & Comportemental (STAR)",
                    }[x],
                )
            with c4:
                nb_questions = st.slider("Nombre de questions", min_value=3, max_value=10, value=5, key="iv_nb_q")
            with c5:
                st.write("")
                st.write("")
                if st.button(
                    "Démarrer l'entretien",
                    type="primary",
                    icon=":material/play_arrow:",
                    use_container_width=True,
                ):
                    st.session_state.cv_id = cv_options[sel_cv_label]
                    st.session_state.offre_id = offre_options[sel_offre_label]
                    with st.spinner("Préparation du scénario d'entretien..."):
                        try:
                            r = httpx.post(
                                f"{API_BASE_URL}/interviews/",
                                json={
                                    "cv_id": cv_options[sel_cv_label],
                                    "offre_id": offre_options[sel_offre_label],
                                    "type_entretien": type_entretien,
                                    "nb_questions": nb_questions,
                                },
                                headers=headers,
                                timeout=30.0,
                            )
                            if r.status_code == 201:
                                st.session_state.interview_data = r.json()
                                st.session_state.interview_id = r.json()["id"]
                                st.rerun()
                            else:
                                st.error(r.json().get("detail", "Erreur lors du démarrage."))
                        except Exception as exc:
                            st.error(f"Erreur de communication : {exc}")

    session = st.session_state.get("interview_data")
    if not session and st.session_state.get("interview_id"):
        try:
            r = httpx.get(
                f"{API_BASE_URL}/interviews/{st.session_state.interview_id}",
                headers=headers,
                timeout=15.0,
            )
            if r.status_code == 200:
                session = r.json()
                st.session_state.interview_data = session
        except Exception:
            pass

    if session:
        st.divider()
        render_section_heading(
            session["titre"],
            f"CV : {session['cv_nom']} · Type : {session['type_entretien'].upper()}",
        )

        progression = min(
            session["question_courante_index"] / max(session["nb_questions"], 1),
            1.0,
        )
        st.progress(
            progression,
            text=f"Progression : {min(session['question_courante_index'], session['nb_questions'])} / {session['nb_questions']} questions répondues",
        )

        if session["statut"] == "termine":
            render_metric_cards(
                [
                    ("Score global", f"{session.get('score_global', 0):.1f} / 100", None),
                    ("Questions posées", f"{session['question_courante_index']} / {session['nb_questions']}", None),
                    ("Statut", "Entretien terminé", None),
                ]
            )
            if session.get("bilan_final"):
                st.success(session["bilan_final"])

        # Fil de discussion
        for msg in session.get("messages", []):
            role = msg["role"]
            if role == "recruteur":
                with st.chat_message("assistant", avatar="🧑‍💼"):
                    st.markdown(msg["contenu"])
            elif role == "candidat":
                with st.chat_message("user", avatar="👤"):
                    st.markdown(msg["contenu"])
            elif role == "feedback":
                with st.chat_message("assistant", avatar="📋"):
                    st.info(msg["contenu"])

        if session["statut"] == "en_cours":
            with st.container(border=True):
                with st.form(f"reponse_interview_{session['id']}", clear_on_submit=True):
                    reponse = st.text_area(
                        "Votre réponse au recruteur",
                        placeholder="Décrivez le contexte, vos actions concrètes, les outils utilisés et le résultat obtenu...",
                        height=140,
                    )
                    col_send, col_stop = st.columns([3, 1])
                    with col_send:
                        envoyer = st.form_submit_button(
                            "Envoyer la réponse",
                            type="primary",
                            use_container_width=True,
                        )
                    with col_stop:
                        cloturer = st.form_submit_button(
                            "Terminer maintenant",
                            use_container_width=True,
                        )

                    if envoyer:
                        if not reponse or len(reponse.strip()) < 5:
                            st.warning("Veuillez rédiger une réponse d'au moins 5 caractères.")
                        else:
                            with st.spinner("Analyse de votre réponse en cours..."):
                                r = httpx.post(
                                    f"{API_BASE_URL}/interviews/{session['id']}/repondre",
                                    json={"reponse": reponse},
                                    headers=headers,
                                    timeout=30.0,
                                )
                                if r.status_code == 200:
                                    st.session_state.interview_data = r.json()
                                    st.rerun()
                                else:
                                    st.error(r.json().get("detail", "Erreur lors de l'envoi."))
                    elif cloturer:
                        r = httpx.post(
                            f"{API_BASE_URL}/interviews/{session['id']}/terminer",
                            headers=headers,
                            timeout=15.0,
                        )
                        if r.status_code == 200:
                            st.session_state.interview_data = r.json()
                            st.rerun()

with tab_hist:
    try:
        r_hist = httpx.get(f"{API_BASE_URL}/interviews/", headers=headers, timeout=15.0)
        sessions = r_hist.json() if r_hist.status_code == 200 else []
    except Exception:
        sessions = []

    if not sessions:
        render_empty_state(
            "Aucune simulation enregistrée",
            "Lancez une simulation dans le premier onglet pour consulter vos échanges et scores ici.",
        )
    else:
        for item in sessions:
            with st.container(border=True):
                c1, c2, c3, c4 = st.columns([4, 2, 1.5, 1.5])
                with c1:
                    st.markdown(f"**{item['titre']}**")
                    st.caption(
                        f"Type : {item['type_entretien']} · "
                        f"{item['question_courante_index']}/{item['nb_questions']} questions · "
                        f"{item['date_creation'][:10]}"
                    )
                with c2:
                    if item["statut"] == "termine" and item["score_global"] is not None:
                        st.success(f"Score : {item['score_global']:.1f}/100")
                    else:
                        st.info("En cours")
                with c3:
                    if st.button("Reprendre", key=f"open_iv_{item['id']}", use_container_width=True):
                        r_det = httpx.get(
                            f"{API_BASE_URL}/interviews/{item['id']}",
                            headers=headers,
                            timeout=15.0,
                        )
                        if r_det.status_code == 200:
                            st.session_state.interview_data = r_det.json()
                            st.session_state.interview_id = item["id"]
                            st.rerun()
                with c4:
                    if render_destructive_button("Supprimer", key=f"del_iv_{item['id']}", use_container_width=True):
                        r_del = httpx.delete(
                            f"{API_BASE_URL}/interviews/{item['id']}",
                            headers=headers,
                            timeout=15.0,
                        )
                        if r_del.status_code == 204:
                            if st.session_state.get("interview_id") == item["id"]:
                                st.session_state.pop("interview_id", None)
                                st.session_state.pop("interview_data", None)
                            st.rerun()
