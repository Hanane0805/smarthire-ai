"""Page : Résultats de l'analyse (score, analyse comparative EF9, recommandations, export EF12)."""

import json
import os
import streamlit as st
import httpx
import plotly.graph_objects as go
import pandas as pd

from components.ui import (
    configure_page,
    render_data_table,
    render_empty_state,
    render_metric_cards,
    render_page_header,
    render_section_heading,
    render_sidebar_navigation,
    render_stepper,
)

configure_page("Résultats de l'analyse", "📊")
render_page_header(
    "Analyse de compatibilité",
    "Comparez les exigences d'une offre avec les compétences extraites du CV sélectionné.",
    "ÉTAPE 3 · MATCHING",
)
if "token" not in st.session_state or not st.session_state.token:
    st.warning("Veuillez vous connecter depuis la page d'accueil.")
    st.stop()

render_sidebar_navigation(st.session_state.get("user"))
render_stepper(3)

try:
    from config import API_BASE_URL
except ImportError:
    API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")
headers = {"Authorization": f"Bearer {st.session_state.token}"}

cv_id = st.session_state.get("cv_id")
offre_id = st.session_state.get("offre_id")

with st.container(border=True):
    render_section_heading("Périmètre de l’analyse")
    col_info1, col_info2, col_act = st.columns([2, 2, 2])
    with col_info1:
        if cv_id:
            st.success(f"CV sélectionné : **#{cv_id}**")
        else:
            st.warning("Aucun CV sélectionné (étape 1).")

    with col_info2:
        if offre_id:
            st.success(f"Offre sélectionnée : **#{offre_id}**")
        else:
            st.warning("Aucune offre sélectionnée (étape 2).")

    with col_act:
        if cv_id and offre_id:
            if st.button(
                "(Re)lancer l'analyse",
                type="primary",
                icon=":material/auto_awesome:",
                use_container_width=True,
            ):
                with st.spinner("Comparaison sémantique par IA en cours..."):
                    try:
                        r = httpx.post(
                            f"{API_BASE_URL}/analyses/",
                            json={"cv_id": cv_id, "offre_id": offre_id},
                            headers=headers,
                            timeout=60.0,
                        )
                        if r.status_code == 201:
                            st.session_state.analyse_id = r.json()["id"]
                            st.session_state.analyse_data = r.json()
                            st.rerun()
                        else:
                            st.error(r.json().get("detail", "Erreur lors de l'analyse"))
                    except Exception as e:
                        st.error(f"Erreur de communication : {e}")

# Charger l'analyse
analyse = st.session_state.get("analyse_data")
if not analyse and st.session_state.get("analyse_id"):
    try:
        r = httpx.get(f"{API_BASE_URL}/analyses/{st.session_state.analyse_id}", headers=headers, timeout=15.0)
        if r.status_code == 200:
            analyse = r.json()
            st.session_state.analyse_data = analyse
    except Exception:
        pass

if not analyse:
    render_empty_state(
        "Votre analyse apparaîtra ici",
        "Sélectionnez un CV et une offre, puis lancez l’analyse pour consulter les résultats.",
    )
    st.stop()


# ---------------- AFFICHAGE DES RÉSULTATS ---------------- #
score = analyse.get("score", 0.0)
details = analyse.get("details", [])
recommandations = analyse.get("recommandations", [])

st.divider()

col_gauge, col_resume = st.columns([1, 2])

with col_gauge:
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        number={"suffix": "%", "font": {"size": 42}},
        domain={"x": [0, 1], "y": [0, 1]},
        title={"text": "Score indicatif de correspondance", "font": {"size": 18}},
        gauge={
            "axis": {"range": [0, 100], "tickwidth": 1},
            "bar": {"color": "#6258E8"},
            "steps": [
                {"range": [0, 45], "color": "#FCE8E8"},
                {"range": [45, 70], "color": "#FFF4D8"},
                {"range": [70, 100], "color": "#E4F3EC"},
            ],
            "threshold": {"line": {"color": "#14213D", "width": 3}, "value": score},
        },
    ))
    fig.update_layout(
        height=300,
        margin=dict(t=50, b=10, l=25, r=25),
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#202a42"),
    )
    with st.container(border=True):
        st.plotly_chart(fig, use_container_width=True)

with col_resume:
    render_section_heading("Synthèse de l'adéquation")
    presentes = [d for d in details if d["statut"] == "presente"]
    partielles = [d for d in details if d["statut"] == "partielle"]
    manquantes = [d for d in details if d["statut"] == "non detectee"]

    render_metric_cards(
        [
            ("Compétences présentes", len(presentes), None),
            ("Correspondances partielles", len(partielles), None),
            ("Non détectées", len(manquantes), None),
        ]
    )

    st.caption("**Principe directeur :** Ce score est indicatif et transparent. Il évalue l'adéquation textuelle et sémantique de vos compétences face aux exigences du poste.")


# ---------------- ANALYSE COMPARATIVE (EF9) ---------------- #
st.divider()
render_section_heading("Analyse comparative détaillée (EF9)")

tab_tous, tab_forts, tab_partiels, tab_manquants = st.tabs([
    f"Vue globale ({len(details)})",
    f"Points forts ({len(presentes)})",
    f"Correspondances partielles ({len(partielles)})",
    f"Écarts à valoriser ({len(manquantes)})",
])

