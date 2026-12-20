# Cahier des charges — SmartHire AI

> Source : document original fourni par l'équipe pédagogique.
> Version abrégée — pour le texte complet, voir le document Word d'origine.

## 1. Contexte

SmartHire AI est une application web qui compare un CV et une offre d'emploi,
calcule un score de correspondance indicatif et propose des pistes d'amélioration.

**Principe directeur** : outil d'aide, transparent et explicable ; l'utilisateur garde la décision.

## 2. Stack technique

| Couche | Technologie |
| --- | --- |
| Interface | Streamlit |
| Backend | FastAPI |
| Base de données | PostgreSQL |
| NLP / IA | spaCy, sentence-transformers, similarité cosinus |
| Automatisation | n8n |
| Déploiement | Docker Compose |
| Tests | pytest |

## 3. Fonctionnalités

- F1 Analyse du CV (PDF)
- F2 Analyse de l'offre
- F3 Extraction des compétences
- F4 Score de correspondance (0–100%)
- F5 Analyse comparative
- F6 Recommandations
- F7 Historique
- F8 Authentification
- F9 Automatisation n8n

## 4. Répartition du travail

- **Membre 1** : Backend & base de données
- **Membre 2** : NLP — traitement des documents
- **Membre 3** : NLP — score & recommandations
- **Membre 4** : Interface, n8n & évaluation

## 5. Formulaire du score

Score = 100 × Σ(w_i × s_i) / Σ(w_i)

où :
- w_i = poids de la compétence i (obligatoire > souhaitée)
- s_i = 1 si trouvée explicitement, similarité si > seuil, 0 sinon
