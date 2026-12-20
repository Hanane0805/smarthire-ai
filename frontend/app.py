"""
SmartHire AI — Application Streamlit.
Tableau de bord d'accueil, profil utilisateur et navigation du parcours.
"""

from html import escape
import os
import streamlit as st
import httpx
import pandas as pd
import plotly.express as px

from components.ui import (
    configure_page,
    render_empty_state,
    render_data_table,
    render_metric_cards,
    render_page_header,
    render_section_heading,
    render_sidebar_navigation,
    render_stepper,
)

try:
    from config import API_BASE_URL
except ImportError:
    API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")

configure_page("SmartHire AI")


# ----- Gestion de session -----
def init_session():
    defaults = {
        "token": None,
        "user": None,
        "cv_id": None,
        "offre_id": None,
        "analyse_id": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


init_session()


def api_headers():
    if st.session_state.token:
        return {"Authorization": f"Bearer {st.session_state.token}"}
    return {}


def api_call(method: str, path: str, **kwargs):
    """Appel API avec gestion des erreurs de connexion."""
    url = f"{API_BASE_URL}{path}"
    kwargs.setdefault("headers", api_headers())
    kwargs.setdefault("timeout", 15.0)
    try:
        return httpx.request(method, url, **kwargs)
    except httpx.ConnectError:
        st.error("Impossible de contacter le backend FastAPI sur http://localhost:8000.")
        return None
    except httpx.TimeoutException:
        st.error("Le backend met trop de temps à répondre.")
        return None
    except Exception as e:
        st.error(f"Erreur inattendue : {e}")
        return None


def check_backend_status():
    """Vérifie si le backend est accessible."""
    try:
        base_url = API_BASE_URL.replace("/api/v1", "").rstrip("/")
        r = httpx.get(f"{base_url}/", timeout=3.0)
        return r.status_code == 200
    except Exception:
        return False


backend_online = check_backend_status()
render_sidebar_navigation(
    st.session_state.get("user") if st.session_state.token else None,
    backend_online=backend_online,
)


# =========================================================================
# CONTENU PRINCIPAL
# =========================================================================
if not st.session_state.token:
    render_page_header(
        "Le recrutement, avec une lecture plus claire",
        "Analysez les CV et les offres avec une aide sémantique conçue pour éclairer la décision humaine.",
        "SMART HIRE AI · RECRUTEMENT AUGMENTÉ",
    )
    left, right = st.columns([1.15, 0.85], gap="large")
    with left:
        render_section_heading("Du profil à l’opportunité, en quelques étapes")
        st.markdown(
            "Centralisez les CV et les offres, puis consultez une analyse de compatibilité "
            "qui met en évidence les compétences présentes, partielles ou non détectées."
        )
        st.markdown(
            '<div class="sh-auth-note"><strong>Une aide, pas une décision.</strong><br>'
            "Les résultats sont indicatifs et la décision finale reste humaine.</div>",
            unsafe_allow_html=True,
        )
        st.markdown("**Votre espace réunit**")
        st.markdown(
            "- Import et structuration des CV PDF\n"
            "- Gestion des offres et de leurs compétences\n"
            "- Analyse de compatibilité et historique"
        )

    with right:
        with st.container(border=True):
            st.markdown("### Bienvenue")
            st.caption("Connectez-vous ou créez un compte candidat.")
            tab_login, tab_register = st.tabs(["Connexion", "Créer un compte"])

            with tab_login:
                with st.form("login_form"):
                    email = st.text_input("Adresse email", placeholder="nom@entreprise.com")
                    mdp = st.text_input("Mot de passe", type="password")
                    submit = st.form_submit_button(
                        "Se connecter",
                        type="primary",
                        use_container_width=True,
                    )
                    if submit:
                        if not email or not mdp:
                            st.error("Veuillez renseigner votre email et votre mot de passe.")
                        else:
                            r = api_call(
                                "POST",
                                "/auth/login",
                                json={"email": email, "mot_de_passe": mdp},
                            )
                            if r and r.status_code == 200:
                                data = r.json()
                                st.session_state.token = data["access_token"]
                                st.session_state.user = data["utilisateur"]
                                st.success(f"Bienvenue, {data['utilisateur']['nom']} !")
                                st.rerun()
                            elif r:
                                st.error("Email ou mot de passe incorrect.")

            with tab_register:
                with st.form("register_form"):
                    nom_r = st.text_input("Nom complet *")
                    email_r = st.text_input("Adresse email *")
                    mdp_r = st.text_input(
                        "Mot de passe (8 caractères minimum) *",
                        type="password",
                    )
                    submit_r = st.form_submit_button(
                        "Créer mon compte",
                        type="primary",
                        use_container_width=True,
                    )
                    if submit_r:
                        if not nom_r or not email_r or not mdp_r:
                            st.error("Tous les champs sont obligatoires.")
                        elif len(mdp_r) < 8:
                            st.error("Le mot de passe doit contenir au moins 8 caractères.")
                        else:
                            r = api_call(
                                "POST",
                                "/auth/register",
                                json={
                                    "nom": nom_r,
                                    "email": email_r,
                                    "mot_de_passe": mdp_r,
                                },
                            )
                            if r and r.status_code == 201:
                                st.success(
                                    "Compte créé avec succès. Vous pouvez maintenant vous connecter."
                                )
                            elif r:
                                st.error(
                                    r.json().get("detail", "Erreur lors de l'inscription.")
                                )

    st.stop()

user_info = st.session_state.user or {}
candidate_name = str(user_info.get("nom") or "").strip() or "Candidat"
render_page_header(
    f"Bonjour, {candidate_name}",
    "SmartHire AI vous aide à organiser vos CV, explorer les offres et comprendre vos analyses de compatibilité.",
    "ESPACE CANDIDAT",
)


def _api_list(path: str, label: str):
    response = api_call("GET", path)
    if response is None:
        return None
    if response.status_code != 200:
        st.error(f"Impossible de charger {label} (API {response.status_code}).")
        return None
    try:
        data = response.json()
    except ValueError:
        st.error(f"La réponse de l'API pour {label} est illisible.")
        return None
    if not isinstance(data, list):
        st.error(f"La réponse de l'API pour {label} n'a pas le format attendu.")
        return None
    return data


stats_data = {}
stats_loaded = False
cvs = None
offres = None
analyses = None
if backend_online:
    response_stats = api_call("GET", "/stats/")
    if response_stats and response_stats.status_code == 200:
        try:
            stats_data = response_stats.json()
            stats_loaded = isinstance(stats_data, dict)
        except ValueError:
            st.error("La réponse des statistiques est illisible.")
    elif response_stats:
        st.error(f"Impossible de charger les statistiques (API {response_stats.status_code}).")

    cvs = _api_list("/cv/", "vos CV")
    offres = _api_list("/offres/", "les offres")
    analyses = _api_list("/analyses/", "vos analyses")
else:
    st.warning("Le backend FastAPI est hors ligne. Les données du tableau de bord sont indisponibles.")

scores = []
if analyses is not None:
    for analyse in analyses:
        try:
            scores.append(float(analyse["score"]))
        except (KeyError, TypeError, ValueError):
            continue

score_moyen = round(sum(scores) / len(scores), 1) if scores else None
meilleur_score = round(max(scores), 1) if scores else None
stats_analyses_count = stats_data.get("total_analyses", 0)
if (
    analyses is None
    and stats_loaded
    and isinstance(stats_analyses_count, int)
    and stats_analyses_count > 0
):
    try:
        score_moyen = float(stats_data["score_moyen"])
        meilleur_score = float(stats_data["meilleur_score"])
    except (KeyError, TypeError, ValueError):
        score_moyen = None
        meilleur_score = None

cv_count = len(cvs) if cvs is not None else "—"
if cvs is None and stats_loaded:
    cv_count = stats_data.get("total_cvs", "—")
offer_count = len(offres) if offres is not None else "—"
if offres is None and stats_loaded:
    offer_count = stats_data.get("total_offres", "—")
analysis_count = len(analyses) if analyses is not None else "—"
if analyses is None and stats_loaded:
    analysis_count = stats_data.get("total_analyses", "—")
metric_values = [
    ("CV importés", cv_count, None),
    ("Offres disponibles", offer_count, None),
    ("Analyses effectuées", analysis_count, None),
    ("Score moyen", f"{score_moyen:.1f}%" if score_moyen is not None else "—", None),
    ("Meilleur score", f"{meilleur_score:.1f}%" if meilleur_score is not None else "—", None),
]
render_metric_cards(metric_values)

tab_vue, tab_profil = st.tabs(["Vue d'ensemble", "Mon profil et paramètres"])

with tab_vue:
    col_act, col_chart = st.columns([1, 1])

    with col_act:
        render_section_heading("Votre parcours candidat")
        with st.container(border=True):
            cv_ids = {cv.get("id") for cv in cvs or []}
            offre_ids = {offre.get("id") for offre in offres or []}
            selected_cv_id = st.session_state.get("cv_id")
            selected_offre_id = st.session_state.get("offre_id")
            has_selected_cv = (
                selected_cv_id in cv_ids if cvs is not None else bool(selected_cv_id)
            )
            has_selected_offer = (
                selected_offre_id in offre_ids
                if offres is not None
                else bool(selected_offre_id)
            )
            current_step = (
                1 if not has_selected_cv else 2 if not has_selected_offer else 3
            )
            render_stepper(current_step)

            if cvs is None or offres is None:
                st.caption("La progression est partielle car certaines données n'ont pas pu être chargées.")
            elif not cvs:
                st.caption("Commencez par importer un CV pour démarrer votre parcours.")
            elif not has_selected_cv:
                st.caption("Choisissez un CV enregistré ou importez-en un nouveau.")
            elif not offres:
                st.caption("Votre CV est prêt. Aucune offre n'est actuellement disponible.")
            elif not has_selected_offer:
                st.caption("Votre CV est prêt. Sélectionnez une offre pour continuer.")
            else:
                st.caption("Votre CV et votre offre sont sélectionnés : lancez l'analyse de compatibilité.")

            c_btn1, c_btn2 = st.columns(2)
            with c_btn1:
                if st.button(
                    "Importer ou choisir un CV",
                    icon=":material/description:",
                    use_container_width=True,
                ):
                    st.switch_page("pages/1_Importer_CV.py")
                if st.button(
                    "Voir les résultats",
                    icon=":material/auto_awesome:",
                    type="primary",
                    use_container_width=True,
                ):
                    st.switch_page("pages/3_Resultats.py")
            with c_btn2:
                if st.button(
                    "Consulter les offres",
                    icon=":material/work:",
                    use_container_width=True,
                ):
                    st.switch_page("pages/2_Saisir_Offre.py")
                if st.button(
                    "Historique et comparateur",
                    icon=":material/history:",
                    use_container_width=True,
                ):
                    st.switch_page("pages/4_Historique.py")

    with col_chart:
        render_section_heading("Compétences les plus recherchées")
        top_comps = stats_data.get("top_competences", [])
        if stats_loaded and top_comps:
            df_comps = pd.DataFrame(top_comps)
            fig = px.bar(
                df_comps,
                x="frequence",
                y="nom",
                orientation="h",
                labels={"frequence": "Nombre d'offres", "nom": "Compétence"},
                color="frequence",
                color_continuous_scale=["#c5c1ff", "#6558e8", "#17213d"],
            )
            fig.update_layout(
                height=300,
                margin=dict(l=20, r=20, t=10, b=10),
                yaxis=dict(autorange="reversed", showgrid=False),
                xaxis=dict(gridcolor="#e8ebf3"),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#1d2942"),
                coloraxis_showscale=False,
            )
            with st.container(border=True):
                st.plotly_chart(fig, use_container_width=True)
        elif stats_loaded:
            render_empty_state(
                "Aucune donnée à afficher",
                "Les compétences les plus recherchées apparaîtront lorsque des offres seront disponibles.",
            )
        else:
            render_empty_state(
                "Statistiques indisponibles",
                "Le graphique sera affiché lorsque les statistiques seront accessibles.",
            )

    col_recent, col_skills = st.columns([1.2, 0.8])
    with col_recent:
        render_section_heading("Activité récente", "Vos dernières analyses enregistrées.")
        if analyses is None:
            render_empty_state(
                "Activité indisponible",
                "Vos analyses n'ont pas pu être chargées depuis le backend.",
            )
        elif not analyses:
            render_empty_state(
                "Aucune analyse récente",
                "Lancez une analyse CV/offre pour voir apparaître votre activité ici.",
            )
        else:
            recentes = analyses[:5]
            lignes = []
            for analyse in recentes:
                date_analyse = analyse.get("date_analyse")
                try:
                    date_affichee = (
                        pd.to_datetime(date_analyse).strftime("%d/%m/%Y %H:%M")
                        if date_analyse
                        else "—"
                    )
                except (TypeError, ValueError):
                    date_affichee = "—"
                try:
                    score_affiche = f"{float(analyse['score']):.1f}%"
                except (KeyError, TypeError, ValueError):
                    score_affiche = "—"
                lignes.append(
                    {
                        "Date": date_affichee,
                        "CV": analyse.get("cv_nom") or "—",
                        "Offre": analyse.get("offre_titre") or "—",
                        "Score": score_affiche,
                    }
                )
            render_data_table(pd.DataFrame(lignes))
            if recentes[0].get("id") is not None and st.button(
                "Ouvrir la dernière analyse",
                type="primary",
                icon=":material/open_in_new:",
            ):
                st.session_state.analyse_id = recentes[0]["id"]
                st.session_state.analyse_data = None
                st.switch_page("pages/3_Resultats.py")

    with col_skills:
        render_section_heading("Compétences de vos CV")
        if cvs is None:
            render_empty_state(
                "Compétences indisponibles",
                "Les CV n'ont pas pu être chargés pour le moment.",
            )
        else:
            competences = {}
            for cv in cvs:
                for competence in cv.get("competences", []):
                    nom = str(competence.get("nom") or "").strip()
                    if nom:
                        competences[nom] = competence.get("categorie", "")

            if not competences:
                render_empty_state(
                    "Aucune compétence détectée",
                    "Les compétences issues de vos CV apparaîtront ici après leur import.",
                )
            else:
                noms_competences = sorted(competences, key=str.casefold)
                st.caption(
                    f"{len(noms_competences)} compétences distinctes détectées dans "
                    f"{len(cvs)} CV."
                )
                badges = "".join(
                    f'<span class="sh-offer-badge">{escape(nom)}</span>'
                    for nom in noms_competences[:12]
                )
                with st.container(border=True):
                    st.markdown(
                        f'<div class="sh-offer-badges">{badges}</div>',
                        unsafe_allow_html=True,
                    )
                    restantes = len(noms_competences) - 12
                    if restantes > 0:
                        st.caption(f"{restantes} autres compétences dans vos CV.")

with tab_profil:
    render_section_heading("Gestion de mon profil")
    user_info = st.session_state.user

    col_p1, col_p2 = st.columns(2, gap="large")

    with col_p1:
        with st.container(border=True):
            st.markdown("##### Mettre à jour mes informations")
            with st.form("form_update_profil"):
                nom_edit = st.text_input("Nom complet", value=user_info.get("nom", ""))
                email_edit = st.text_input("Adresse email", value=user_info.get("email", ""))
                sub_p = st.form_submit_button(
                    "Enregistrer les modifications",
                    type="primary",
                )
                if sub_p:
                    r_up = api_call("PUT", "/auth/me", json={"nom": nom_edit, "email": email_edit})
                    if r_up and r_up.status_code == 200:
                        st.session_state.user = r_up.json()
                        st.success("Informations mises à jour.")
                        st.rerun()
                    elif r_up:
                        st.error(r_up.json().get("detail", "Erreur lors de la mise à jour"))

    with col_p2:
        with st.container(border=True):
            st.markdown("##### Modifier mon mot de passe")
            with st.form("form_change_password"):
                old_pwd = st.text_input("Mot de passe actuel", type="password")
                new_pwd = st.text_input("Nouveau mot de passe (8 caractères minimum)", type="password")
                sub_pwd = st.form_submit_button(
                    "Changer mon mot de passe",
                    type="primary",
                )
                if sub_pwd:
                    if not old_pwd or not new_pwd:
                        st.error("Veuillez remplir les deux champs de mot de passe.")
                    elif len(new_pwd) < 8:
                        st.error("Le nouveau mot de passe doit contenir au moins 8 caractères.")
                    else:
                        r_pwd = api_call("PUT", "/auth/me/password", json={
                            "ancien_mot_de_passe": old_pwd,
                            "nouveau_mot_de_passe": new_pwd,
                        })
                        if r_pwd and r_pwd.status_code == 200:
                            st.success("Mot de passe modifié avec succès.")
                        elif r_pwd:
                            st.error(r_pwd.json().get("detail", "Erreur lors du changement de mot de passe"))

st.caption("SmartHire AI · Une aide à la décision humaine")
