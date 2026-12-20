"""Script de lancement du backend FastAPI avec configuration de l'environnement."""
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
backend_dir = os.path.join(BASE_DIR, "backend")

# The selected interpreter supplies its own site-packages.
sys.path.insert(0, backend_dir)

if __name__ == "__main__":
    import uvicorn
    from app.main import app
    print(
        "Demarrage de FastAPI sur http://127.0.0.1:8000 "
        "(DATABASE_URL explicite; identifiants masques)."
    )
    uvicorn.run(app, host="127.0.0.1", port=8000, reload=False)
