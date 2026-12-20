# Documentation — SmartHire AI

Ce dossier contient la documentation du projet.

## Contenu

- `cahier-des-charges.md` — Cahier des charges complet (extrait du document original)
- `diagrams/` — Diagrammes UML (cas d'utilisation, classes, architecture)
- `api/` — Spécification OpenAPI générée par FastAPI (`/openapi.json`)

## Génération de la doc API

Après le premier démarrage de l'API :

```bash
# Récupérer la spec OpenAPI
curl http://localhost:8000/openapi.json -o docs/api/openapi.json

# L'afficher avec Swagger UI : http://localhost:8000/docs
# L'afficher avec ReDoc : http://localhost:8000/redoc
```

## Diagrammes

Les diagrammes UML (cas d'utilisation, classes, architecture) sont au format image.
Sources à compléter par le groupe (PlantUML, draw.io, Mermaid).
