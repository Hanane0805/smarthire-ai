.PHONY: help install dev up down logs build test lint format db-init db-migrate db-seed clean

PYTHON?=python3
VENV?=.venv

help:
	@echo "SmartHire AI — Commandes disponibles :"
	@echo ""
	@echo "  make up          Démarre tous les services (Docker Compose)"
	@echo "  make down        Arrête tous les services"
	@echo "  make logs        Affiche les logs en direct"
	@echo "  make build       Reconstruit les images Docker"
	@echo "  make install     Crée l'environnement virtuel et installe les dépendances"
	@echo "  make dev         Lance FastAPI + Streamlit en local (hors Docker)"
	@echo "  make test        Lance les tests pytest"
	@echo "  make lint        Vérifie le code (ruff)"
	@echo "  make format      Formate le code (black, ruff)"
	@echo "  make db-init     Initialise la base (création des tables)"
	@echo "  make db-migrate  Applique les migrations Alembic"
	@echo "  make db-seed     Charge le référentiel de compétences initial"
	@echo "  make clean       Nettoie fichiers temporaires et venv"

install:
	$(PYTHON) -m venv $(VENV)
	$(VENV)/bin/pip install --upgrade pip
	$(VENV)/bin/pip install -r requirements.txt -r frontend/requirements.txt
	$(VENV)/bin/python -m spacy download fr_core_news_md
	@echo "Environnement prêt. Activez-le avec : source $(VENV)/bin/activate"

up:
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs -f

build:
	docker compose build

test:
	cd backend && $(VENV)/bin/pytest -v --cov=app --cov-report=term-missing

lint:
	$(VENV)/bin/ruff check backend/ frontend/

format:
	$(VENV)/bin/black backend/ frontend/
	$(VENV)/bin/ruff check --fix backend/ frontend/

db-init:
	cd backend && $(VENV)/bin/python -m app.init_db

db-migrate:
	cd backend && $(VENV)/bin/alembic upgrade head

db-seed:
	cd backend && $(VENV)/bin/python scripts/seed_referentiel.py

dev:
	@echo "Lance dans deux terminaux :"
	@echo "  Terminal 1 : cd backend && uvicorn app.main:app --reload"
	@echo "  Terminal 2 : cd frontend && streamlit run app.py"

clean:
	rm -rf $(VENV) __pycache__ .pytest_cache .coverage htmlcov
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
