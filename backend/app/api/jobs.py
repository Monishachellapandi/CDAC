from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..hpc import resources
from ..hpc.openmp_clean import openmp_available
from ..models import Agent, Document, Job
from ..scheduler.predictor import predictor
from ..scheduler.queue import get_scheduler
from ..schemas import JobOut

router = APIRouter(prefix="/api", tags=["hpc"])


def to_out(db: Session, job: Job) -> JobOut:
    out = JobOut.model_validate(job)
    doc = db.get(Document, job.document_id)
    agent = db.get(Agent, job.agent_id)
    out.filename = doc.filename if doc else "(deleted)"
    out.agent_name = agent.name if agent else "(deleted)"
    return out


@router.get("/jobs", response_model=list[JobOut])
def list_jobs(status: str | None = None, limit: int = 100, db: Session = Depends(get_db)):
    q = db.query(Job)
    if status:
        q = q.filter(Job.status == status)
    return [to_out(db, j) for j in q.order_by(Job.submitted_at.desc()).limit(min(limit, 500))]


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return to_out(db, job)


@router.post("/jobs/{job_id}/retry", response_model=JobOut)
def retry_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if job.status != "failed":
        raise HTTPException(409, "Only failed jobs can be retried")
    if not db.get(Document, job.document_id):
        raise HTTPException(410, "Document was deleted")
    get_scheduler().retry(db, job)
    return to_out(db, job)


@router.get("/scheduler")
def scheduler_status(db: Session = Depends(get_db)):
    s = get_settings()
    sched = get_scheduler()
    return {
        "total_cores": s.total_cores,
        "busy_cores": sched.busy_cores,
        "free_cores": sched.free_cores,
        "max_concurrent_jobs": s.max_concurrent_jobs,
        "running": db.query(Job).filter(Job.status == "running").count(),
        "queued": db.query(Job).filter(Job.status == "queued").count(),
        "execution_backend": s.execution_backend,
        "available_backends": resources.available_backends(),
        "host_usage": resources.host_usage(),
        "openmp_kernel": openmp_available(),
        "mpi_max_ranks": s.mpi_max_ranks,
        "policy": "score = 100*priority + waited_s/10 - predicted_runtime_s (priority + aging + shortest-job-first)",
        "predictor": predictor.info(),
    }
