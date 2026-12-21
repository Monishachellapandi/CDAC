"""MPI document-processing worker.

Launched by the scheduler as:
    mpirun -n <ranks> python -m app.hpc.mpi_worker --input doc.pdf --output out_dir --threads <omp threads>
or inside a Slurm job via `srun`. Pages are block-distributed across ranks;
every rank extracts, cleans (OpenMP), chunks and embeds its pages, then rank 0
gathers the results and writes `chunks.json`, `vectors.npy` and `timings.json`.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
from mpi4py import MPI


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--chunk-size", type=int, default=800)
    parser.add_argument("--overlap", type=int, default=120)
    args = parser.parse_args()

    os.environ.setdefault("OMP_NUM_THREADS", str(args.threads))
    comm = MPI.COMM_WORLD
    rank, size = comm.Get_rank(), comm.Get_size()
    wall = time.perf_counter()

    from app.hpc.pipeline import process_range
    from app.rag import embeddings, extract

    n_pages = extract.page_count(args.input) if rank == 0 else None
    n_pages = comm.bcast(n_pages, root=0)
    start = rank * n_pages // size
    end = (rank + 1) * n_pages // size

    t = time.perf_counter()
    dim = embeddings.dimension()
    load_s = time.perf_counter() - t

    if end > start:
        chunks, vectors, timings = process_range(args.input, start, end, args.threads, args.chunk_size, args.overlap)
    else:
        chunks, vectors, timings = [], np.zeros((0, dim), dtype=np.float32), {}
    timings["model_load_s"] = load_s
    timings.update(rank=rank, pages=[start, end], chunks=len(chunks))

    gathered = comm.gather((chunks, np.asarray(vectors, dtype=np.float32), timings), root=0)
    if rank == 0:
        out = Path(args.output)
        out.mkdir(parents=True, exist_ok=True)
        all_chunks = [c for g in gathered for c in g[0]]
        mats = [g[1] for g in gathered if len(g[1])]
        all_vecs = np.vstack(mats) if mats else np.zeros((0, dim), dtype=np.float32)
        per_rank = [g[2] for g in gathered]
        stage_max = {
            k: max(r.get(k, 0.0) for r in per_rank)
            for k in ("model_load_s", "extract_s", "clean_s", "chunk_s", "embed_s")
        }
        summary = dict(stage_max, ranks=size, pages=n_pages, per_rank=per_rank, wall_s=time.perf_counter() - wall)
        np.save(out / "vectors.npy", all_vecs)
        (out / "chunks.json").write_text(json.dumps(all_chunks))
        (out / "timings.json").write_text(json.dumps(summary))
    comm.Barrier()


if __name__ == "__main__":
    sys.exit(main())
