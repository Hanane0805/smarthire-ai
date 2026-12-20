# SmartHire AI — Système intelligent de correspondance CV–offre d'emploi

[![Tests](https://img.shields.io/badge/pytest-17%20passed%20(100%25)-brightgreen.svg)]()
[![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.11-blue.svg)]()
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688.svg)]()
[![Streamlit](https://img.shields.io/badge/Streamlit-1.39-FF4B4B.svg)]()
[![HuggingFace](https://img.shields.io/badge/SentenceTransformers-MiniLM--L12-yellow.svg)]()

Application web intelligente d'aide au recrutement qui analyse et compare un CV et une offre d'emploi, calcule un **score de correspondance sémantique explicable** et fournit des recommandations concrètes.

> ⚖️ **Principe éthique fondamental (ENF9)** : Outil d'aide à la décision humaine, transparent et explicable. Le recruteur conserve l'entière responsabilité du choix final ; le système ne prend aucune décision automatisée d'embauche ou de rejet.

---

## 🚀 Démarrage rapide

### Démonstration isolée sous Windows / Python 3.10

Le venv `.venv` présent sur certaines machines peut avoir été créé avec un
autre interpréteur. Pour ne pas le modifier ni mélanger ses paquets, créez un
environnement séparé :

```powershell
py -3.10 -m venv .venv-demo
.\.venv-demo\Scripts\python.exe -m pip install -r requirements.txt -r frontend\requirements.txt
.\.venv-demo\Scripts\python.exe prepare_demo.py
```

Le bootstrap demande l'adresse e-mail puis le mot de passe administrateur sans
afficher ce dernier. Un mot de passe d'au moins 12 caractères est exigé. Il
utilise exclusivement `sqlite:///smarthire_demo.db`, construit le schéma à
partir du profil `_PRE_0002` approuvé comme **spécification de reconstruction**
(et non comme preuve du schéma historique), applique 0001 puis 0002, vérifie
chaque étape et initialise enfin les compétences et l'administrateur.

Si `smarthire_demo.db` existe déjà, le bootstrap refuse de continuer; il ne
l'écrase jamais et ne supprime pas un fichier partiellement préparé. Il ne
consulte ni ne modifie `smarthire.db`, `test.db`, ni une base PostgreSQL.

Lancement séparé après préparation (chaque terminal Windows a son propre
environnement) :

```powershell
# Terminal 1 — backend FastAPI
$env:DATABASE_URL = "sqlite:///smarthire_demo.db"
.\.venv-demo\Scripts\python.exe run_backend.py

# Terminal 2 — frontend Streamlit
$env:API_BASE_URL = "http://localhost:8000/api/v1"
.\.venv-demo\Scripts\python.exe run_frontend.py
```

`run_all.bat` lance les deux processus en utilisant `.venv-demo` et impose
explicitement la base de démonstration SQLite. Il refuse de démarrer si le venv
ou la base démo sont absents.

### Configuration obligatoire de la base

Le backend, Alembic et le diagnostic de schéma utilisent tous `DATABASE_URL`.
Cette variable est obligatoire : aucune base par défaut ni bascule vers SQLite
n'est effectuée. L'environnement du processus a priorité sur les fichiers `.env`;
le projet lit le `.env` à la racine, puis celui de `backend/` s'il existe.

Pour un développement local en SQLite, depuis PowerShell :

```powershell
$env:DATABASE_URL = "sqlite:///smarthire_demo.db"
.\.venv-demo\Scripts\python.exe run_backend.py
```

Le chemin SQLite relatif est résolu depuis la racine du projet, indépendamment
du répertoire courant. Préparez d'abord cette base avec `prepare_demo.py`;
n'utilisez pas une base existante pour une première démonstration. Pour
PostgreSQL, configurez une URL complète avec hôte et nom de base. Docker
Compose fournit déjà `DATABASE_URL` au backend. Utilisez
la même variable dans le terminal où vous lancez Alembic ou
`python -m app.schema_diagnostic` depuis `backend/`.

Le démarrage normal de l'API ne crée plus le schéma. Il vérifie que les tables
et colonnes attendues existent avant d'initialiser les compétences ou le compte
administrateur; si le schéma est absent/incomplet, il s'arrête sans créer de
table ni de donnée.
Pour une base locale jetable uniquement, un bootstrap manuel du schéma courant
est disponible :

```powershell
Push-Location backend
python -m app.init_db
Pop-Location
```

Cette commande explicite utilise `create_all()` : elle crée les tables manquantes,
mais ne met pas à niveau celles déjà présentes et ne remplace pas une migration
Alembic. Ne l'utilisez pas pour adopter ou mettre à niveau une base existante.

### Option 1 : Lancement Windows en 1 clic (sans Docker)
Double-cliquez directement sur :
```bat
run_all.bat
```
Ce script démarre automatiquement le Backend FastAPI (port 8000) et le Frontend Streamlit (port 8501).

### Option 2 : Lancement en ligne de commande
```powershell
# 1. Démarrer le Backend FastAPI
python run_backend.py

# 2. Dans un second terminal, démarrer l'interface Streamlit
python run_frontend.py
```

### Option 3 : Lancement via Docker Compose (Stack complète avec n8n et PostgreSQL)
```bash
docker compose up --build
```

### 🌐 Points d'accès
* **Interface Web (Streamlit)** : [http://localhost:8501](http://localhost:8501)
* **API & Documentation interactive (Swagger UI)** : [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
* **Spécification OpenAPI (JSON)** : `docs/api/openapi.json`
* **Orchestrateur n8n** : [http://localhost:5678](http://localhost:5678) (identifiants par défaut : `admin` / `changeme`)

### OCR des CV PDF

L'extraction de texte utilise d'abord pdfplumber et applique Tesseract aux pages sans texte exploitable. Sous Windows, installez Tesseract dans `C:\Program Files\Tesseract-OCR\tesseract.exe` avec les langues `fra` et `eng`. L'image Docker installe Tesseract et ces deux langues lors de sa construction.

---

## 🛠️ Stack technique

| Composant | Technologie | Rôle |
| :--- | :--- | :--- |
| **Frontend** | Streamlit, Plotly, Pandas | Interface multi-pages réactive, visualisations graphiques, comparateur |
| **Backend API** | FastAPI, Pydantic v2 | API RESTful asynchrone, validation stricte, documentation auto |
| **Base de Données** | SQLAlchemy 2, SQLite / PostgreSQL | Stockage relationnel; moteur choisi explicitement par `DATABASE_URL` |
| **Extraction NLP** | pdfplumber, Tesseract OCR, spaCy (`fr_core_news_sm`) | Extraction PDF textuelle/OCR, segmentation en sections (expériences, formations, etc.) |
| **IA & Embeddings** | SentenceTransformers (`MiniLM-L12-v2`) | Embeddings multilingues, similarité cosinus vectorisée |
| **Automatisation** | n8n | Workflows de notification email, synthèses et alertes |
| **Qualité & Tests** | Pytest, Scipy (Spearman) | Tests unitaires & d'intégration, script d'évaluation scientifique |

---

## 📊 Résultats de l'Évaluation Scientifique (Section 8)

Un protocole expérimental a été mis en œuvre sur un jeu de données annoté par des humains (`data/annotations_test.json`), exécutable via `python scripts/evaluer.py` :

| Métrique | Score obtenu | Objectif Cahier des charges | Statut |
| :--- | :---: | :---: | :---: |
| **Précision d'extraction** | **95.83 %** | $\ge 80\%$ | ✅ Conforme |
| **Rappel d'extraction** | **95.83 %** | $\ge 75\%$ | ✅ Conforme |
| **F1-Score** | **95.83 %** | $\ge 80\%$ | ✅ Conforme |
| **Corrélation de Spearman ($\rho$)** | **0.800** | $\ge 0.70$ | ✅ Forte corrélation humaine |

*Formule du score indicatif hybride :*
$$\text{Score} = 100 \times \frac{\sum w_i \times s_i}{\sum w_i}$$
* $w_i = 2.0$ pour les compétences obligatoires, $w_i = 1.0$ pour les compétences souhaitées.
* $s_i = 1.0$ (détection explicite), $\text{similarité cosinus}$ si $\ge 0.50$ (détection sémantique), sinon $0.0$.

---

## 🧩 Architecture et Documentation

La documentation détaillée et les diagrammes de conception sont disponibles dans le dossier `docs/` :
* [Architecture Globale](file:///docs/diagrams/ARCHITECTURE.md) : Schéma des flux entre Streamlit, FastAPI, le moteur IA et n8n.
* [Modèle Conceptuel de Données](file:///docs/diagrams/DATABASE.md) : Diagramme entité-relation complet (MCD).
* [Diagramme de Séquence](file:///docs/diagrams/SEQUENCE.md) : Déroulement de l'analyse CV × Offre.
* [Workflows n8n](file:///n8n/README.md) : Spécification des scénarios W1 (Notification), W2 (Rapport hebdo), et W3 (Alerte échec).

---

## 👥 Répartition des rôles du projet

* **Membre 1 (Backend & Base de données)** : Modèles relationnels, routes FastAPI, authentification JWT, gestion de session et persistance.
* **Membre 2 (NLP & Traitement Documentaire)** : Extraction de texte PDF, détection des sections de CV, analyseur d'offres d'emploi, référentiel de compétences normalisé.
* **Membre 3 (IA & Scoring Sémantique)** : Modèle vectoriel `SentenceTransformers`, calcul de similarité cosinus, classification des compétences (acquises, partielles, manquantes), moteur de recommandations.
* **Membre 4 (Frontend, Comparateur & DevOps)** : Application Streamlit 4 étapes, matrice comparative multi-candidats côte à côte, scénarios n8n, dockerisation et benchmark.

---

## 🧪 Exécution des tests et benchmark

```powershell
# Exécuter les 17 tests unitaires et d'intégration
python -m pytest backend/tests

# Exécuter le benchmark d'évaluation scientifique
python scripts/evaluer.py
```
