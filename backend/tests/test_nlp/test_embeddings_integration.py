"""Opt-in real-model integration test for Sentence Transformers."""

import os

import numpy as np
import pytest

from app.nlp.embeddings import EmbeddingsManager


if os.getenv("SMARTHIRE_RUN_MODEL_INTEGRATION") != "1":
    pytest.skip(
        "Set SMARTHIRE_RUN_MODEL_INTEGRATION=1 to load the real model.",
        allow_module_level=True,
    )


def test_real_model_generates_normalized_french_embeddings(monkeypatch):
    monkeypatch.setattr(EmbeddingsManager, "_model", None)
    monkeypatch.setattr(EmbeddingsManager, "_cache", {})

    phrases = [
        "Je développe des applications avec Python et FastAPI.",
        "Je conçois des services logiciels en Python pour des API web.",
    ]
    embeddings = EmbeddingsManager.embed(phrases)
    similarity = EmbeddingsManager.similarite_cosinus(*phrases)
    norms = np.linalg.norm(embeddings, axis=1)

    assert embeddings.shape == (2, 384)
    assert EmbeddingsManager._model.get_sentence_embedding_dimension() == 384
    assert np.isfinite(embeddings).all()
    np.testing.assert_allclose(norms, np.ones(2), atol=1e-6)
    assert np.isfinite(similarity)
    assert similarity == pytest.approx(float(np.dot(embeddings[0], embeddings[1])))
    assert similarity != 0.0
