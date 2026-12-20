"""Test in-process avec TestClient de FastAPI."""
import sys
import os
import time

print("Demarrage du test in-process...", flush=True)

base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
backend_dir = os.path.join(base_dir, "backend")
venv_site = os.path.join(base_dir, ".venv", "Lib", "site-packages")
sys.path.insert(0, backend_dir)
if os.path.isdir(venv_site):
    sys.path.append(venv_site)

db_path = os.path.join(base_dir, "smarthire.db").replace("\\", "/")
os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"

from app.config import get_settings
get_settings.cache_clear()

from app.database import engine, Base, SessionLocal
from app.models import user, cv, offre, competence, analyse, notification
Base.metadata.create_all(bind=engine)

# Seeder le référentiel si vide
from app.models.competence import Competence
from app.nlp.referentiel import REFERENTIEL_INITIAL

db = SessionLocal()
if db.query(Competence).count() == 0:
    for nom, cat, syn in REFERENTIEL_INITIAL:
        db.add(Competence(nom=nom, categorie=cat, synonymes=syn))
    db.commit()
db.close()

from starlette.testclient import TestClient
from app.main import app

with TestClient(app) as client:
    # 1. Healthcheck
    r = client.get("/")
    print("1. Healthcheck:", r.status_code, r.json(), flush=True)
    assert r.status_code == 200

    # 2. Inscription
    email = f"user_{int(time.time())}@example.com"
    r = client.post("/api/v1/auth/register", json={
        "nom": "Alice Test",
        "email": email,
        "mot_de_passe": "password123",
        "role": "candidat"
    })
    if r.status_code != 201:
        print("Erreur register:", r.status_code, r.text, flush=True)
    print("2. Inscription:", r.status_code, r.json().get("email"), flush=True)
    assert r.status_code == 201

    # 3. Connexion
    r = client.post("/api/v1/auth/login", json={
        "email": email,
        "mot_de_passe": "password123"
    })
    print("3. Connexion:", r.status_code, "Token:", bool(r.json().get("access_token")), flush=True)
    assert r.status_code == 200
    token = r.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 4. Competences
    r = client.get("/api/v1/competences/", headers=headers)
    print("4. Competences:", len(r.json()), "competences trouvées", flush=True)
    assert r.status_code == 200
    assert len(r.json()) > 0

    # 5. Offre
    r = client.post("/api/v1/offres/", headers=headers, json={
        "titre": "Développeur Fullstack Python",
        "entreprise": "SmartHire Lab",
        "texte_brut": "Nous recrutons un développeur confirmé maîtrisant Python, FastAPI, Docker, SQL et Git. Des compétences en Machine Learning sont appréciées."
    })
    print("5. Création Offre:", r.status_code, "Offre ID:", r.json().get("id"), flush=True)
    assert r.status_code == 201
    offre_id = r.json()["id"]

    # 6. Lister Offres
    r = client.get("/api/v1/offres/", headers=headers)
    print("6. Liste des offres:", len(r.json()), flush=True)
    assert r.status_code == 200

    # 7. Création directe d'un CV en base pour tester l'analyse
    from app.models.cv import CV
    db = SessionLocal()
    current_u = db.query(user.Utilisateur).filter_by(email=email).first()
    cv_obj = CV(
        utilisateur_id=current_u.id,
        nom_fichier="cv_alice.pdf",
        texte_brut="Développeuse Python expérimentée avec 3 ans de pratique de SQL, Git et Docker. Notions de Machine Learning."
    )
    db.add(cv_obj)
    db.commit()
    db.refresh(cv_obj)
    cv_id = cv_obj.id
    db.close()
    print("7. CV de test inséré avec ID:", cv_id, flush=True)

    # 8. Lancer l'analyse
    r = client.post("/api/v1/analyses/", headers=headers, json={
        "cv_id": cv_id,
        "offre_id": offre_id
    })
    print("8. Analyse lancée:", r.status_code, flush=True)
    if r.status_code == 201:
        data = r.json()
        print(f"   -> Score: {data.get('score')}%")
        print(f"   -> Nombre de critères évalués: {len(data.get('details', []))}")
        print(f"   -> Nombre de recommandations: {len(data.get('recommandations', []))}")
    else:
        print("   Erreur:", r.text, flush=True)

    # 9. Historique des analyses
    r = client.get("/api/v1/analyses/", headers=headers)
    print("9. Historique récupéré:", len(r.json()), "analyse(s)", flush=True)
    assert r.status_code == 200

    # 10. Route interne de notification n8n
    r = client.post("/internal/notifications", json={
        "analyse_id": r.json()[0]["id"],
        "canal": "email",
        "statut": "envoye"
    })
    print("10. Journalisation notification n8n:", r.status_code, r.json(), flush=True)
    assert r.status_code == 201

print("\n--- SUCCES TOTAL : LE BACKEND SMARTHIRE AI FONCTIONNE DE BOUT EN BOUT ! ---", flush=True)
