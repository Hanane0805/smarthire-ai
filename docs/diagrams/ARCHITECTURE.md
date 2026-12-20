# Architecture Globale — SmartHire AI

```mermaid
flowchart TD
    subgraph Client ["Client / Utilisateur"]
        UI["Interface Web Streamlit (Port 8501)"]
    end

    subgraph Backend ["Backend FastAPI (Port 8000)"]
        Router["Routeurs REST (/auth, /cv, /offres, /analyses, /competences)"]
        ExtracteurCV["Extracteur CV (pdfplumber, sections, regex)"]
        ExtracteurOffre["Analyseur Offre (exigences, obligatoire vs souhaité)"]
        NLP["Moteur NLP & Embeddings (spaCy + SentenceTransformer)"]
        Scorer["Calculateur de Score Hybride (Formule pondérée)"]
        Recomms["Générateur de Recommandations"]
    end

    subgraph Storage ["Persistance des données"]
        DB[("PostgreSQL 16 / SQLite local")]
    end

    subgraph Automation ["Automatisation & Notifications"]
        N8N["n8n Workflow Engine (Port 5678)"]
        SMTP["Serveur Email / Alertes"]
    end

    UI -->|HTTP / REST + JWT| Router
    Router --> ExtracteurCV
    Router --> ExtracteurOffre
    Router --> Scorer
    Scorer --> NLP
    Scorer --> Recomms
    Router --> DB
    NLP --> DB
    Router -->|Webhook non bloquant| N8N
    N8N --> SMTP
```

## Composants clés

1. **Frontend Streamlit** : Interface utilisateur réactive en 4 étapes simples :
   - Inscription / Connexion sécurisée
   - Import & parsing de CV PDF
   - Saisie ou sélection d'offre d'emploi
   - Visualisation du score (jauge, forces, lacunes) et export Markdown / JSON
   - Historique et comparateur multi-candidats côte à côte

2. **Backend FastAPI** : Architecture RESTful asynchrone, validée par Pydantic v2 et documentée via OpenAPI (Swagger).

3. **Moteur NLP & IA** :
   - Extraction de texte par `pdfplumber` et segmentation en sections (expériences, formations, certifications).
   - Référentiel de compétences avec lemmatisation et détection par frontières de mots (`\b`).
   - Modèle `SentenceTransformer` (`paraphrase-multilingual-MiniLM-L12-v2`) pour la capture sémantique des compétences implicites et calcul de similarité cosinus.

4. **Base de données relationnelle** : Stockage persistant avec bascule automatique entre PostgreSQL et SQLite local.

5. **Workflows n8n** :
   - `W1` : Notification post-analyse au candidat.
   - `W2` : Synthèse hebdomadaire des recrutements à l'administrateur.
   - `W3` : Alerte en cas de taux d'échec anormal.
