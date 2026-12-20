"""Embeddings — similarité sémantique vectorielle entre compétences et expériences."""

from typing import Dict, List, Tuple
import numpy as np
from app.config import settings


class EmbeddingsUnavailableError(RuntimeError):
    """Raised when the semantic embedding model cannot load or encode text."""


class EmbeddingsManager:
    """
    Charge le modèle SentenceTransformer et calcule la similarité cosinus vectorisée.
    Maintient un cache mémoire pour un temps de réponse instantané.
    """

    _model = None
    _cache: Dict[str, np.ndarray] = {}

    @classmethod
    def _charger_modele(cls):
        if cls._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                cls._model = SentenceTransformer(settings.embeddings_model)
            except Exception as e:
                raise EmbeddingsUnavailableError(
                    f"Impossible de charger le modèle d'embeddings "
                    f"'{settings.embeddings_model}'."
                ) from e
        return cls._model

    @classmethod
    def embed_unique(cls, texte: str) -> np.ndarray:
        """Retourne l'embedding normalisé d'un texte unique avec mise en cache."""
        texte_clean = texte.strip().lower()
        if texte_clean in cls._cache:
            return cls._cache[texte_clean]

        model = cls._charger_modele()
        try:
            emb = model.encode([texte_clean], normalize_embeddings=True)[0]
        except Exception as e:
            raise EmbeddingsUnavailableError(
                f"Impossible de générer l'embedding avec "
                f"'{settings.embeddings_model}'."
            ) from e
        cls._cache[texte_clean] = emb
        return emb

    @classmethod
    def embed(cls, textes: List[str]) -> np.ndarray:
        """Retourne les embeddings normalisés d'une liste de textes."""
        if not textes:
            return np.empty((0, 384))

        model = cls._charger_modele()
        manquants = [t.strip().lower() for t in textes if t.strip().lower() not in cls._cache]
        if manquants:
            try:
                embs = model.encode(manquants, normalize_embeddings=True)
            except Exception as e:
                raise EmbeddingsUnavailableError(
                    f"Impossible de générer les embeddings avec "
                    f"'{settings.embeddings_model}'."
                ) from e
            for t, e in zip(manquants, embs):
                cls._cache[t] = e

        return np.array([cls._cache[t.strip().lower()] for t in textes])

    @classmethod
    def similarite_cosinus(cls, texte_a: str, texte_b: str) -> float:
        """Retourne la similarité cosinus entre deux textes (0.0 à 1.0)."""
        emb_a = cls.embed_unique(texte_a)
        emb_b = cls.embed_unique(texte_b)
        cos = float(np.dot(emb_a, emb_b))
        return float(max(0.0, min(1.0, cos)))

    @classmethod
    def max_similarite_avec_candidats(
        cls, cible: str, candidats: List[str]
    ) -> Tuple[float, str | None]:
        """
        Calcule la similarité cosinus matricielle entre une cible et une liste de candidats.
        Retourne (score_max, meilleur_candidat).
        """
        candidats_valides = [c.strip() for c in candidats if c and len(c.strip()) >= 2]
        if not candidats_valides:
            return 0.0, None

        emb_cible = cls.embed_unique(cible)
        embs_candidats = cls.embed(candidats_valides)

        # Produit scalaire vectorisé (les embeddings sont déjà normalisés en norme L2)
        sims = np.dot(embs_candidats, emb_cible)
        idx_max = int(np.argmax(sims))
        max_sim = float(sims[idx_max])

        return float(max(0.0, min(1.0, max_sim))), candidats_valides[idx_max]
