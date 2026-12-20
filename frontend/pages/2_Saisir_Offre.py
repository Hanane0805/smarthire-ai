"""Page : Saisir, modifier et gérer les offres d'emploi (CRUD complet)."""

import os
import streamlit as st
import httpx

from components.ui import (
    configure_page,
    render_empty_state,
    render_page_header,
    render_offer_catalog_card,
    render_section_heading,
    render_sidebar_navigation,
    render_stepper,
)

configure_page("Offres d'emploi", "💼")
render_page_header(
    "Gestion des offres",
    "Créez et structurez les besoins de recrutement qui alimentent vos analyses de compatibilité.",
    "ESPACE RECRUTEMENT · ÉTAPE 02",
)
if "token" not in st.session_state or not st.session_state.token:
    st.warning("Veuillez vous connecter depuis la page d'accueil.")
    st.stop()

render_sidebar_navigation(st.session_state.get("user"))
render_stepper(2)

try:
    from config import API_BASE_URL
except ImportError:
    API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")
headers = {"Authorization": f"Bearer {st.session_state.token}"}


def _afficher_details_offre(offre: dict):
    st.divider()

    # 1. Compétences détectées
    competences = offre.get("competences", [])
    render_section_heading(f"Compétences identifiées ({len(competences)})")

    if competences:
        obligatoires = [c for c in competences if c.get("obligatoire", True)]
        souhaitees = [c for c in competences if not c.get("obligatoire", True)]

        c_req, c_souh = st.columns(2)
        with c_req:
            st.markdown(f"##### Requises / obligatoires ({len(obligatoires)})")
            if obligatoires:
                badges = [f":red[**{c['nom']}**]" for c in obligatoires]
                st.markdown(" ".join(badges))
            else:
                st.caption("Aucune compétence marquée comme strictement obligatoire.")

        with c_souh:
            st.markdown(f"##### Souhaitées / atouts ({len(souhaitees)})")
            if souhaitees:
                badges = [f":orange[**{c['nom']}**]" for c in souhaitees]
                st.markdown(" ".join(badges))
            else:
                st.caption("Aucune compétence marquée comme atout secondaire.")
    else:
        st.info("Aucune compétence du référentiel détectée dans le texte.")

    st.divider()

    # 2. Exigences clés découpées
    exigences = offre.get("exigences", [])
    render_section_heading(f"Exigences et responsabilités ({len(exigences)} points clés)")
    if exigences:
        for ex in exigences:
            st.markdown(f"- {ex}")
    else:
        st.caption("Aucune liste spécifique détectée.")


tab_nouvelle, tab_catalogue = st.tabs(["Saisir une nouvelle offre", "Catalogue des offres"])

# =========================================================================
# ONGLET 1 : NOUVELLE OFFRE
# =========================================================================
with tab_nouvelle:
    render_section_heading(
        "Créer une offre",
        "Renseignez les informations du poste et son descriptif pour préparer l'analyse.",
    )
    with st.container(border=True):
        st.markdown("#### Informations du poste")
        st.caption("Les champs marqués d'un astérisque sont obligatoires.")
        col_t, col_e = st.columns([2, 1])
        with col_t:
            titre = st.text_input(
                "Intitulé du poste *",
                placeholder="ex. Lead Développeur Python / Data Engineer",
            )
        with col_e:
            entreprise = st.text_input(
                "Entreprise (optionnel)",
                placeholder="ex. Airbus, Doctolib, Société Générale",
            )

        texte = st.text_area(
            "Descriptif du poste *",
            height=300,
            placeholder="Collez ici les missions, exigences techniques indispensables, compétences souhaitées et profil recherché.",
            help="Le descriptif doit contenir au moins 50 caractères.",
        )

        if st.button(
            "Analyser et enregistrer l'offre",
            type="primary",
            icon=":material/auto_awesome:",
            use_container_width=True,
        ):
            if not titre.strip() or len(texte.strip()) < 50:
                st.error(
                    "Le titre est obligatoire et le texte de l'offre doit contenir au moins 50 caractères."
                )
            else:
                with st.spinner(
                    "Détection de l'entreprise, extraction des exigences et classification des compétences..."
                ):
                    try:
                        payload = {
                            "titre": titre.strip(),
                            "entreprise": entreprise.strip() if entreprise else None,
                            "texte_brut": texte.strip(),
                        }
                        r = httpx.post(
                            f"{API_BASE_URL}/offres/",
                            json=payload,
                            headers=headers,
                            timeout=30.0,
                        )
                        if r.status_code == 201:
                            nouvelle_offre = r.json()
                            st.session_state.offre_id = nouvelle_offre["id"]
                            st.success(
                                f"Offre #{nouvelle_offre['id']} enregistrée avec succès."
                            )
                            _afficher_details_offre(nouvelle_offre)

                            if st.session_state.get("cv_id"):
                                st.info(
                                    "Votre CV et votre offre sont prêts. Passez à l'étape suivante pour calculer le score."
                                )
                                if st.button(
                                    "Passer à l'étape 3 : résultats et scoring"
                                ):
                                    st.switch_page("pages/3_Resultats.py")
                        else:
                            st.error(
                                r.json().get(
                                    "detail", "Erreur lors de l'enregistrement."
                                )
                            )
                    except Exception as e:
                        st.error(f"Erreur : {e}")


