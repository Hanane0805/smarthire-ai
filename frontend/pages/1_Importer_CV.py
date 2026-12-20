"""Page : Importer, gérer et structurer les CVs (CRUD complet)."""

import os
import streamlit as st
import httpx

from components.ui import (
    configure_page,
    render_destructive_button,
    render_empty_state,
    render_page_header,
    render_section_heading,
    render_sidebar_navigation,
    render_stepper,
)

configure_page("Gestion des CV", "📄")
render_page_header(
    "Gestion de mes CV",
    "Importez vos CV PDF, consultez les informations extraites et gérez vos profils enregistrés.",
    "ÉTAPE 1 · PROFILS",
)
if "token" not in st.session_state or not st.session_state.token:
    st.warning("Veuillez vous connecter depuis la page d'accueil pour accéder à vos CV.")
    st.stop()

render_sidebar_navigation(st.session_state.get("user"))
render_stepper(1)

try:
    from config import API_BASE_URL
except ImportError:
    API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")
headers = {"Authorization": f"Bearer {st.session_state.token}"}


def _afficher_details_cv(cv: dict):
    competences = cv.get("competences") or []
    with st.container(border=True):
        render_section_heading(
            f"Compétences identifiées · {len(competences)}",
            "Compétences détectées dans le document et rattachées au référentiel.",
        )
        if competences:
            badges = []
            for c in competences:
                cat = c.get("categorie", "technique")
                color = "blue" if "prog" in cat.lower() or "tech" in cat.lower() else "green"
                badges.append(f":{color}[**{c['nom']}**]")
            st.markdown(" ".join(badges))
        else:
            st.caption("Aucune compétence du référentiel n’a été identifiée dans le texte.")

    elements = cv.get("elements") or []
    exp = [e for e in elements if e.get("type") == "experience"]
    form = [e for e in elements if e.get("type") == "formation"]
    cert = [e for e in elements if e.get("type") == "certification"]

    render_section_heading(
        "Expériences, formations et certifications",
        f"{len(elements)} élément(s) structuré(s) extrait(s) du CV.",
    )

    def afficher_elements(titre: str, items: list, type_element: str):
        with st.container(border=True):
            st.markdown(f"#### {titre} · {len(items)}")
            if not items:
                st.caption(f"Aucun élément de type « {type_element} » isolé.")
                return
            for item in items:
                st.markdown(f"**{item.get('intitule') or 'Intitulé non renseigné'}**")
                organisme = item.get("organisme")
                periode = item.get("periode")
                if organisme or periode:
                    details = [value for value in (organisme, periode) if value]
                    st.caption(" · ".join(details))
                if type_element == "experience" and item.get("description"):
                    st.write(item["description"])
                st.divider()

    c1, c2, c3 = st.columns(3)

    with c1:
        afficher_elements("Expériences", exp, "experience")
    with c2:
        afficher_elements("Formations", form, "formation")
    with c3:
        afficher_elements("Certifications", cert, "certification")

    with st.expander("Afficher le texte intégral extrait du PDF"):
        st.text_area("Texte brut", value=cv.get("texte_brut", ""), height=250, disabled=True)


tab_upload, tab_mes_cvs = st.tabs(["Importer un CV", "Mes CV enregistrés"])

# =========================================================================
# ONGLET 1 : TÉLÉVERSER UN NOUVEAU CV
# =========================================================================
with tab_upload:
    with st.container(border=True):
        render_section_heading(
            "Ajouter un nouveau CV",
            "Déposez un fichier PDF. Son contenu sera extrait et structuré pour préparer l’analyse.",
        )
        uploaded = st.file_uploader(
            "Glissez-déposez votre CV ici, ou choisissez un fichier",
            type=["pdf"],
            help="Seuls les fichiers PDF sont acceptés.",
        )
        st.caption("Format accepté : PDF.")

        if uploaded is not None:
            st.info(f"Fichier sélectionné : {uploaded.name}")
            if st.button(
                "Analyser et structurer ce CV",
                type="primary",
                icon=":material/auto_awesome:",
                use_container_width=True,
            ):
                files = {"file": (uploaded.name, uploaded.getvalue(), "application/pdf")}
                with st.spinner("Extraction du texte, détection des sections et matching des compétences..."):
                    try:
                        r = httpx.post(
                            f"{API_BASE_URL}/cv/",
                            files=files,
                            headers=headers,
                            timeout=35.0,
                        )
                        if r.status_code == 201:
                            cv = r.json()
                            st.session_state.cv_id = cv["id"]
                            st.success(f"CV « {cv['nom_fichier']} » enregistré avec succès (ID #{cv['id']}).")
                            _afficher_details_cv(cv)

                            if st.button(
                                "Passer à l'étape 2 : sélectionner une offre",
                                icon=":material/arrow_forward:",
                                type="primary",
                            ):
                                st.switch_page("pages/2_Saisir_Offre.py")
                        else:
                            st.error(f"Erreur d'import : {r.json().get('detail', r.text)}")
                    except httpx.ConnectError:
                        st.error("Impossible de contacter le backend FastAPI sur le port 8000.")
                    except Exception as e:
                        st.error(f"Erreur : {e}")
        else:
            render_empty_state(
                        "Déposez votre CV pour commencer",
                        "SmartHire AI extraira les informations disponibles et les compétences détectées dans le document.",
            )


