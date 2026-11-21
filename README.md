# SmartHire AI — Système intelligent de correspondance CV–offre d'emploi

Application web d'aide à la candidature qui compare un CV et une offre d'emploi,
calcule un score de correspondance indicatif et propose des pistes d'amélioration.

> Outil d'aide, transparent et explicable ; l'utilisateur garde la décision.
> Le système ne prend aucune décision de recrutement.

## Stack technique

| Couche        | Technologie                                   |
| ------------- | --------------------------------------------- |
| Interface     | Streamlit                                     |
| Backend       | FastAPI                                       |
| Base de données | PostgreSQL                                  |
| NLP / IA      | spaCy, sentence-transformers, similarité cosinus |
| Automatisation | n8n                                          |
| Déploiement   | Docker Compose                                |
| Tests         | pytest                                        |

## Démarrage rapide

```bash
# 1. Cloner le dépôt
git clone https://github.com/<votre-org>/smarthire-ai.git
cd smarthire-ai

# 2. Copier les variables d'environnement
cp .env.example .env

# 3. Lancer tous les services
docker compose up --build

# 4. Accéder aux applications
#    - FastAPI (Swagger UI) : http://localhost:8000/docs
#    - Streamlit             : http://localhost:8501
#    - n8n                   : http://localhost:5678
#    - PostgreSQL            : localhost:5432
```

## Structure du projet

```
smarthire-ai/
├── backend/          # API FastAPI (modèles, routes, services, NLP)
├── frontend/         # Application Streamlit
├── n8n/              # Workflows n8n exportés
├── data/             # Référentiel de compétences, CV et offres d'exemple
├── docs/             # Cahier des charges, diagrammes UML, doc API
├── scripts/          # Scripts utilitaires (init DB, seed, tests)
└── docker-compose.yml # Orchestration de tous les services
```

## Fonctionnalités principales

- **F1** Import et analyse d'un CV PDF
- **F2** Extraction des exigences d'une offre d'emploi
- **F3** Extraction et normalisation des compétences (référentiel)
- **F4** Score de correspondance indicatif 0–100 %
- **F5** Analyse comparative (compétences communes, manquantes, points forts)
- **F6** Recommandations personnalisées
- **F7** Historique des analyses
- **F8** Authentification des utilisateurs
- **F9** Workflows automatisés n8n (notification, résumé hebdo, alertes)

## Équipe (4 membres)

| Membre  | Rôle                                              |
| ------- | ------------------------------------------------- |
| Membre 1 | Backend & base de données (FastAPI, PostgreSQL)   |
| Membre 2 | IA/NLP — traitement des documents (PDF, extraction) |
| Membre 3 | IA/NLP — score & recommandations (embeddings)     |
| Membre 4 | Interface, automatisation n8n & évaluation        |

## Documentation

- Cahier des charges : `docs/cahier-des-charges.md`
- Diagrammes UML : `docs/diagrams/`
- API OpenAPI : `docs/api/openapi.json` (générée au démarrage)

## Licence

Projet académique — usage pédagogique.
