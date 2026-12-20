"""Routes de statistiques et indicateurs pour le tableau de bord."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models.user import Utilisateur
from app.models.cv import CV
from app.models.offre import OffreEmploi
from app.models.competence import Competence, OffreCompetence
from app.models.analyse import Analyse
from app.core.dependencies import get_current_user
from app.schemas.stats import StatsDashboard, CompetenceFreq
from app.services.llm_client import LLMClient

router = APIRouter()


@router.get("/", response_model=StatsDashboard)
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Retourne les métriques clés de l'application et les compétences les plus recherchées."""
    is_admin = current_user.est_administrateur()

    # Total CVs
    q_cv = db.query(CV)
    if not is_admin:
        q_cv = q_cv.filter(CV.utilisateur_id == current_user.id)
    total_cvs = q_cv.count()

    # Total Offres
    total_offres = db.query(OffreEmploi).count()

    # Total Analyses & Scores
    q_ana = db.query(Analyse)
    if not is_admin:
        q_ana = q_ana.filter(Analyse.utilisateur_id == current_user.id)
    analyses = q_ana.all()
    total_analyses = len(analyses)

    if total_analyses > 0:
        scores = [a.score for a in analyses]
        score_moyen = round(sum(scores) / total_analyses, 1)
        meilleur_score = round(max(scores), 1)
    else:
        score_moyen = 0.0
        meilleur_score = 0.0

    # Top compétences demandées
    top_comps_query = (
        db.query(
            Competence.nom,
            Competence.categorie,
            func.count(OffreCompetence.offre_id).label("freq"),
        )
        .join(OffreCompetence, Competence.id == OffreCompetence.competence_id)
        .group_by(Competence.nom, Competence.categorie)
        .order_by(func.count(OffreCompetence.offre_id).desc())
        .limit(8)
        .all()
    )

    top_competences = [
        CompetenceFreq(nom=nom, categorie=cat, frequence=freq)
        for nom, cat, freq in top_comps_query
    ]

    return StatsDashboard(
        total_cvs=total_cvs,
        total_offres=total_offres,
        total_analyses=total_analyses,
        score_moyen=score_moyen,
        meilleur_score=meilleur_score,
        top_competences=top_competences,
    )


@router.get("/llm-status")
def get_llm_status(current_user: Utilisateur = Depends(get_current_user)):
    """Indique si une API LLM (IA générative) est configurée ou si le mode local est actif."""
    return LLMClient.statut()
