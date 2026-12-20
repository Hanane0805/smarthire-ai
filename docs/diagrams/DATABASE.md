# Modèle Conceptuel de Données (MCD / ERD) — SmartHire AI

```mermaid
erDiagram
    UTILISATEUR ||--o{ CV : "depose"
    UTILISATEUR ||--o{ ANALYSE : "lance"
    CV ||--o{ CV_ELEMENT : "contient"
    CV ||--o{ CV_COMPETENCE : "possede"
    OFFRE_EMPLOI ||--o{ OFFRE_COMPETENCE : "exige"
    CV ||--o{ ANALYSE : "est_evalue"
    OFFRE_EMPLOI ||--o{ ANALYSE : "sert_de_cible"
    ANALYSE ||--o{ DETAIL_CRITERE : "detaille"
    ANALYSE ||--o{ RECOMMANDATION : "genere"
    ANALYSE ||--o{ NOTIFICATION : "declenche"
    COMPETENCE ||--o{ CV_COMPETENCE : "reference"
    COMPETENCE ||--o{ OFFRE_COMPETENCE : "reference"

    UTILISATEUR {
        int id PK
        string email UK
        string mot_de_passe_hash
        string nom
        string role
        boolean actif
        datetime date_creation
    }

    CV {
        int id PK
        int utilisateur_id FK
        string nom_fichier
        text texte_brut
        int taille_octets
        datetime date_upload
    }

    CV_ELEMENT {
        int id PK
        int cv_id FK
        string type_element
        text titre
        text organisation
        string date_debut
        string date_fin
    }

    OFFRE_EMPLOI {
        int id PK
        string titre
        string entreprise
        text texte_brut
        string url_source
        datetime date_creation
    }

    COMPETENCE {
        int id PK
        string nom UK
        string categorie
        text synonymes
        datetime date_creation
    }

    ANALYSE {
        int id PK
        int utilisateur_id FK
        int cv_id FK
        int offre_id FK
        float score
        datetime date_analyse
        string version_modele
    }

    DETAIL_CRITERE {
        int id PK
        int analyse_id FK
        int competence_id FK
        string type_critere
        float score_brut
        float poids
        string statut
        text explication
    }

    RECOMMANDATION {
        int id PK
        int analyse_id FK
        text texte
        string type_action
        int priorite
    }

    NOTIFICATION {
        int id PK
        int analyse_id FK
        string canal
        string statut
        string message_id
        datetime date_envoi
    }
```
