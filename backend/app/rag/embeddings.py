"""Sentence-Transformers embeddings with an offline hashing fallback."""
import hashlib
import logging
import os
import threading

import numpy as np

log = logging.getLogger(__name__)

DIM_FALLBACK = 384
_lock = threading.Lock()
_model = None
_model_name = None
_failed = False


def _get_model():
    global _model, _model_name, _failed
    from ..config import get_settings

    name = os.environ.get("EMBEDDING_MODEL") or get_settings().embedding_model
    with _lock:
        if _model is not None and _model_name == name:
            return _model
        if _failed:
            return None
        try:
            from sentence_transformers import SentenceTransformer

            _model = SentenceTransformer(name, device="cpu")
            _model_name = name
        except Exception as exc:  # noqa: BLE001
            log.warning("Sentence-Transformers model unavailable (%s); using hashing embeddings", exc)
            _failed = True
            _model = None
        return _model


def embedder_name() -> str:
    m = _get_model()
    return _model_name if m is not None else "hashing-fallback"


def _hash_embed(texts: list[str]) -> np.ndarray:
    out = np.zeros((len(texts), DIM_FALLBACK), dtype=np.float32)
    for i, t in enumerate(texts):
        for tok in t.lower().split():
            h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
            out[i, h % DIM_FALLBACK] += 1.0 if (h >> 64) & 1 else -1.0
    norms = np.linalg.norm(out, axis=1, keepdims=True)
    norms[norms == 0] = 1
    return out / norms


def embed(texts: list[str], threads: int | None = None, batch_size: int = 32) -> np.ndarray:
    if not texts:
        return np.zeros((0, dimension()), dtype=np.float32)
    model = _get_model()
    if model is None:
        return _hash_embed(texts)
    if threads:
        import torch

        torch.set_num_threads(max(1, threads))
    vecs = model.encode(texts, batch_size=batch_size, normalize_embeddings=True, show_progress_bar=False)
    return np.asarray(vecs, dtype=np.float32)


def dimension() -> int:
    model = _get_model()
    if model is None:
        return DIM_FALLBACK
    getter = getattr(model, "get_embedding_dimension", None) or model.get_sentence_embedding_dimension
    return getter()
