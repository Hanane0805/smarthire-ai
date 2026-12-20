"""Test de bout en bout du serveur FastAPI en direct."""
import subprocess
import time
import sys
import os
import requests

python_exe = r"C:\Users\hafsa\AppData\Local\Programs\Python\Python313\python.exe"
cmd = [python_exe, "-u", "run_backend.py"]

print("Demarrage du serveur FastAPI...")
proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

try:
    # Attente du demarrage
    backend_ok = False
    for i in range(25):
        time.sleep(1)
        try:
            r = requests.get("http://127.0.0.1:8000/", timeout=2)
            if r.status_code == 200:
                print(f"FastAPI est en ligne apres {i+1}s ! Reponse :", r.json())
                backend_ok = True
                break
        except Exception:
            pass

    if not backend_ok:
        proc.kill()
        stdout, _ = proc.communicate(timeout=5)
        print("Erreur : le serveur n'a pas repondu a temps.")
        print("Sortie du serveur:\n", stdout)
        sys.exit(1)

    # Test 1 : Inscription
    reg_data = {
        "nom": "Test User",
        "email": f"test_{int(time.time())}@smarthire.local",
        "mot_de_passe": "password123",
        "role": "candidat"
    }
    r = requests.post("http://127.0.0.1:8000/api/v1/auth/register", json=reg_data)
    print("Test Register:", r.status_code, r.json())
    assert r.status_code == 201

    # Test 2 : Connexion
    login_data = {
        "email": reg_data["email"],
        "mot_de_passe": "password123"
    }
    r = requests.post("http://127.0.0.1:8000/api/v1/auth/login", json=login_data)
    print("Test Login:", r.status_code, "Token recu:", "access_token" in r.json())
    assert r.status_code == 200
    token = r.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Test 3 : Liste des competences du referentiel
    r = requests.get("http://127.0.0.1:8000/api/v1/competences/", headers=headers)
    print("Test Competences count:", len(r.json()))
    assert r.status_code == 200
    assert len(r.json()) > 0

    # Test 4 : Creation d'une offre
    offre_data = {
        "titre": "Data Scientist Python",
        "entreprise": "SmartHire Tech",
        "texte_brut": "Nous recherchons un Data Scientist passionne maîtrisant Python, Machine Learning, SQL et Docker pour developper nos modeles de scoring."
    }
    r = requests.post("http://127.0.0.1:8000/api/v1/offres/", json=offre_data, headers=headers)
    print("Test Create Offre:", r.status_code, r.json().get("id"))
    assert r.status_code == 201
    offre_id = r.json()["id"]

    print("\nTous les tests live API ont reussi avec succes !")

finally:
    print("Arret du serveur de test...")
    proc.terminate()
    try:
        proc.wait(timeout=3)
    except Exception:
        proc.kill()
