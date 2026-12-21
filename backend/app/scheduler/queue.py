"""Queue-aware scheduler for knowledge-preparation jobs.

Policy
- Score = 100 * priority + aging (1 point per 10 s waited) - predicted runtime.
  High-priority agents go first, short jobs are favoured (SJF) and aging
  prevents starvation of large uploads.
- A job is started only when a concurrency slot and enough free cores exist;
  the allocation (backend, MPI ranks, OpenMP threads) is chosen from the free
  cores at dispatch time.
- Waiting times are predicted by simulating the queue with the ML runtime model.
"""
import asyncio
import json
import logging
import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

from ..config import BASE_DIR, get_settings
from ..db import SessionLocal
from ..hpc import pipeline, resources
from ..models import Document, Job, LabRun
from ..rag import vector_store
from .predictor import predictor

log = logging.getLogger(__name__)


class JobScheduler:
    def __init__(self):
        self.settings = get_settings()
        self._wake = asyncio.Event()
        self._task: asyncio.Task | None = None
        self._running: dict[int | str, int] = {}  # job id or lab key -> cores in use

    # ---------- lifecycle ----------
    async def start(self):
        with SessionLocal() as db:
            history = [
                (j.size_bytes, j.pages, j.ranks, j.threads, j.queue_length_at_submit, j.actual_runtime_s)
                for j in db.query(Job).filter(Job.status == "completed", Job.actual_runtime_s.isnot(None))
            ]
            for run in db.query(LabRun).filter(LabRun.status == "completed"):
                history += [
                    (run.size_bytes, run.pages, 1, 1, 0, run.serial["wall_s"]),
                    (run.size_bytes, run.pages, run.ranks, run.threads, 0, run.hpc["wall_s"]),
                ]
            predictor.load(history)
            for job in db.query(Job).filter(Job.status == "running"):
                job.status = "queued"
                job.started_at = None
            db.commit()
        self._task = asyncio.create_task(self._loop())

    async def stop(self):
        if self._task:
            self._task.cancel()

    def wake(self):
        self._wake.set()

    @property
    def busy_cores(self) -> int:
        return sum(self._running.values())

    @property
    def free_cores(self) -> int:
        return max(0, self.settings.total_cores - self.busy_cores)

    # ---------- submission ----------
    def submit(self, db, document: Document, priority: int) -> Job:
        queue_len = db.query(Job).filter(Job.status.in_(["queued", "running"])).count()
        backend, ranks, threads = resources.choose_allocation(document.pages, document.size_bytes, self.settings.total_cores)
        job = Job(
            agent_id=document.agent_id,
            document_id=document.id,
            priority=priority,
            backend=backend,
            ranks=ranks,
            threads=threads,
            size_bytes=document.size_bytes,
            pages=document.pages,
            queue_length_at_submit=queue_len,
            predicted_runtime_s=predictor.predict(document.size_bytes, document.pages, ranks, threads, queue_len),
        )
        db.add(job)
        db.commit()
        self.refresh_wait_predictions(db)
        self.wake()
        return job

    def retry(self, db, job: Job):
        job.status, job.error = "queued", ""
        job.submitted_at, job.started_at, job.finished_at = datetime.utcnow(), None, None
        job.actual_runtime_s = job.actual_wait_s = None
        doc = db.get(Document, job.document_id)
        if doc:
            doc.status = "queued"
        db.commit()
        self.refresh_wait_predictions(db)
        self.wake()

    # ---------- policy ----------
    @staticmethod
    def score(job: Job, now: datetime) -> float:
        waited = (now - job.submitted_at).total_seconds()
        return 100 * job.priority + waited / 10 - job.predicted_runtime_s

    def refresh_wait_predictions(self, db):
        now = datetime.utcnow()
        slots = [0.0] * self.settings.max_concurrent_jobs
        running = db.query(Job).filter(Job.status == "running").all()
        for i, job in enumerate(running[: len(slots)]):
            elapsed = (now - (job.started_at or now)).total_seconds()
            slots[i] = max(0.0, job.predicted_runtime_s - elapsed)
        queued = sorted(db.query(Job).filter(Job.status == "queued").all(), key=lambda j: -self.score(j, now))
        for job in queued:
            idx = int(np.argmin(slots))
            job.predicted_wait_s = round(slots[idx], 2)
            slots[idx] += job.predicted_runtime_s
        db.commit()

    # ---------- main loop ----------
    async def _loop(self):
        while True:
            try:
                self._dispatch()
            except Exception:  # noqa: BLE001
                log.exception("scheduler dispatch failed")
            self._wake.clear()
            try:
                await asyncio.wait_for(self._wake.wait(), timeout=2)
            except asyncio.TimeoutError:
                pass

    def _dispatch(self):
        with SessionLocal() as db:
            now = datetime.utcnow()
            queued = sorted(db.query(Job).filter(Job.status == "queued").all(), key=lambda j: -self.score(j, now))
            for job in queued:
                if len(self._running) >= self.settings.max_concurrent_jobs or self.free_cores <= 0:
                    break
                backend, ranks, threads = resources.choose_allocation(job.pages, job.size_bytes, self.free_cores)
                cores = 0 if backend == "slurm" else ranks * threads
                job.backend, job.ranks, job.threads = backend, ranks, threads
                job.status = "running"
                job.started_at = now
                job.actual_wait_s = (now - job.submitted_at).total_seconds()
                job.predicted_runtime_s = predictor.predict(job.size_bytes, job.pages, ranks, threads, job.queue_length_at_submit)
                doc = db.get(Document, job.document_id)
                if doc:
                    doc.status = "processing"
                db.commit()
                self._running[job.id] = cores
                asyncio.create_task(self._run(job.id))
            self.refresh_wait_predictions(db)

    async def _run(self, job_id: int):
        t0 = time.perf_counter()
        with SessionLocal() as db:
            job = db.get(Job, job_id)
            doc = db.get(Document, job.document_id)
            if doc is None:
                job.status, job.error, job.finished_at = "cancelled", "Document was deleted", datetime.utcnow()
                db.commit()
                self._running.pop(job_id, None)
                self.wake()
                return
            backend, ranks, threads = job.backend, job.ranks, job.threads
            path, filename, agent_id, doc_id = doc.path, doc.filename, doc.agent_id, doc.id
        s = self.settings
        try:
            if backend == "local":
                chunks, vectors, timings = await asyncio.to_thread(pipeline.run_local, path, threads, s.chunk_size, s.chunk_overlap)
            else:
                chunks, vectors, timings = await self._run_external(job_id, backend, ranks, threads, path)
            vector_store.save_shard(agent_id, doc_id, vectors, chunks, filename)
            runtime = time.perf_counter() - t0
            with SessionLocal() as db:
                job = db.get(Job, job_id)
                doc = db.get(Document, doc_id)
                job.status = "completed"
                job.actual_runtime_s = round(runtime, 3)
                job.stage_timings = {k: (round(v, 3) if isinstance(v, float) else v) for k, v in timings.items()}
                job.finished_at = datetime.utcnow()
                if doc:
                    doc.status = "ready"
                    doc.chunks = len(chunks)
                else:
                    vector_store.delete_shard(agent_id, doc_id)
                db.commit()
                predictor.observe(job.size_bytes, job.pages, job.ranks, job.threads, job.queue_length_at_submit, runtime)
        except Exception as exc:  # noqa: BLE001
            log.exception("job %s failed", job_id)
            with SessionLocal() as db:
                job = db.get(Job, job_id)
                doc = db.get(Document, doc_id)
                job.status = "failed"
                job.error = str(exc)[:2000]
                job.finished_at = datetime.utcnow()
                if doc:
                    doc.status = "failed"
                db.commit()
        finally:
            self._running.pop(job_id, None)
            self.wake()

    def _worker_cmd(self, path: str, out_dir: Path, threads: int) -> list[str]:
        s = self.settings
        return [
            sys.executable, "-m", "app.hpc.mpi_worker",
            "--input", str(path), "--output", str(out_dir), "--threads", str(threads),
            "--chunk-size", str(s.chunk_size), "--overlap", str(s.chunk_overlap),
        ]

    async def _run_external(self, job_id: int, backend: str, ranks: int, threads: int, path: str):
        s = self.settings
        out_dir = s.data_dir / "jobs" / f"job_{job_id}"
        if out_dir.exists():
            shutil.rmtree(out_dir)
        out_dir.mkdir(parents=True)
        env = dict(os.environ, PYTHONPATH=str(BASE_DIR), OMP_NUM_THREADS=str(threads))

        if backend == "mpi":
            await self.run_mpi(path, out_dir, ranks, threads)
        else:
            await self._run_slurm(job_id, ranks, threads, path, out_dir, env)

        chunks = json.loads((out_dir / "chunks.json").read_text())
        vectors = np.load(out_dir / "vectors.npy")
        timings = json.loads((out_dir / "timings.json").read_text())
        return chunks, vectors, timings

    async def run_mpi(self, path: str, out_dir: Path, ranks: int, threads: int):
        s = self.settings
        env = dict(os.environ, PYTHONPATH=str(BASE_DIR), OMP_NUM_THREADS=str(threads))
        cmd = [s.mpirun_path, "-n", str(ranks), "--oversubscribe", "--bind-to", "none", *s.mpirun_extra_args.split(), *self._worker_cmd(path, out_dir, threads)]
        proc = await asyncio.create_subprocess_exec(*cmd, cwd=BASE_DIR, env=env, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        output, _ = await proc.communicate()
        (out_dir / "mpirun.log").write_bytes(output)
        if proc.returncode != 0:
            raise RuntimeError(f"mpirun exited with {proc.returncode}: {output.decode(errors='ignore')[-1500:]}")

    async def acquire_cores(self, key: str, cores: int):
        """Reserve cores outside the queue (HPC Lab) once no queue job needs them."""
        cores = min(cores, self.settings.total_cores)
        while self.free_cores < cores:
            await asyncio.sleep(1)
        self._running[key] = cores

    def release_cores(self, key: str):
        self._running.pop(key, None)
        self.wake()

    async def _run_slurm(self, job_id, ranks, threads, path, out_dir, env):
        s = self.settings
        template = (BASE_DIR.parent / "slurm" / "rag_job.sbatch.tmpl").read_text()
        script = template.format(
            job_name=f"rag_{job_id}", partition=s.slurm_partition, ntasks=ranks, cpus=threads,
            log=out_dir / "slurm-%j.out", workdir=BASE_DIR, python=sys.executable,
            command=" ".join(self._worker_cmd(path, out_dir, threads)[1:]),
        )
        script_path = out_dir / "job.sbatch"
        script_path.write_text(script)
        proc = await asyncio.create_subprocess_exec("sbatch", "--parsable", str(script_path), env=env, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        out, err = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"sbatch failed: {err.decode()}")
        slurm_id = out.decode().strip().split(";")[0]
        while True:
            await asyncio.sleep(3)
            p = await asyncio.create_subprocess_exec("sacct", "-j", slurm_id, "-n", "-X", "-o", "State", stdout=asyncio.subprocess.PIPE)
            state = (await p.communicate())[0].decode().strip().split("\n")[0].strip()
            if state.startswith("COMPLETED"):
                return
            if not state:
                q = await asyncio.create_subprocess_exec("squeue", "-h", "-j", slurm_id, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                q_out, q_err = await q.communicate()
                if q_out.strip() or (q.returncode != 0 and b"Invalid job id" not in q_err):
                    continue
                if (out_dir / "chunks.json").exists():
                    return
                raise RuntimeError(f"Slurm job {slurm_id} left the queue without output (no sacct accounting)")
            if state and not state.startswith(("PENDING", "RUNNING", "CONFIGURING", "COMPLETING")):
                raise RuntimeError(f"Slurm job {slurm_id} ended with state {state}")


scheduler: JobScheduler | None = None


def get_scheduler() -> JobScheduler:
    global scheduler
    if scheduler is None:
        scheduler = JobScheduler()
    return scheduler
