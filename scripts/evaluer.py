"""Script d'évaluation scientifique de SmartHire AI (Cahier des charges section 8).
Mesure de Précision, Rappel, F1 et corrélation de Spearman.
"""

import json
import os
import sys
from scipy.stats import spearmanr
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
backend_dir = os.path.join(BASE_DIR, "backend")
sys.path.insert(0, backend_dir)

from app.database import Base
from app.models.competence import Competence
from app.nlp.referentiel import REFERENTIEL_INITIAL
from app.services.extracteur_competences import ExtracteurCompetences
from app.nlp.embeddings import EmbeddingsManager

# Base de test éphémère SQLite en mémoire
engine = create_engine("sqlite:///:memory:")
Base.metadata.create_all(bind=engine)
Session = sessionmaker(bind=engine)
db = Session()

# Initialisation du référentiel
for nom, cat, syn in REFERENTIEL_INITIAL:
    db.add(Competence(nom=nom, categorie=cat, synonymes=syn))
db.commit()


def evaluer_extraction_competences(dataset):
    """Calcule Précision, Rappel et F1-score sur l'extraction des compétences."""
    extracteur = ExtracteurCompetences()
    vrais_positifs = 0
    faux_positifs = 0
    faux_negatifs = 0

    for sample in dataset:
        texte = sample["cv_texte"]
        attendus = set(sample["competences_cv_attendues"])

        detectes = extracteur.extraire_depuis_texte(texte, db)
        noms_detectes = {c.nom for c in detectes}

        vp = len(noms_detectes.intersection(attendus))
        fp = len(noms_detectes - attendus)
        fn = len(attendus - noms_detectes)

        vrais_positifs += vp
        faux_positifs += fp
        faux_negatifs += fn

    precision = vrais_positifs / (vrais_positifs + faux_positifs) if (vrais_positifs + faux_positifs) > 0 else 0.0
    rappel = vrais_positifs / (vrais_positifs + faux_negatifs) if (vrais_positifs + faux_negatifs) > 0 else 0.0
    f1 = (2 * precision * rappel) / (precision + rappel) if (precision + rappel) > 0 else 0.0

    return precision, rappel, f1


def calculer_score_hybride(comp_cv_noms, offres_comps_attendues, cv_texte):
    somme_ponderee = 0.0
    somme_poids = 0.0

    candidats = list(comp_cv_noms)
    # Ajouter des phrases du CV
    for phrase in cv_texte.split("."):
        if 8 <= len(phrase.strip()) <= 100:
            candidats.append(phrase.strip())

    for oc in offres_comps_attendues:
        nom = oc["nom"]
        poids = 2.0 if oc["obligatoire"] else 1.0

        if nom.lower() in [c.lower() for c in comp_cv_noms]:
            s = 1.0
        else:
            sim, _ = EmbeddingsManager.max_similarite_avec_candidats(nom, candidats)
            s = round(sim, 2) if sim >= 0.50 else 0.0

        somme_ponderee += poids * s
        somme_poids += poids

    return (100 * somme_ponderee / somme_poids) if somme_poids > 0 else 0.0


def calculer_score_mots_cles_purs(comp_cv_noms, offres_comps_attendues):
    somme_ponderee = 0.0
    somme_poids = 0.0
    for oc in offres_comps_attendues:
        nom = oc["nom"]
        poids = 2.0 if oc["obligatoire"] else 1.0
        s = 1.0 if nom.lower() in [c.lower() for c in comp_cv_noms] else 0.0
        somme_ponderee += poids * s
        somme_poids += poids
    return (100 * somme_ponderee / somme_poids) if somme_poids > 0 else 0.0


def main():
    json_path = os.path.join(BASE_DIR, "data", "annotations_test.json")
    with open(json_path, "r", encoding="utf-8") as f:
        dataset = json.load(f)

    print("=================================================================")
    print("      RAPPORT D'ÉVALUATION SCIENTIFIQUE — SMARTHIRE AI          ")
    print("=================================================================\n")

    # 1. Évaluation Extraction
    prec, rap, f1 = evaluer_extraction_competences(dataset)
    print("📊 1. QUALITÉ D'EXTRACTION DES COMPÉTENCES (Jeu annoté) :")
    print(f"   - Précision : {prec * 100:.2f}%")
    print(f"   - Rappel    : {rap * 100:.2f}%")
    print(f"   - F1-Score  : {f1 * 100:.2f}%\n")

    # 2. Corrélation et apport du sémantique (3 variantes)
    notes_humaines = [s["note_humaine"] for s in dataset]
    scores_hybrides = []
    scores_mots_cles = []

    extracteur = ExtracteurCompetences()

    print("📊 2. COMPARAISON DES SCORES PAR PAIRE CV-OFFRE :")
    print(f"   {'Paire':<10} | {'Humain':<8} | {'Mots-clés':<12} | {'SmartHire (Hybride)':<20}")
    print("   " + "-" * 58)

    for s in dataset:
        detectes = extracteur.extraire_depuis_texte(s["cv_texte"], db)
        noms_cv = {c.nom for c in detectes}

        sc_hybride = calculer_score_hybride(noms_cv, s["competences_offre_attendues"], s["cv_texte"])
        sc_mc = calculer_score_mots_cles_purs(noms_cv, s["competences_offre_attendues"])

        scores_hybrides.append(sc_hybride)
        scores_mots_cles.append(sc_mc)

        print(f"   {s['id']:<10} | {s['note_humaine']:<8.1f} | {sc_mc:<12.1f} | {sc_hybride:<20.1f}")

    # Corrélation de rang Spearman
    rho_hybride, _ = spearmanr(scores_hybrides, notes_humaines)
    rho_mc, _ = spearmanr(scores_mots_cles, notes_humaines)

    print("\n📊 3. APPORT DE LA COMPOSANTE SÉMANTIQUE (Corrélation de Spearman) :")
    print(f"   - Mots-clés seuls : rho = {rho_mc:.3f}")
    print(f"   - Approche Hybride SmartHire AI : rho = {rho_hybride:.3f}")
    gain = (rho_hybride - rho_mc)
    print(f"   - Gain apporté par l'IA sémantique : {gain:+.3f}")

    print("\n=================================================================")
    print("             FIN DU RAPPORT D'ÉVALUATION                         ")
    print("=================================================================")


if __name__ == "__main__":
    main()