# =========================================================================
# ONGLET 2 : CATALOGUE ET GESTION DES OFFRES (CRUD)
# =========================================================================
with tab_catalogue:
    render_section_heading(
        "Votre catalogue",
        "Parcourez les postes enregistrés et choisissez une offre pour la gérer.",
    )
    try:
        r_offres = httpx.get(f"{API_BASE_URL}/offres/", headers=headers, timeout=10.0)
        if r_offres.status_code == 200:
            offres_list = r_offres.json()
            if not offres_list:
                render_empty_state(
                    "Aucune offre enregistrée",
                    "Créez une offre depuis l’onglet « Saisir une nouvelle offre ».",
                )
            else:
                nombre_offres = len(offres_list)
                libelle_offres = "offre enregistrée" if nombre_offres == 1 else "offres enregistrées"
                st.caption(f"{nombre_offres} {libelle_offres}")

                for debut in range(0, nombre_offres, 2):
                    colonnes_cartes = st.columns(2)
                    for colonne, offre in zip(
                        colonnes_cartes,
                        offres_list[debut : debut + 2],
                    ):
                        with colonne:
                            date_saisie = str(offre.get("date_saisie") or "")
                            render_offer_catalog_card(
                                offer_id=offre["id"],
                                title=offre["titre"],
                                company=offre.get("entreprise"),
                                competency_count=len(
                                    offre.get("competences", [])
                                ),
                                date=date_saisie[:16].replace("T", " "),
                                description=offre.get("texte_brut"),
                            )

                with st.container(border=True):
                    render_section_heading(
                        "Gérer une offre",
                        "Sélectionnez un poste pour le choisir pour une analyse, le modifier ou le supprimer.",
                    )
                    choix_offre_id = st.selectbox(
                        "Offre à gérer",
                        [o["id"] for o in offres_list],
                        format_func=lambda i: (
                            f"#{i} : "
                            f"{next(x['titre'] for x in offres_list if x['id'] == i)} "
                            f"({next(x['entreprise'] for x in offres_list if x['id'] == i) or 'Entreprise standard'})"
                        ),
                    )
                    selected_offre = next(
                        o for o in offres_list if o["id"] == choix_offre_id
                    )

                    col_select, col_delete = st.columns([2, 1])

                    with col_select:
                        if st.button(
                            "Sélectionner pour l'analyse en cours",
                            type="primary",
                            use_container_width=True,
                        ):
                            st.session_state.offre_id = selected_offre["id"]
                            st.success(f"Offre #{selected_offre['id']} sélectionnée !")
                            if st.session_state.get("cv_id"):
                                st.switch_page("pages/3_Resultats.py")

                    with col_delete:
                        if st.button("Supprimer l'offre", use_container_width=True):
                            r_del = httpx.delete(
                                f"{API_BASE_URL}/offres/{selected_offre['id']}",
                                headers=headers,
                                timeout=10.0,
                            )
                            if r_del.status_code == 204:
                                st.success("Offre supprimée !")
                                if st.session_state.get("offre_id") == selected_offre["id"]:
                                    st.session_state.offre_id = None
                                st.rerun()
                            else:
                                st.error(f"Erreur de suppression ({r_del.status_code})")

                    with st.expander(
                        "Modifier cette offre (titre, entreprise, descriptif)"
                    ):
                        with st.form("form_edit_offre"):
                            edit_titre = st.text_input(
                                "Titre de l'offre",
                                value=selected_offre.get("titre", ""),
                            )
                            edit_ent = st.text_input(
                                "Entreprise",
                                value=selected_offre.get("entreprise", "") or "",
                            )
                            edit_txt = st.text_area(
                                "Descriptif complet",
                                value=selected_offre.get("texte_brut", ""),
                                height=200,
                            )
                            sub_edit = st.form_submit_button(
                                "Enregistrer les modifications"
                            )
                            if sub_edit:
                                if (
                                    not edit_titre
                                    or not edit_txt
                                    or len(edit_txt.strip()) < 50
                                ):
                                    st.error(
                                        "Le titre et un descriptif d'au moins 50 caractères sont requis."
                                    )
                                else:
                                    r_put = httpx.put(
                                        f"{API_BASE_URL}/offres/{selected_offre['id']}",
                                        json={
                                            "titre": edit_titre,
                                            "entreprise": edit_ent,
                                            "texte_brut": edit_txt,
                                        },
                                        headers=headers,
                                        timeout=20.0,
                                    )
                                    if r_put.status_code == 200:
                                        st.success(
                                            "Offre modifiée avec succès et compétences réévaluées !"
                                        )
                                        st.rerun()
                                    else:
                                        st.error(
                                            r_put.json().get(
                                                "detail",
                                                "Erreur lors de la modification",
                                            )
                                        )

                    with st.expander("Voir les détails et compétences de cette offre"):
                        _afficher_details_offre(selected_offre)

    except Exception as e:
        st.warning(f"Impossible de récupérer la liste des offres : {e}")
