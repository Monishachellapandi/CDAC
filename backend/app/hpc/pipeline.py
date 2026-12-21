"""Knowledge-preparation pipeline: extraction -> cleaning (OpenMP) -> chunking -> embedding.

`process_range` handles one slice of pages and is shared by the in-process
(local) backend and every MPI rank.
"""
import time

import numpy as np

from ..rag import chunking, embeddings, extract
from .openmp_clean import clean_pages


def process_range(path: str, start: int, end: int | None, threads: int, chunk_size: int, overlap: int):
    timings = {}
    t = time.perf_counter()
    raw = extract.extract_pages(path, start, end)
    timings["extract_s"] = time.perf_counter() - t

    t = time.perf_counter()
    cleaned = clean_pages(raw, threads=threads)
    timings["clean_s"] = time.perf_counter() - t

    t = time.perf_counter()
    chunks = chunking.chunk_pages(cleaned, start, chunk_size, overlap)
    timings["chunk_s"] = time.perf_counter() - t

    t = time.perf_counter()
    vectors = embeddings.embed([c["text"] for c in chunks], threads=threads)
    timings["embed_s"] = time.perf_counter() - t
    return chunks, vectors, timings


def run_local(path: str, threads: int, chunk_size: int, overlap: int):
    t = time.perf_counter()
    embeddings.dimension()  # warm model so load time is reported separately
    load_s = time.perf_counter() - t
    chunks, vectors, timings = process_range(path, 0, None, threads, chunk_size, overlap)
    timings["model_load_s"] = load_s
    return chunks, np.asarray(vectors, dtype=np.float32), timings
