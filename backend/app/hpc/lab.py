"""HPC Lab: process one real document twice and compare.

1. Normal: a single process with one thread (no MPI, OpenMP and torch limited to 1 thread).
2. HPC: `mpirun -n <ranks>`, each rank handling a block of pages with <threads> OpenMP/torch threads.

Both runs use the same extraction, cleaning, chunking and embedding code. The outputs
are compared chunk by chunk: only chunks spanning the page boundary between two ranks
can differ, because each rank starts a fresh chunk at its first page.
"""
import asyncio
import json
import logging
import shutil
import time
from datetime import datetime

import numpy as np

from ..config import get_settings
from ..db import SessionLocal
from ..models import LabRun
from ..scheduler.predictor import predictor
from ..scheduler.queue import get_scheduler
from . import pipeline

log = logging.getLogger(__name__)
STAGES = ("extract_s", "clean_s", "chunk_s", "embed_s")
_lock = asyncio.Lock()


def _processing(t: dict) -> float:
    return sum(t.get(k, 0.0) for k in STAGES)


def _set(run_id: int, **fields):
    with SessionLocal() as db:
        run = db.get(LabRun, run_id)
        for k, v in fields.items():
            setattr(run, k, v)
        db.commit()


async def execute(run_id: int, path: str):
    s = get_settings()
    sched = get_scheduler()
    key = f"lab-{run_id}"
    async with _lock:
        with SessionLocal() as db:
            run = db.get(LabRun, run_id)
            ranks, threads, size, pages = run.ranks, run.threads, run.size_bytes, run.pages
        await sched.acquire_cores(key, ranks * threads)
        out_dir = s.data_dir / "lab" / f"run_{run_id}"
        try:
            _set(run_id, status="serial")
            t = time.perf_counter()
            s_chunks, s_vecs, s_t = await asyncio.to_thread(pipeline.run_local, path, 1, s.chunk_size, s.chunk_overlap)
            serial = dict(s_t, wall_s=time.perf_counter() - t, processing_s=_processing(s_t), chunks=len(s_chunks), ranks=1, threads=1)
            _set(run_id, status="hpc", serial=serial)

            if out_dir.exists():
                shutil.rmtree(out_dir)
            out_dir.mkdir(parents=True)
            t = time.perf_counter()
            await sched.run_mpi(path, out_dir, ranks, threads)
            wall = time.perf_counter() - t
            h_t = json.loads((out_dir / "timings.json").read_text())
            h_chunks = json.loads((out_dir / "chunks.json").read_text())
            h_vecs = np.load(out_dir / "vectors.npy")
            hpc = dict(h_t, wall_s=wall, processing_s=_processing(h_t), chunks=len(h_chunks), threads=threads)

            serial_idx = {c["text"]: i for i, c in enumerate(s_chunks)}
            pairs = [(serial_idx[c["text"]], j) for j, c in enumerate(h_chunks) if c["text"] in serial_idx]
            max_diff = max((float(np.abs(s_vecs[i] - h_vecs[j]).max()) for i, j in pairs), default=None)
            speedup = serial["processing_s"] / hpc["processing_s"] if hpc["processing_s"] else 0.0
            comparison = {
                "speedup": speedup,
                "wall_speedup": serial["wall_s"] / wall if wall else 0.0,
                "efficiency": speedup / (ranks * threads),
                "cores": ranks * threads,
                "matching_chunks": len(pairs),
                "boundary_chunks": len(h_chunks) - len(pairs),
                "max_vector_diff": max_diff,
            }
            _set(run_id, status="completed", hpc=hpc, comparison=comparison, finished_at=datetime.utcnow())
            predictor.observe(size, pages, 1, 1, 0, serial["wall_s"])
            predictor.observe(size, pages, ranks, threads, 0, wall)
        except Exception as exc:  # noqa: BLE001
            log.exception("lab run %s failed", run_id)
            _set(run_id, status="failed", error=str(exc)[:2000], finished_at=datetime.utcnow())
        finally:
            sched.release_cores(key)
            shutil.rmtree(out_dir, ignore_errors=True)
