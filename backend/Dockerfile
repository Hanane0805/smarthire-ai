FROM python:3.11-slim

WORKDIR /app

# Dépendances système minimales (PDF, compilation)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    tesseract-ocr \
    tesseract-ocr-fra \
    tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*

# Copier le requirements.txt
COPY requirements.txt .

# Installer les dépendances Python
RUN pip install --no-cache-dir -r requirements.txt

# Modèle de langue spaCy français
RUN python -m spacy download fr_core_news_sm

# Copier le code backend et les données
COPY backend/ .
COPY data/ /app/data/

EXPOSE 8000

# Initialiser/migrer la base puis lancer le serveur FastAPI
CMD ["sh", "-c", "python -m app.docker_bootstrap && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
