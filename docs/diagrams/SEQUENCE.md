# Diagramme de Séquence — Analyse CV × Offre

```mermaid
sequenceDiagram
    autonumber
    actor Recruteur as Recruteur / Candidat
    participant UI as Frontend Streamlit
    participant API as FastAPI Backend
    participant Extractor as Extracteur CV & Offre
    participant NLP as Embeddings & Modèle IA
    participant DB as Base de Données
    participant n8n as n8n Webhook

    Recruteur->>UI: 1. Uploade un CV PDF & Saisit une Offre
    UI->>API: POST /api/v1/cv/ (upload PDF)
    API->>Extractor: Extraire texte, sections & compétences
    Extractor-->>API: Texte structuré, formations, compétences
    API->>DB: Sauvegarder CV, éléments & compétences
    API-->>UI: CV enregistré (ID)

    UI->>API: POST /api/v1/offres/ (texte de l'offre)
    API->>Extractor: Détection des exigences obligatoires vs souhaitées
    API->>DB: Sauvegarder Offre & compétences ciblées
    API-->>UI: Offre enregistrée (ID)

    Recruteur->>UI: 2. Clique sur "Lancer l'analyse"
    UI->>API: POST /api/v1/analyses/ {cv_id, offre_id}
    
    rect rgb(240, 248, 255)
        note right of API: Moteur de Scoring Hybride
        API->>DB: Charger compétences du CV & de l'Offre
        API->>NLP: Calcul similarité cosinus vectorielle (SentenceTransformer)
        NLP-->>API: Scores de similarité sémantique (0.0 à 1.0)
        API->>API: Appliquer formule pondérée (obligatoires = poids 2, souhaitées = poids 1)
        API->>API: Générer recommandations personnalisées
    end

    API->>DB: Enregistrer Analyse, Détails & Recommandations
    API-->>n8n: POST /webhook/analyse-terminee (Webhook asynchrone)
    API-->>UI: Résultat complet (Score, Jauge, Forces, Lacunes, Recommandations)
    UI->>Recruteur: Affichage interactif & Export du rapport (Markdown / JSON)
```