with tab_tous:
    if details:
        rows = []
        for d in details:
            statut_badge = {"presente": "Présente", "partielle": "Partielle (sémantique)", "non detectee": "Non détectée"}.get(d["statut"], d["statut"])
            rows.append({
                "Statut": statut_badge,
                "Compétence attendue": d.get("competence_nom", f"#{d['competence_id']}"),
                "Similarité IA": f"{int(d.get('similarite', 0) * 100)}%",
                "Importance": "Obligatoire (poids 2)" if d.get("poids", 1.0) >= 2.0 else "Souhaitée (poids 1)",
            })
        render_data_table(pd.DataFrame(rows))
    else:
        st.info("Aucun détail disponible.")

with tab_forts:
    if presentes:
        st.success("Ces compétences ont été explicitement détectées dans votre CV :")
        for d in presentes:
            obl = "Obligatoire" if d.get("poids", 1.0) >= 2.0 else "Souhaitée"
            st.markdown(f"- **{d.get('competence_nom')}** · {obl} — Adéquation : **100%**")
    else:
        st.caption("Aucune compétence directement validée.")

with tab_partiels:
    if partielles:
        st.warning("Ces compétences sont couvertes indirectement grâce à la similarité sémantique :")
        for d in partielles:
            obl = "Obligatoire" if d.get("poids", 1.0) >= 2.0 else "Souhaitée"
            st.markdown(f"- **{d.get('competence_nom')}** ({obl}) — Proximité sémantique estimée : **{int(d.get('similarite', 0)*100)}%**")
            st.caption("Conseil : Explicitez cette compétence nommément dans votre CV pour sécuriser la validation.")
    else:
        st.caption("Aucune compétence partielle identifiée.")

with tab_manquants:
    if manquantes:
        st.error("Compétences requises par l'offre non détectées dans votre document :")
        for d in manquantes:
            obl = "Requise prioritaire" if d.get("poids", 1.0) >= 2.0 else "Atout supplémentaire"
            st.markdown(f"- **{d.get('competence_nom')}** ({obl})")
        st.caption("« Non détectée » signifie que le terme n'apparaît pas dans le CV, pas que vous ne possédez pas la compétence.")
    else:
        st.success("Félicitations ! Aucune compétence requise n'est manquante.")


# ---------------- RECOMMANDATIONS D'AMÉLIORATION (EF10) ---------------- #
st.divider()
render_section_heading("Recommandations personnalisées (EF10)")

if recommendations := analyse.get("recommandations"):
    col_rec1, col_rec2 = st.columns(2)
    for i, rec in enumerate(recommendations):
        prio = rec.get("priorite", "moyenne")
        color = {"haute": "red", "moyenne": "orange", "basse": "green"}.get(prio, "gray")
        badge_prio = f":{color}[**Priorité {prio.upper()}**]"
        titre_type = "Amélioration du CV" if rec.get("type") == "amelioration_cv" else "Compétence à développer"

        target_col = col_rec1 if i % 2 == 0 else col_rec2
        with target_col:
            with st.container(border=True):
                st.markdown(f"##### {titre_type} — {badge_prio}")
                st.write(rec.get("texte"))
else:
    st.info("Aucune recommandation générée pour cette analyse.")


# ---------------- EXPORT DU RAPPORT (EF12) ---------------- #
st.divider()
render_section_heading("Exporter le rapport d'analyse (EF12)")

rapport_md = f"""# Rapport d'analyse SmartHire AI
**Date :** {analyse.get('date_analyse', '')[:19]}
**Score indicatif de correspondance :** {score}%

## 1. Synthèse
- Compétences validées : {len(presentes)}
- Compétences partielles : {len(partielles)}
- Compétences non détectées : {len(manquantes)}

## 2. Détail par critère
"""
for d in details:
    rapport_md += f"- [{d['statut'].upper()}] {d.get('competence_nom')} (Similarité: {int(d.get('similarite', 0)*100)}%, Poids: {d.get('poids')})\n"

rapport_md += "\n## 3. Recommandations\n"
for r in recommandations:
    rapport_md += f"- [{r.get('priorite', '').upper()}] ({r.get('type')}) : {r.get('texte')}\n"

with st.container(border=True):
    col_exp1, col_exp2 = st.columns(2)
    with col_exp1:
        st.download_button(
            label="Télécharger le rapport (Markdown / Texte)",
            data=rapport_md,
            file_name=f"rapport_smarthire_analyse_{analyse['id']}.md",
            mime="text/markdown",
            use_container_width=True,
        )

    with col_exp2:
        st.download_button(
            label="Télécharger les données brutes (JSON)",
            data=json.dumps(analyse, indent=2, ensure_ascii=False),
            file_name=f"donnees_analyse_{analyse['id']}.json",
            mime="application/json",
            use_container_width=True,
        )

st.divider()
render_section_heading(
    "Se préparer pour ce poste",
    "Passez un quiz ciblé ou simulez un entretien à partir de ce CV et de cette offre.",
)
with st.container(border=True):
    col_q, col_i = st.columns(2)
    with col_q:
        st.page_link(
            "pages/6_Quiz.py",
            label="Lancer un Quiz CV × Offre",
            icon=":material/quiz:",
            use_container_width=True,
        )
    with col_i:
        st.page_link(
            "pages/7_Interview.py",
            label="Simuler un entretien",
            icon=":material/forum:",
            use_container_width=True,
        )
