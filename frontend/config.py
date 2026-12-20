"""Configuration partagée pour le frontend Streamlit."""

import os

# Détection de l'URL du backend : variable d'environnement ou localhost par défaut
_raw_url = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")
if not _raw_url.endswith("/api/v1"):
    API_BASE_URL = f"{_raw_url}/api/v1"
else:
    API_BASE_URL = _raw_url
