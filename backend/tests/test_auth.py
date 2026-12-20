"""Tests d'intégration des routes /auth."""

from app.config import Settings
from app.core.security import create_access_token, hash_password, verify_password
from app.main import _initialiser_administrateur, _initialiser_candidat
from app.models.user import Utilisateur


def test_register(client):
    response = client.post("/api/v1/auth/register", json={
        "nom": "Hanane",
        "email": "hanane@example.com",
        "mot_de_passe": "motdepasse123",
    })
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "hanane@example.com"
    assert data["role"] == "candidat"
    assert "id" in data


def test_register_rejects_administrator_role(client, db_session):
    response = client.post("/api/v1/auth/register", json={
        "nom": "Admin tenté",
        "email": "attempted-admin@example.com",
        "mot_de_passe": "motdepasse123",
        "role": "administrateur",
    })

    assert response.status_code == 422
    assert db_session.query(Utilisateur).filter_by(
        email="attempted-admin@example.com"
    ).first() is None


def test_register_rejects_password_shorter_than_eight_characters(client):
    response = client.post("/api/v1/auth/register", json={
        "nom": "Mot court",
        "email": "short-password@example.com",
        "mot_de_passe": "1234567",
    })

    assert response.status_code == 422


def test_change_password_rejects_password_shorter_than_eight_characters(
    client, db_session
):
    user = Utilisateur(
        nom="Password Test",
        email="password-test@example.com",
        mot_de_passe_hash=hash_password("current-password"),
        role="candidat",
    )
    db_session.add(user)
    db_session.commit()
    token = create_access_token({"sub": user.email, "role": user.role})

    response = client.put(
        "/api/v1/auth/me/password",
        json={
            "ancien_mot_de_passe": "current-password",
            "nouveau_mot_de_passe": "1234567",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422
    assert verify_password("current-password", user.mot_de_passe_hash)


def test_initialiser_administrateur_depuis_variables_env(db_session, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", "configured-admin@example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "configured-password")
    admin_settings = Settings(_env_file=None)

    _initialiser_administrateur(
        db_session,
        admin_settings.admin_email,
        admin_settings.admin_password.get_secret_value(),
    )

    admin = db_session.query(Utilisateur).filter_by(
        email="configured-admin@example.com"
    ).one()
    assert admin.role == "administrateur"
    assert admin.mot_de_passe_hash != "configured-password"
    assert verify_password("configured-password", admin.mot_de_passe_hash)


def test_initialiser_administrateur_absent_sans_variables_env(db_session, monkeypatch):
    monkeypatch.delenv("ADMIN_EMAIL", raising=False)
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    admin_settings = Settings(_env_file=None)

    _initialiser_administrateur(
        db_session, admin_settings.admin_email, admin_settings.admin_password
    )

    assert db_session.query(Utilisateur).count() == 0


def test_initialiser_administrateur_ne_modifie_pas_un_compte_existant(
    db_session, monkeypatch
):
    existing = Utilisateur(
        nom="Admin existant",
        email="existing-admin@example.com",
        mot_de_passe_hash=hash_password("original-password"),
        role="administrateur",
        actif=False,
    )
    db_session.add(existing)
    db_session.commit()
    original_hash = existing.mot_de_passe_hash

    monkeypatch.setenv("ADMIN_EMAIL", "existing-admin@example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "replacement-password")
    admin_settings = Settings(_env_file=None)

    _initialiser_administrateur(
        db_session,
        admin_settings.admin_email,
        admin_settings.admin_password.get_secret_value(),
    )
    db_session.refresh(existing)

    assert existing.nom == "Admin existant"
    assert existing.role == "administrateur"
    assert existing.mot_de_passe_hash == original_hash
    assert existing.actif is False


def test_login_success(client, db_session):
    user = Utilisateur(
        nom="Test",
        email="test@example.com",
        mot_de_passe_hash=hash_password("password123"),
        role="candidat",
    )
    db_session.add(user)
    db_session.commit()

    response = client.post("/api/v1/auth/login", json={
        "email": "test@example.com",
        "mot_de_passe": "password123",
    })
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_login_wrong_password(client, db_session):
    user = Utilisateur(
        nom="Test",
        email="wrong@example.com",
        mot_de_passe_hash=hash_password("goodpass"),
        role="candidat",
    )
    db_session.add(user)
    db_session.commit()

    response = client.post("/api/v1/auth/login", json={
        "email": "wrong@example.com",
        "mot_de_passe": "badpass",
    })
    assert response.status_code == 401


def test_register_duplicate_email(client, db_session):
    user = Utilisateur(
        nom="Dup",
        email="dup@example.com",
        mot_de_passe_hash=hash_password("password123"),
        role="candidat",
    )
    db_session.add(user)
    db_session.commit()

    response = client.post("/api/v1/auth/register", json={
        "nom": "Dup",
        "email": "dup@example.com",
        "mot_de_passe": "password123",
    })
    assert response.status_code == 400


def test_initialiser_candidat_depuis_configuration(db_session):
    _initialiser_candidat(db_session, "Hanane", "hanane@gmail.com", "hanane123")

    candidat = db_session.query(Utilisateur).filter_by(email="hanane@gmail.com").one()
    assert candidat.nom == "Hanane"
    assert candidat.role == "candidat"
    assert candidat.actif is True
    assert verify_password("hanane123", candidat.mot_de_passe_hash)

    # Un second appel ne doit pas dupliquer ou casser le compte existant
    _initialiser_candidat(db_session, "Hanane", "hanane@gmail.com", "autrepass99")
    assert db_session.query(Utilisateur).filter_by(email="hanane@gmail.com").count() == 1
