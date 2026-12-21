import asyncio
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..hpc import lab, resources
from ..hpc.openmp_clean import openmp_available
from ..models import Document, LabRun
from ..rag import embeddings
from ..scheduler.predictor import predictor

router = APIRouter(prefix="/api/lab", tags=["hpc-lab"])
_tasks: set[asyncio.Task] = set()


class LabRequest(BaseModel):
    document_id: int
    ranks: int = Field(2, ge=1, le=64)
    threads: int = Field(1, ge=1, le=64)


class LabRunOut(BaseModel):
    model_config = {"from_attributes": True}
    id: int
    agent_id: int
    document_id: int
    filename: str
    pages: int
    size_bytes: int
    ranks: int
    threads: int
    status: str
    serial: dict
    hpc: dict
    comparison: dict
    error: str
    created_at: datetime
    finished_at: datetime | None


@router.get("")
def lab_info():
    s = get_settings()
    return {
        "total_cores": s.total_cores,
        "mpi_available": resources.mpi_available(),
        "openmp_kernel": openmp_available(),
        "mpi_max_ranks": s.mpi_max_ranks,
        "embedding_model": embeddings.embedder_name(),
        "chunk_size": s.chunk_size,
        "chunk_overlap": s.chunk_overlap,
        "predictor": predictor.info(),
    }


@router.get("/runs", response_model=list[LabRunOut])
def list_runs(db: Session = Depends(get_db)):
    return db.query(LabRun).order_by(LabRun.id.desc()).limit(50).all()


@router.get("/runs/{run_id}", response_model=LabRunOut)
def get_run(run_id: int, db: Session = Depends(get_db)):
    run = db.get(LabRun, run_id)
    if not run:
        raise HTTPException(404, "Lab run not found")
    return run


@router.post("/runs", response_model=LabRunOut, status_code=201)
async def start_run(req: LabRequest, db: Session = Depends(get_db)):
    if not resources.mpi_available():
        raise HTTPException(400, "MPI (mpirun + mpi4py) is not installed on this server")
    doc = db.get(Document, req.document_id)
    if not doc:
        raise HTTPException(404, "Document not found")
    if doc.status != "ready":
        raise HTTPException(409, "Wait until the document has been processed")
    run = LabRun(
        agent_id=doc.agent_id, document_id=doc.id, filename=doc.filename, pages=doc.pages,
        size_bytes=doc.size_bytes, ranks=req.ranks, threads=req.threads,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    task = asyncio.get_running_loop().create_task(lab.execute(run.id, doc.path))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    return run
