"""Page : Historique des analyses et Comparateur Multi-Candidats (EF11 & EF12)."""

import json
import os
import streamlit as st
import httpx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from components.ui import (
    configure_page,
    render_data_table,
    render_empty_state,
    render_metric_cards,
    render_page_header,
    render_section_heading,
    render_sidebar_navigation,
)

configure_page("Historique et comparateur", "🗂️")
render_page_header(
    "Historique et comparateur",
    "Retrouvez les analyses précédentes, filtrez les résultats et comparez plusieurs profils.",
    "SUIVI DES ANALYSES",
)
if "token" not in st.session_state or not st.session_state.token:
    st.warning("Veuillez vous connecter depuis la page d'accueil pour accéder à votre historique.")
    st.stop()

render_sidebar_navigation(st.session_state.get("user"))

try:
    from config import API_BASE_URL
except ImportError:
    API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")
headers = {"Authorization": f"Bearer {st.session_state.token}"}

# Chargement de la liste des analyses
try:
    r = httpx.get(f"{API_BASE_URL}/analyses/", headers=headers, timeout=15.0)
    if r.status_code != 200:
        st.error(f"Erreur API ({r.status_code}) lors de la récupération de l'historique.")
        analyses = []
    else:
        analyses = r.json()
except httpx.ConnectError:
    st.error("Serveur Backend injoignable. Assurez-vous que l'API est démarrée.")
    analyses = []
except Exception as e:
    st.error(f"Erreur : {e}")
    analyses = []

if not analyses:
    render_empty_state(
        "Aucune analyse enregistrée",
        "Lancez une analyse depuis la page « Résultats d'analyse » pour la retrouver ici.",
    )
    st.stop()

tab_liste, tab_comparer = st.tabs(["Historique des analyses", "Comparateur de candidats"])


# =========================================================================
# ONGLET 1 : LISTE ET FILTRES (EF11)
# =========================================================================
with tab_liste:
    # KPI cards
    scores = [a["score"] for a in analyses]
    moy_score = sum(scores) / len(scores) if scores else 0
    max_score = max(scores) if scores else 0
    nb_offres = len(set(a["offre_titre"] for a in analyses))

    render_metric_cards(
        [
            ("Analyses", len(analyses), None),
            ("Score moyen", f"{moy_score:.1f}%", None),
            ("Meilleur score", f"{max_score:.1f}%", None),
            ("Offres ciblées", nb_offres, None),
        ]
    )

    with st.container(border=True):
        render_section_heading(
            "Filtrer l’historique",
            "Affinez la liste par candidat, offre ou score minimum.",
        )
        col_search, col_filtre_offre, col_filtre_score = st.columns([2, 2, 2])
        with col_search:
            recherche = st.text_input("Recherche par CV ou candidat", placeholder="ex. Data, Développeur, Dupont...")
        with col_filtre_offre:
            offres_distinctes = ["Toutes les offres"] + sorted(list(set(a["offre_titre"] for a in analyses)))
            filtre_offre = st.selectbox("Filtrer par poste", offres_distinctes)
        with col_filtre_score:
            score_min = st.slider("Score minimum (%)", 0, 100, 0, step=5)

    # Filtrage des données
    analyses_filtrees = []
    for a in analyses:
        if filtre_offre != "Toutes les offres" and a["offre_titre"] != filtre_offre:
            continue
        if a["score"] < score_min:
            continue
        if recherche.strip():
            terme = recherche.lower()
            if terme not in a["cv_nom"].lower() and terme not in a["offre_titre"].lower() and terme not in str(a["id"]):
                continue
        analyses_filtrees.append(a)

    if not analyses_filtrees:
        render_empty_state(
            "Aucun résultat pour ces filtres",
            "Modifiez la recherche, l’offre ou le score minimum pour élargir la liste.",
        )
    else:
        df = pd.DataFrame(analyses_filtrees)
        df["Date"] = pd.to_datetime(df["date_analyse"]).dt.strftime("%d/%m/%Y %H:%M")
        
        def badge_score(s):
            if s >= 75:
                return "Excellent"
            elif s >= 50:
                return "Moyen"
            else:
                return "Insuffisant"
        
        df["Niveau"] = df["score"].apply(badge_score)
        df_display = df.rename(columns={
            "id": "ID",
            "cv_nom": "CV / Candidat",
            "offre_titre": "Offre d'emploi",
            "score": "Score (%)",
        })[["ID", "Date", "CV / Candidat", "Offre d'emploi", "Score (%)", "Niveau"]]

        render_data_table(df_display)

        with st.container(border=True):
            render_section_heading("Actions sur une analyse")
            col_act1, col_act2 = st.columns([3, 1])
            with col_act1:
                choix_id = st.selectbox(
                    "Sélectionner une analyse",
                    [a["id"] for a in analyses_filtrees],
                    format_func=lambda i: f"Analyse #{i} — {next(x['cv_nom'] for x in analyses_filtrees if x['id'] == i)} ({next(x['score'] for x in analyses_filtrees if x['id'] == i):.1f}%)"
                )
            with col_act2:
                st.write("")
                st.write("")
                col_b1, col_b2 = st.columns(2)
                with col_b1:
                    if st.button(
                        "Ouvrir",
                        type="primary",
                        icon=":material/open_in_new:",
                        use_container_width=True,
                    ):
                        st.session_state.analyse_id = choix_id
                        st.session_state.analyse_data = None
                        st.switch_page("pages/3_Resultats.py")
                with col_b2:
                    if st.button(
                        "Supprimer",
                        icon=":material/delete:",
                        use_container_width=True,
                    ):
                        try:
                            rdel = httpx.delete(f"{API_BASE_URL}/analyses/{choix_id}", headers=headers, timeout=10.0)
                            if rdel.status_code == 204:
                                st.success(f"Analyse #{choix_id} supprimée.")
                                st.rerun()
                            else:
                                st.error(f"Erreur suppression ({rdel.status_code})")
                        except Exception as ex:
                            st.error(f"Erreur : {ex}")


