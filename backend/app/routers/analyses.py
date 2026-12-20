"""Routes des analyses : calcul du score, historique, détails."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.nlp.embeddings import EmbeddingsUnavailableError
from app.database import get_db
from app.models.user import Utilisateur
from app.models.cv import CV
from app.models.offre import OffreEmploi
from app.models.analyse import Analyse
from app.core.dependencies import get_current_user
from app.schemas.analyse import AnalyseCreate, AnalyseRead, AnalyseResume
from app.services.calculateur_score import CalculateurScore, NoCriteriaAvailableError
from app.services.generateur_recommandations import GenerateurRecommandations
from app.services.webhook_notifier import WebhookNotifier

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/", response_model=AnalyseRead, status_code=201)
def lancer_analyse(
    payload: AnalyseCreate,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Lance une analyse CV × offre et enregistre le résultat."""
    cv = db.query(CV).filter(
        CV.id == payload.cv_id, CV.utilisateur_id == current_user.id
    ).first()
    if not cv:
        raise HTTPException(status_code=404, detail="CV introuvable")
    offre = db.query(OffreEmploi).filter(OffreEmploi.id == payload.offre_id).first()
    if not offre:
        raise HTTPException(status_code=404, detail="Offre introuvable")

    # Pipeline d'analyse (à brancher sur les vrais services)
    calculateur = CalculateurScore()
    try:
        score, details = calculateur.calculer(cv, offre, db)
    except NoCriteriaAvailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "Aucun critère exploitable n'a été détecté dans cette offre. "
                "Vérifiez son contenu ou complétez le référentiel de compétences."
            ),
        ) from exc
    except EmbeddingsUnavailableError as exc:
        logger.exception("Le modèle d'embeddings est indisponible pendant l'analyse.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "L'analyse sémantique est temporairement indisponible. "
                "Réessayez plus tard."
            ),
        ) from exc

    analyse = Analyse(
        utilisateur_id=current_user.id,
        cv_id=cv.id,
        offre_id=offre.id,
        score=score,
        version_modele="0.1.0",
    )
    meilleurs_candidats = {
        detail.competence_id: detail.meilleur_candidat for detail in details
    }
    db.add(analyse)
    db.flush()  # pour avoir analyse.id

    for d in details:
        d.analyse_id = analyse.id
        db.add(d)

    # Génération des recommandations
    generateur = GenerateurRecommandations()
    for rec in generateur.generer(
        analyse,
        details,
        cv_texte=cv.texte_brut,
        offre_titre=offre.titre,
    ):
        db.add(rec)

    db.commit()
    db.refresh(analyse)
    for detail in analyse.details:
        detail.meilleur_candidat = meilleurs_candidats.get(detail.competence_id)

    # Déclencher le webhook n8n (notification)
    WebhookNotifier().notifier_analyse(analyse.id)

    return analyse


@router.get("/", response_model=list[AnalyseResume])
def lister_analyses(
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    """Historique des analyses de l'utilisateur courant."""
    analyses = (
        db.query(Analyse)
        .filter(Analyse.utilisateur_id == current_user.id)
        .order_by(Analyse.date_analyse.desc())
        .all()
    )
    result = []
    for a in analyses:
        result.append(
            AnalyseResume(
                id=a.id,
                cv_nom=a.cv.nom_fichier if a.cv else "—",
                offre_titre=a.offre.titre if a.offre else "—",
                score=a.score,
                date_analyse=a.date_analyse,
            )
        )
    return result


@router.get("/{analyse_id}", response_model=AnalyseRead)
def get_analyse(
    analyse_id: int,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    a = db.query(Analyse).filter(
        Analyse.id == analyse_id, Analyse.utilisateur_id == current_user.id
    ).first()
    if not a:
        raise HTTPException(status_code=404, detail="Analyse introuvable")
    return a


@router.delete("/{analyse_id}", status_code=status.HTTP_204_NO_CONTENT)
def supprimer_analyse(
    analyse_id: int,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user),
):
    a = db.query(Analyse).filter(
        Analyse.id == analyse_id, Analyse.utilisateur_id == current_user.id
    ).first()
    if not a:
        raise HTTPException(status_code=404, detail="Analyse introuvable")
    db.delete(a)
    db.commit()
