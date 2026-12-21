"""Resource discovery and per-job allocation."""
import importlib.util
import shutil

from ..config import get_settings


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
