"""Compare serial vs MPI document preparation time.

Usage (from backend/):
    python scripts/make_sample_pdf.py --out /tmp/kb.pdf --pages 120
    python scripts/benchmark.py /tmp/kb.pdf --ranks 1 2 4 --threads 1
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))


def run_serial(pdf, threads):
    from app.hpc.pipeline import run_local

    t = time.perf_counter()
    chunks, _, timings = run_local(pdf, threads, 800, 120)
    return time.perf_counter() - t, len(chunks), timings


def run_mpi(pdf, ranks, threads, mpirun):
    out = Path(tempfile.mkdtemp())
    cmd = [mpirun, "-n", str(ranks), "--oversubscribe", "--bind-to", "none", sys.executable, "-m", "app.hpc.mpi_worker",
           "--input", pdf, "--output", str(out), "--threads", str(threads)]
    t = time.perf_counter()
    subprocess.run(cmd, cwd=BACKEND, env=dict(os.environ, PYTHONPATH=str(BACKEND)), check=True, capture_output=True)
    wall = time.perf_counter() - t
    timings = json.loads((out / "timings.json").read_text())
    return wall, len(json.loads((out / "chunks.json").read_text())), timings


def main():
    p = argparse.ArgumentParser()
    p.add_argument("pdf")
    p.add_argument("--ranks", type=int, nargs="+", default=[1, 2, 4])
    p.add_argument("--threads", type=int, default=1)
    p.add_argument("--mpirun", default="mpirun")
    a = p.parse_args()

    base, n, t = run_serial(a.pdf, a.threads)
    proc = base - t["model_load_s"]
    print(f"{'mode':<12}{'wall s':>10}{'processing s':>15}{'speedup':>10}{'chunks':>8}")
    print(f"{'serial':<12}{base:>10.2f}{proc:>15.2f}{1.0:>10.2f}{n:>8}")
    for r in a.ranks:
        wall, n, t = run_mpi(a.pdf, r, a.threads, a.mpirun)
        mp = t["extract_s"] + t["clean_s"] + t["chunk_s"] + t["embed_s"]
        print(f"{'mpi x' + str(r):<12}{wall:>10.2f}{mp:>15.2f}{proc / mp if mp else 0:>10.2f}{n:>8}")


if __name__ == "__main__":
    main()
