"""Page : Administration du référentiel de compétences."""

import os

import streamlit as st
import httpx

from components.ui import (
    configure_page,
    render_empty_state,
    render_metric_cards,
    render_page_header,
    render_section_heading,
    render_sidebar_navigation,
)

configure_page("Administration", "⚙️")
render_page_header(
    "Administration",
    "Accédez aux opérations d'administration du référentiel des compétences.",
    "ESPACE ADMINISTRATEUR",
)

if "token" not in st.session_state or not st.session_state.token:
    st.warning("Veuillez vous connecter depuis la page d'accueil.")
    st.stop()

render_sidebar_navigation(st.session_state.get("user"))
try:
    from config import API_BASE_URL
except ImportError:
    API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")
headers = {"Authorization": f"Bearer {st.session_state.token}"}
user = st.session_state.get("user", {})

if user.get("role") != "administrateur":
    st.error("Accès réservé aux administrateurs.")
    st.stop()

competences_loaded = False
try:
    r = httpx.get(f"{API_BASE_URL}/competences/", headers=headers, timeout=15.0)
    if r.status_code == 200:
        competences = r.json()
        competences_loaded = True
    else:
        competences = []
        st.error(f"Erreur API ({r.status_code}) lors du chargement du référentiel.")
except httpx.ConnectError:
    competences = []
    st.error("Backend injoignable.")

render_metric_cards([("Compétences du référentiel", len(competences), None)])

with st.container(border=True):
    render_section_heading("Référentiel", "Consultez les compétences et leurs synonymes.")
    if not competences_loaded:
        render_empty_state(
            "Référentiel indisponible",
            "Les compétences n’ont pas pu être chargées. Vérifiez la connexion au backend.",
        )
    elif not competences:
        render_empty_state(
            "Aucune compétence disponible",
            "Le référentiel ne contient actuellement aucune compétence.",
        )
    else:
        for c in competences:
            with st.expander(f"{c['nom']} · {c['categorie']}"):
                st.write(f"**Synonymes** : {', '.join(c.get('synonymes', [])) or '—'}")
                st.caption(f"ID #{c['id']}")

with st.container(border=True):
    render_section_heading("Ajouter une compétence")
    with st.form("add_competence"):
        col_nom, col_cat = st.columns([2, 1])
        with col_nom:
            nom = st.text_input("Nom canonique")
        with col_cat:
            cat = st.selectbox("Catégorie", ["technique", "transversale"])
        syn = st.text_input("Synonymes (séparés par des virgules)", placeholder="ml, machine learning, apprentissage automatique")
        submit = st.form_submit_button(
            "Ajouter",
            type="primary",
            icon=":material/add:",
        )
        if submit and nom:
            payload = {
                "nom": nom,
                "categorie": cat,
                "synonymes": [s.strip() for s in syn.split(",") if s.strip()],
            }
            r = httpx.post(f"{API_BASE_URL}/competences/", json=payload, headers=headers, timeout=15.0)
            if r.status_code == 201:
                st.success("Compétence ajoutée.")
                st.rerun()
            else:
                st.error(r.json().get("detail", "Erreur"))
