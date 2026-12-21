"""Per-agent FAISS indexes built from per-document embedding shards.

Each processed document stores `doc_<id>.npy` (embeddings) and `doc_<id>.json`
(chunk metadata). The agent index is the concatenation of its shards, cached in
memory and rebuilt when shards change, which makes document deletion trivial.
"""
import json
import threading
from pathlib import Path

import faiss
import numpy as np

from ..config import get_settings

_cache: dict[int, tuple[float, faiss.Index, list[dict]]] = {}
_lock = threading.Lock()


def agent_dir(agent_id: int) -> Path:
    d = get_settings().indexes_dir / f"agent_{agent_id}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_shard(agent_id: int, document_id: int, vectors: np.ndarray, chunks: list[dict], filename: str):
    d = agent_dir(agent_id)
    meta = [{"text": c["text"], "page": c["page"], "document_id": document_id, "filename": filename} for c in chunks]
    np.save(d / f"doc_{document_id}.npy", vectors.astype(np.float32))
    (d / f"doc_{document_id}.json").write_text(json.dumps(meta))
    invalidate(agent_id)


def delete_shard(agent_id: int, document_id: int):
    d = agent_dir(agent_id)
    for ext in ("npy", "json"):
        (d / f"doc_{document_id}.{ext}").unlink(missing_ok=True)
    invalidate(agent_id)


def delete_agent(agent_id: int):
    d = agent_dir(agent_id)
    for f in d.glob("*"):
        f.unlink()
    d.rmdir()
    invalidate(agent_id)


def invalidate(agent_id: int):
    with _lock:
        _cache.pop(agent_id, None)


def _signature(d: Path) -> float:
    return sum(f.stat().st_mtime for f in d.glob("doc_*.npy"))


def _load(agent_id: int):
    d = agent_dir(agent_id)
    sig = _signature(d)
    with _lock:
        cached = _cache.get(agent_id)
        if cached and cached[0] == sig:
            return cached[1], cached[2]
    vectors, meta = [], []
    for npy in sorted(d.glob("doc_*.npy")):
        js = npy.with_suffix(".json")
        if not js.exists():
            continue
        vectors.append(np.load(npy))
        meta.extend(json.loads(js.read_text()))
    if not vectors:
        return None, []
    mat = np.vstack(vectors).astype(np.float32)
    index = faiss.IndexFlatIP(mat.shape[1])
    index.add(mat)
    with _lock:
        _cache[agent_id] = (sig, index, meta)
    return index, meta


def search(agent_id: int, query_vec: np.ndarray, k: int) -> list[dict]:
    index, meta = _load(agent_id)
    if index is None or index.ntotal == 0:
        return []
    if query_vec.shape[1] != index.d:
        return []
    scores, ids = index.search(query_vec.astype(np.float32), min(k, index.ntotal))
    return [dict(meta[i], score=float(s)) for s, i in zip(scores[0], ids[0]) if i >= 0]


def stats(agent_id: int) -> dict:
    index, meta = _load(agent_id)
    return {"vectors": 0 if index is None else index.ntotal, "dimension": 0 if index is None else index.d}
