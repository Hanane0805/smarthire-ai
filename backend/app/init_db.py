"""Bootstrap manuel du schéma; le démarrage normal de l'API ne l'appelle pas.

Cette commande utilise SQLAlchemy create_all et ne remplace pas une migration
Alembic ni ne met à jour les tables déjà existantes.
"""

from app.database import Base, engine
# Importer tous les modèles pour qu'ils soient enregistrés sur Base.metadata
from app.models import user, cv, offre, competence, analyse, notification, quiz, interview  # noqa: F401


def init_db():
    print("Création des tables dans la base...")
    Base.metadata.create_all(bind=engine)
    print("Terminé.")


if __name__ == "__main__":
    init_db()