# =========================================================================
# ONGLET 2 : COMPARATEUR MULTI-CANDIDATS (EF11)
# =========================================================================
with tab_comparer:
    render_section_heading("Comparateur de candidats", "Confrontez les scores, les compétences et les écarts de plusieurs analyses.")
    st.caption("Sélectionnez 2 ou 3 analyses pour confronter directement leurs compétences, scores et lacunes face aux exigences du poste.")

    with st.container(border=True):
        col_comp_off, col_comp_sel = st.columns([1, 2])
        with col_comp_off:
            offre_cible = st.selectbox(
                "Cibler une offre d'emploi",
                ["Toutes"] + sorted(list(set(a["offre_titre"] for a in analyses))),
                key="comp_offre_filtre"
            )

        options_candidats = [
            a for a in analyses
            if offre_cible == "Toutes" or a["offre_titre"] == offre_cible
        ]

        with col_comp_sel:
            selected_ids = st.multiselect(
                "Sélectionner des profils à comparer",
                options=[a["id"] for a in options_candidats],
                default=[a["id"] for a in options_candidats[:min(3, len(options_candidats))]] if len(options_candidats) >= 2 else [],
                format_func=lambda i: f"#{i} : {next(x['cv_nom'] for x in options_candidats if x['id'] == i)} — Score: {next(x['score'] for x in options_candidats if x['id'] == i):.1f}%"
            )

    if len(selected_ids) < 2:
        st.info("Sélectionnez au moins deux candidats pour lancer la comparaison côte à côte.")
    elif len(selected_ids) > 4:
        st.warning("Pour une lisibilité optimale, sélectionnez au maximum quatre candidats.")
    else:
        # Charger les détails complets de chaque analyse sélectionnée
        details_candidats = []
        with st.spinner("Chargement des profils comparatifs..."):
            for aid in selected_ids:
                try:
                    resp = httpx.get(f"{API_BASE_URL}/analyses/{aid}", headers=headers, timeout=15.0)
                    if resp.status_code == 200:
                        details_candidats.append(resp.json())
                except Exception as e:
                    st.error(f"Erreur de chargement pour l'analyse #{aid}: {e}")

        if len(details_candidats) >= 2:
            st.divider()

            # 1. Cartes de Score et Podium
            # Trier par score décroissant
            classement = sorted(details_candidats, key=lambda x: x["score"], reverse=True)

            render_section_heading("Classement et scores globaux")
            rank_labels = ["1er", "2e", "3e", "4e"]
            score_metrics = []
            for idx, cand in enumerate(classement):
                nom_cv = cand["cv"]["nom_fichier"] if cand.get("cv") else f"Candidat #{cand['id']}"
                sc = cand["score"]
                offre_nom = cand["offre"]["titre"] if cand.get("offre") else "—"
                delta = f"Poste : {offre_nom}"
                if moy_score > 0:
                    delta += f" · {sc - moy_score:+.1f}% vs moyenne"
                score_metrics.append(
                    (
                        f"{rank_labels[idx]} · {nom_cv}",
                        f"{sc:.1f}%",
                        delta,
                    )
                )
            render_metric_cards(score_metrics)

            # 2. Graphique comparatif
            render_section_heading("Comparaison graphique des scores")
            noms_bar = [c["cv"]["nom_fichier"] if c.get("cv") else f"#{c['id']}" for c in details_candidats]
            scores_bar = [c["score"] for c in details_candidats]
            
            fig_bar = px.bar(
                x=noms_bar,
                y=scores_bar,
                labels={"x": "Candidats", "y": "Score de correspondance (%)"},
                text=[f"{s:.1f}%" for s in scores_bar],
                color=scores_bar,
                color_continuous_scale=["#B8B4FF", "#6258E8", "#14213D"],
                range_y=[0, 100]
            )
            fig_bar.update_layout(
                height=350,
                margin=dict(l=20, r=20, t=20, b=20),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#202a42"),
                xaxis=dict(showgrid=False),
                yaxis=dict(gridcolor="#edf0f5"),
                coloraxis_showscale=False,
            )
            with st.container(border=True):
                st.plotly_chart(fig_bar, use_container_width=True)

            # 3. Matrice détaillée des compétences face aux exigences
            render_section_heading("Matrice comparative des compétences")
            st.caption("Couverture des compétences demandées par l'offre par chacun des candidats sélectionnés.")

            # Récupérer l'ensemble des compétences requises
            toutes_competences = set()
            for cand in details_candidats:
                for d in cand.get("details", []):
                    toutes_competences.add((d.get("competence_nom", "—"), d.get("poids", 1.0) >= 2.0))

            matrice_data = []
            for comp_nom, est_obligatoire in sorted(toutes_competences, key=lambda x: (not x[1], x[0])):
                row = {
                    "Compétence requise": comp_nom,
                    "Type": "Obligatoire" if est_obligatoire else "Souhaitée"
                }
                for cand in details_candidats:
                    nom_c = cand["cv"]["nom_fichier"] if cand.get("cv") else f"Candidat #{cand['id']}"
                    det_match = next((d for d in cand.get("details", []) if d.get("competence_nom") == comp_nom), None)
                    if det_match:
                        stt = det_match.get("statut", "")
                        sc_brut = det_match.get("score_brut", 0.0)
                        if stt == "presente" or sc_brut >= 0.95:
                            val = "Acquise"
                        elif stt == "partielle" or sc_brut >= 0.50:
                            val = f"Partielle ({int(sc_brut*100)}%)"
                        else:
                            val = "Manquante"
                    else:
                        val = "Non détectée"
                    row[nom_c] = val
                matrice_data.append(row)

            df_matrice = pd.DataFrame(matrice_data)
            render_data_table(df_matrice)

            # 4. Synthèse et Export (EF12)
            render_section_heading("Export du rapport comparatif")
            with st.container(border=True):
                col_exp_csv, col_exp_json = st.columns(2)
                with col_exp_csv:
                    csv_data = df_matrice.to_csv(index=False).encode("utf-8")
                    st.download_button(
                        label="Télécharger la matrice comparative (CSV)",
                        data=csv_data,
                        file_name="comparatif_candidats_smarthire.csv",
                        mime="text/csv",
                        use_container_width=True,
                    )

                with col_exp_json:
                    synth_json = {
                        "date_comparaison": str(pd.Timestamp.now()),
                        "nombre_candidats": len(details_candidats),
                        "classement": [
                            {
                                "rang": idx + 1,
                                "candidat": c["cv"]["nom_fichier"] if c.get("cv") else f"#{c['id']}",
                                "score": c["score"],
                                "offre": c["offre"]["titre"] if c.get("offre") else "—"
                            }
                            for idx, c in enumerate(classement)
                        ],
                        "matrice_competences": matrice_data
                    }
                    st.download_button(
                        label="Télécharger la synthèse complète (JSON)",
                        data=json.dumps(synth_json, indent=2, ensure_ascii=False),
                        file_name="comparatif_candidats_smarthire.json",
                        mime="application/json",
                        use_container_width=True,
                    )

            # Avertissement éthique ENF9
            st.info(
                "**Rappel éthique (ENF9)** : Ce comparatif est un outil d'aide à la décision basé sur des similarités textuelles sémantiques. "
                "Il ne remplace en aucun cas le jugement humain d'un recruteur et ne constitue pas un rejet automatique."
            )
