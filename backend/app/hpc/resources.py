"""Resource discovery and per-job allocation."""
import importlib.util
import shutil
import threading
import time

import psutil

from ..config import get_settings

_usage_lock = threading.Lock()
_usage_sampled_at = 0.0
_usage_sample: dict[str, float] = {}


def mpi_available() -> bool:
    s = get_settings()
    return bool(shutil.which(s.mpirun_path)) and importlib.util.find_spec("mpi4py") is not None


def slurm_available() -> bool:
    return bool(shutil.which("sbatch")) and bool(shutil.which("sacct"))


def available_backends() -> list[str]:
    out = ["local"]
    if mpi_available():
        out.append("mpi")
    if slurm_available():
        out.append("slurm")
    return out


def host_usage() -> dict[str, float]:
    """Return cached host utilization and this backend process's resident memory."""
    global _usage_sampled_at, _usage_sample
    with _usage_lock:
        now = time.monotonic()
        if now - _usage_sampled_at >= 1:
            process = psutil.Process()
            _usage_sample = {
                "cpu_percent": round(psutil.cpu_percent(interval=0.1), 1),
                "memory_percent": round(psutil.virtual_memory().percent, 1),
                "backend_memory_mb": round(process.memory_info().rss / (1024 * 1024), 1),
            }
            _usage_sampled_at = time.monotonic()
        return dict(_usage_sample)


def choose_allocation(pages: int, size_bytes: int, free_cores: int) -> tuple[str, int, int]:
    """Pick (backend, mpi_ranks, omp_threads) for a job.

    Small documents run in-process; larger ones are split across MPI ranks
    (roughly one rank per 4 pages, capped by free cores and MPI_MAX_RANKS).
    Remaining cores are given to OpenMP/torch threads inside each rank.
    """
    s = get_settings()
    free_cores = max(1, free_cores)
    preferred = s.execution_backend
    backends = available_backends()

    if preferred in ("slurm", "auto") and "slurm" in backends and pages >= 8:
        ranks = max(1, min(s.mpi_max_ranks, pages // 4))
        return "slurm", ranks, 1

    if preferred in ("mpi", "auto") and "mpi" in backends and (pages >= 8 or preferred == "mpi"):
        ranks = max(1, min(s.mpi_max_ranks, free_cores, max(1, pages // 4)))
        threads = max(1, free_cores // ranks)
        if ranks > 1 or preferred == "mpi":
            return "mpi", ranks, threads

    return "local", 1, free_cores
