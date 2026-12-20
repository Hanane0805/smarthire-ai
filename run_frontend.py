"""Script de lancement du frontend Streamlit avec configuration de l'environnement."""
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
frontend_dir = os.path.join(BASE_DIR, "frontend")

sys.path.insert(0, frontend_dir)

os.environ.setdefault("API_BASE_URL", "http://localhost:8000/api/v1")

if __name__ == "__main__":
    # Streamlit resolves the project theme from the current working directory.
    os.chdir(frontend_dir)
    from streamlit.web import cli as stcli
    app_path = os.path.join(frontend_dir, "app.py")
    sys.argv = ["streamlit", "run", app_path, "--server.port=8501", "--server.headless=true"]
    print(f"Demarrage de Streamlit sur http://localhost:8501 (Cible API: {os.environ.get('API_BASE_URL')})")
    sys.exit(stcli.main())
