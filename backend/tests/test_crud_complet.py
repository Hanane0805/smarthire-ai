"""Tests exhaustifs des opérations CRUD complètes : CVs, Offres, Utilisateurs, Compétences et Stats."""

from app.models.user import Utilisateur
from app.models.cv import CV
from app.models.offre import OffreEmploi
from app.models.competence import Competence
from app.core.security import hash_password, create_access_token


def test_crud_utilisateur_et_profil(client, db_session):
    user = Utilisateur(
        nom="Ancien Nom",
        email="test_user@example.com",
        mot_de_passe_hash=hash_password("ancien123"),
        role="candidat",
    )
    db_session.add(user)
    db_session.commit()

    token = create_access_token({"sub": user.email, "role": user.role})
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Update profil (nom)
    resp = client.put("/api/v1/auth/me", json={"nom": "Nouveau Nom"}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["nom"] == "Nouveau Nom"

    # 2. Update password
    resp_pwd = client.put(
        "/api/v1/auth/me/password",
        json={"ancien_mot_de_passe": "ancien123", "nouveau_mot_de_passe": "nouveau456"},
        headers=headers,
    )
    assert resp_pwd.status_code == 200

    # 3. Mauvais ancien password
    resp_bad = client.put(
        "/api/v1/auth/me/password",
        json={"ancien_mot_de_passe": "faux_mot_de_passe", "nouveau_mot_de_passe": "autre123"},
        headers=headers,
    )
    assert resp_bad.status_code == 400


def test_crud_offres_complet(client, db_session):
    user = Utilisateur(
        nom="Recruteur",
        email="recruteur_crud@example.com",
        mot_de_passe_hash=hash_password("pass123"),
        role="candidat",
    )
    db_session.add(user)
    db_session.add(Competence(nom="Python", categorie="technique", synonymes=["py"]))
    db_session.add(Competence(nom="FastAPI", categorie="technique", synonymes=["api"]))
    db_session.commit()

    token = create_access_token({"sub": user.email, "role": user.role})
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Création
    payload = {
        "titre": "Développeur Python",
        "entreprise": "Startup Tech",
        "texte_brut": "Nous cherchons un développeur Python motivé pour notre équipe backend.",
    }
    r_post = client.post("/api/v1/offres/", json=payload, headers=headers)
    assert r_post.status_code == 201
    offre_id = r_post.json()["id"]

    # 2. Lecture détail
    r_get = client.get(f"/api/v1/offres/{offre_id}", headers=headers)
    assert r_get.status_code == 200
    assert r_get.json()["titre"] == "Développeur Python"

    # 3. Modification (PUT)
    r_put = client.put(
        f"/api/v1/offres/{offre_id}",
        json={"titre": "Lead Développeur Python FastAPI", "texte_brut": "Nous cherchons un lead développeur maîtrisant Python et FastAPI pour concevoir des APIs."},
        headers=headers,
    )
    assert r_put.status_code == 200
    data_put = r_put.json()
    assert data_put["titre"] == "Lead Développeur Python FastAPI"
    assert len(data_put["competences"]) == 2

    # 4. Suppression (DELETE)
    r_del = client.delete(f"/api/v1/offres/{offre_id}", headers=headers)
    assert r_del.status_code == 204

    # 5. Vérifier que l'offre n'existe plus
    r_check = client.get(f"/api/v1/offres/{offre_id}", headers=headers)
    assert r_check.status_code == 404


def test_crud_cv_rename_et_delete(client, db_session):
    user = Utilisateur(
        nom="Candidat CV",
        email="cv_crud@example.com",
        mot_de_passe_hash=hash_password("pass123"),
        role="candidat",
    )
    db_session.add(user)
    db_session.commit()

    cv = CV(
        utilisateur_id=user.id,
        nom_fichier="cv_initial.pdf",
        texte_brut="Développeur avec 3 ans d'expérience en Python.",
    )
    db_session.add(cv)
    db_session.commit()

    token = create_access_token({"sub": user.email, "role": user.role})
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Renommer CV (PUT)
    r_rename = client.put(f"/api/v1/cv/{cv.id}", json={"nom_fichier": "cv_modifie.pdf"}, headers=headers)
    assert r_rename.status_code == 200
    assert r_rename.json()["nom_fichier"] == "cv_modifie.pdf"

    # 2. Supprimer CV (DELETE)
    r_del = client.delete(f"/api/v1/cv/{cv.id}", headers=headers)
    assert r_del.status_code == 204

    # 3. Vérifier suppression
    r_get = client.get(f"/api/v1/cv/{cv.id}", headers=headers)
    assert r_get.status_code == 404


def test_stats_dashboard(client, db_session):
    user = Utilisateur(
        nom="User Stats",
        email="stats@example.com",
        mot_de_passe_hash=hash_password("pass123"),
        role="candidat",
    )
    db_session.add(user)
    db_session.commit()

    token = create_access_token({"sub": user.email, "role": user.role})
    headers = {"Authorization": f"Bearer {token}"}

    r_stats = client.get("/api/v1/stats/", headers=headers)
    assert r_stats.status_code == 200
    data = r_stats.json()
    assert "total_cvs" in data
    assert "total_offres" in data
    assert "total_analyses" in data
    assert "score_moyen" in data


def test_competences_categories_et_get(client, db_session):
    user = Utilisateur(
        nom="User Comp",
        email="comp@example.com",
        mot_de_passe_hash=hash_password("pass123"),
        role="candidat",
    )
    c1 = Competence(nom="Docker", categorie="DevOps", synonymes=["conteneurs"])
    c2 = Competence(nom="Python", categorie="Programmation", synonymes=["py"])
    db_session.add_all([user, c1, c2])
    db_session.commit()

    token = create_access_token({"sub": user.email, "role": user.role})
    headers = {"Authorization": f"Bearer {token}"}

    # Catégories
    r_cats = client.get("/api/v1/competences/categories", headers=headers)
    assert r_cats.status_code == 200
    cats = r_cats.json()
    assert "DevOps" in cats
    assert "Programmation" in cats

    # Get single
    r_single = client.get(f"/api/v1/competences/{c1.id}", headers=headers)
    assert r_single.status_code == 200
    assert r_single.json()["nom"] == "Docker"
