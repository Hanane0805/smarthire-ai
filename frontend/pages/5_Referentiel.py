"""Page : Gestion du Référentiel de Compétences (CRUD complet)."""

import os
import streamlit as st
import httpx
import pandas as pd

from components.ui import (
    configure_page,
    render_data_table,
    render_empty_state,
    render_metric_cards,
    render_page_header,
    render_section_heading,
    render_sidebar_navigation,
)

configure_page("Référentiel de compétences", "📚")
render_page_header(
    "Référentiel de compétences",
    "Consultez et gérez les compétences techniques et transversales utilisées par le moteur de matching.",
    "CONFIGURATION",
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


# Récupérer les catégories
categories = ["Toutes les catégories"]
try:
    r_cat = httpx.get(f"{API_BASE_URL}/competences/categories", headers=headers, timeout=10.0)
    if r_cat.status_code == 200:
        categories += r_cat.json()
except Exception:
    pass

# Récupérer toutes les compétences
try:
    r_comp = httpx.get(f"{API_BASE_URL}/competences/", headers=headers, timeout=15.0)
    if r_comp.status_code == 200:
        competences = r_comp.json()
    else:
        st.error("Erreur lors de la récupération des compétences.")
        competences = []
except Exception as e:
    st.error(f"Erreur de communication : {e}")
    competences = []

tab_liste, tab_ajouter = st.tabs(["Explorer les compétences", "Ajouter une compétence"])

# =========================================================================
# ONGLET 1 : EXPLORATION ET MODIFICATION (CRUD)
# =========================================================================
with tab_liste:
    nb_syns = sum(len(c.get("synonymes", [])) for c in competences)
    render_metric_cards(
        [
            ("Compétences", len(competences), None),
            ("Catégories", len(categories) - 1, None),
            ("Synonymes et variantes", nb_syns, None),
        ]
    )

    with st.container(border=True):
        render_section_heading(
            "Explorer le référentiel",
            "Recherchez une compétence par catégorie, nom ou synonyme.",
        )
        col_f1, col_f2 = st.columns([1, 2])
        with col_f1:
            cat_choisie = st.selectbox("Filtrer par catégorie", categories)
        with col_f2:
            search_txt = st.text_input(
                "Rechercher une compétence ou un synonyme",
                placeholder="ex. Python, Docker, AWS, SQL...",
            )

    comps_filtrees = []
    for c in competences:
        if cat_choisie != "Toutes les catégories" and c.get("categorie") != cat_choisie:
            continue
        if search_txt.strip():
            terme = search_txt.lower()
            nom_match = terme in c["nom"].lower()
            syn_match = any(terme in syn.lower() for syn in c.get("synonymes", []))
            if not nom_match and not syn_match:
                continue
        comps_filtrees.append(c)

    if not comps_filtrees:
        render_empty_state(
            "Aucun résultat",
            "Ajustez la catégorie ou la recherche pour afficher des compétences.",
        )
    else:
        df_table = pd.DataFrame([
            {
                "ID": c["id"],
                "Nom": c["nom"],
                "Catégorie": c.get("categorie", "Général"),
                "Synonymes / Alias": ", ".join(c.get("synonymes", [])) if c.get("synonymes") else "—",
            }
            for c in comps_filtrees
        ])
        render_data_table(df_table)

        with st.container(border=True):
            render_section_heading("Actions sur une compétence")
            choix_id = st.selectbox(
                "Sélectionner une compétence",
                [c["id"] for c in comps_filtrees],
                format_func=lambda i: f"#{i} : {next(x['nom'] for x in comps_filtrees if x['id'] == i)} ({next(x['categorie'] for x in comps_filtrees if x['id'] == i)})"
            )
            selected_c = next(c for c in comps_filtrees if c["id"] == choix_id)

            col_act1, col_act2 = st.columns([3, 1])

            with col_act1:
                with st.expander(f"Modifier « {selected_c['nom']} »"):
                    with st.form("form_edit_comp"):
                        new_nom = st.text_input("Nom de la compétence", value=selected_c["nom"])
                        new_cat = st.text_input("Catégorie", value=selected_c.get("categorie", ""))
                        new_syns = st.text_input("Synonymes (séparés par des virgules)", value=", ".join(selected_c.get("synonymes", [])))
                        sub_edit = st.form_submit_button("Sauvegarder les modifications")
                        if sub_edit:
                            if not new_nom.strip():
                                st.error("Le nom est obligatoire.")
                            else:
                                syns_list = [s.strip() for s in new_syns.split(",") if s.strip()]
                                r_put = httpx.put(
                                    f"{API_BASE_URL}/competences/{selected_c['id']}",
                                    json={"nom": new_nom.strip(), "categorie": new_cat.strip(), "synonymes": syns_list},
                                    headers=headers,
                                    timeout=10.0,
                                )
                                if r_put.status_code == 200:
                                    st.success("Compétence mise à jour avec succès !")
                                    st.rerun()
                                else:
                                    st.error(r_put.json().get("detail", "Erreur modification"))

            with col_act2:
                st.write("")
                st.write("")
                if st.button(
                    "Supprimer",
                    icon=":material/delete:",
                    use_container_width=True,
                ):
                    r_del = httpx.delete(f"{API_BASE_URL}/competences/{selected_c['id']}", headers=headers, timeout=10.0)
                    if r_del.status_code == 204:
                        st.success("Compétence supprimée du référentiel !")
                        st.rerun()
                    else:
                        st.error(f"Erreur de suppression ({r_del.status_code})")

    # Export CSV du référentiel
    if competences:
        csv_data = pd.DataFrame(competences).to_csv(index=False).encode("utf-8")
        st.download_button(
            label="Exporter l'ensemble du référentiel (CSV)",
            data=csv_data,
            file_name="referentiel_competences_smarthire.csv",
            mime="text/csv",
        )


# =========================================================================
# ONGLET 2 : AJOUTER UNE NOUVELLE COMPÉTENCE
# =========================================================================
with tab_ajouter:
    render_section_heading("Ajouter une compétence")
    st.caption("Cette compétence sera immédiatement reconnue lors de l'extraction des prochains CVs et offres.")

    with st.container(border=True):
        with st.form("form_add_comp"):
            col_an1, col_an2 = st.columns(2)
            with col_an1:
                nom_aj = st.text_input("Nom de la compétence *", placeholder="ex: Kubernetes, TypeScript, Power BI...")
            with col_an2:
                cat_aj = st.text_input("Catégorie *", placeholder="ex: Cloud / DevOps, Programmation, Data...")

            syns_aj = st.text_input("Synonymes ou abréviations (séparés par des virgules)", placeholder="ex: k8s, kube, orchestrateur")

            submit_add = st.form_submit_button(
                "Enregistrer dans le référentiel",
                type="primary",
                icon=":material/add:",
            )
            if submit_add:
                if not nom_aj.strip() or not cat_aj.strip():
                    st.error("Le nom et la catégorie sont obligatoires.")
                else:
                    syns_arr = [s.strip() for s in syns_aj.split(",") if s.strip()]
                    payload_add = {
                        "nom": nom_aj.strip(),
                        "categorie": cat_aj.strip(),
                        "synonymes": syns_arr,
                    }
                    r_add = httpx.post(f"{API_BASE_URL}/competences/", json=payload_add, headers=headers, timeout=10.0)
                    if r_add.status_code == 201:
                        st.success(f"Compétence « {nom_aj.strip()} » ajoutée au référentiel avec succès.")
                        st.rerun()
                    else:
                        st.error(r_add.json().get("detail", "Erreur lors de l'ajout"))