# =========================================================================
# ONGLET 2 : MES CVS ENREGISTRÉS (CRUD)
# =========================================================================
with tab_mes_cvs:
    try:
        r_list = httpx.get(f"{API_BASE_URL}/cv/", headers=headers, timeout=10.0)
        if r_list.status_code == 200:
            mes_cvs = r_list.json()
            if not mes_cvs:
                render_empty_state(
                    "Aucun CV enregistré",
                    "Importez votre premier CV dans l’onglet « Importer un CV ».",
                )
            else:
                st.caption(f"{len(mes_cvs)} CV enregistré(s)")

                for debut in range(0, len(mes_cvs), 3):
                    colonnes = st.columns(3)
                    for colonne, cv in zip(colonnes, mes_cvs[debut : debut + 3]):
                        with colonne:
                            with st.container(border=True):
                                st.markdown(f"#### CV · #{cv['id']}")
                                st.write(cv.get("nom_fichier") or "Nom de fichier non renseigné")
                                date_import = cv.get("date_import")
                                if date_import:
                                    st.caption(
                                        f"Importé le {str(date_import)[:16].replace('T', ' ')}"
                                    )
                                st.caption(
                                    f"{len(cv.get('competences', []))} compétences · "
                                    f"{len(cv.get('elements', []))} sections"
                                )
                                if st.session_state.get("cv_id") == cv["id"]:
                                    st.success("Sélectionné pour l’analyse")

                with st.container(border=True):
                    render_section_heading(
                        "Actions sur un CV",
                        "Sélectionnez un profil pour l’analyse ou gérez son enregistrement.",
                    )
                    choix_cv_id = st.selectbox(
                        "Sélectionner un CV",
                        [c["id"] for c in mes_cvs],
                        format_func=lambda i: f"#{i} — {next(x['nom_fichier'] for x in mes_cvs if x['id'] == i)}"
                    )
                    selected_cv = next(c for c in mes_cvs if c["id"] == choix_cv_id)

                    col_a1, col_a2, col_a3 = st.columns([2, 2, 1])

                    with col_a1:
                        if st.button(
                            "Sélectionner pour l'analyse",
                            type="primary",
                            icon=":material/check_circle:",
                            use_container_width=True,
                        ):
                            st.session_state.cv_id = selected_cv["id"]
                            st.success(f"CV #{selected_cv['id']} prêt pour l'analyse comparative !")

                    with col_a2:
                        with st.expander("Renommer ce CV"):
                            with st.form("form_rename_cv"):
                                nouveau_nom = st.text_input("Nouveau nom de fichier", value=selected_cv["nom_fichier"])
                                sub_rn = st.form_submit_button("Sauvegarder le nom")
                                if sub_rn:
                                    if nouveau_nom.strip():
                                        r_rn = httpx.put(
                                            f"{API_BASE_URL}/cv/{selected_cv['id']}",
                                            json={"nom_fichier": nouveau_nom.strip()},
                                            headers=headers,
                                            timeout=10.0,
                                        )
                                        if r_rn.status_code == 200:
                                            st.success("Nom mis à jour avec succès !")
                                            st.rerun()
                                        else:
                                            st.error(r_rn.json().get("detail", "Erreur renommage"))

                    with col_a3:
                        if render_destructive_button(
                            "Supprimer",
                            key=f"delete-cv-{selected_cv['id']}",
                            icon=":material/delete:",
                        ):
                            r_del = httpx.delete(f"{API_BASE_URL}/cv/{selected_cv['id']}", headers=headers, timeout=10.0)
                            if r_del.status_code == 204:
                                st.success("CV supprimé !")
                                if st.session_state.get("cv_id") == selected_cv["id"]:
                                    st.session_state.cv_id = None
                                st.rerun()
                            else:
                                st.error(f"Erreur de suppression ({r_del.status_code})")

                with st.expander("Voir le profil détaillé de ce CV"):
                    _afficher_details_cv(selected_cv)

    except Exception as e:
        st.warning(f"Impossible de récupérer la liste des CVs : {e}")
