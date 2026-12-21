"""Per-agent FAISS indexes built from per-document embedding shards.

Each processed document stores `doc_<id>.npy` (embeddings) and `doc_<id>.json`
(chunk metadata). The agent index is the concatenation of its shards, cached in
memory and rebuilt when shards change, which makes document deletion trivial.
"""
import json
import math
import re
import threading
from collections import Counter
from pathlib import Path

import faiss
import numpy as np

from ..config import get_settings

_cache: dict[int, tuple[float, faiss.Index, list[dict], list[set[str]], dict[str, float]]] = {}
_lock = threading.Lock()
LEXICAL_WEIGHT = 0.3
_TOKEN = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    "a an and are as at be by can do does for from how i in is it me my of on or our per the this to what when where which who why will with you your".split()
)


def tokenize(text: str) -> set[str]:
    words = [t for t in _TOKEN.findall(text.lower()) if t not in _STOPWORDS]
    return set(words) | {f"{a} {b}" for a, b in zip(words, words[1:])}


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
            return cached[1:]
    vectors, meta = [], []
    for npy in sorted(d.glob("doc_*.npy")):
        js = npy.with_suffix(".json")
        if not js.exists():
            continue
        vectors.append(np.load(npy))
        meta.extend(json.loads(js.read_text()))
    if not vectors:
        return None, [], [], {}
    mat = np.vstack(vectors).astype(np.float32)
    index = faiss.IndexFlatIP(mat.shape[1])
    index.add(mat)
    tokens = [tokenize(m["text"]) for m in meta]
    df = Counter(t for ts in tokens for t in ts)
    idf = {t: math.log(1 + len(meta) / n) for t, n in df.items()}
    with _lock:
        _cache[agent_id] = (sig, index, meta, tokens, idf)
    return index, meta, tokens, idf


def search(agent_id: int, query_vec: np.ndarray, k: int, query_text: str = "") -> list[dict]:
    """Dense FAISS search, re-ranked with IDF-weighted keyword overlap when query text is given.

    Keyword overlap separates chunks that embed almost identically but differ in a
    decisive term (e.g. "CloudCRM Pro" vs "CloudCRM Enterprise").
    """
    index, meta, tokens, idf = _load(agent_id)
    if index is None or index.ntotal == 0:
        return []
    if query_vec.shape[1] != index.d:
        return []
    q_terms = [t for t in tokenize(query_text) if t in idf]
    if not q_terms:
        scores, ids = index.search(query_vec.astype(np.float32), min(k, index.ntotal))
        return [dict(meta[i], score=float(s)) for s, i in zip(scores[0], ids[0]) if i >= 0]
    scores, ids = index.search(query_vec.astype(np.float32), index.ntotal)
    dense = {int(i): float(s) for s, i in zip(scores[0], ids[0]) if i >= 0}
    q_weight = sum(idf[t] for t in q_terms)
    ranked = sorted(
        ((d + LEXICAL_WEIGHT * sum(idf[t] for t in q_terms if t in tokens[i]) / q_weight, i) for i, d in dense.items()),
        reverse=True,
    )
    return [dict(meta[i], score=s) for s, i in ranked[:k]]


def stats(agent_id: int) -> dict:
    index = _load(agent_id)[0]
    return {"vectors": 0 if index is None else index.ntotal, "dimension": 0 if index is None else index.d}
