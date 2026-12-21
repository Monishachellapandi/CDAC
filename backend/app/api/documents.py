import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..models import Document, Job
from ..rag import extract, vector_store
from ..scheduler.queue import get_scheduler
from ..schemas import DocumentOut
from .agents import get_agent_or_404

router = APIRouter(prefix="/api/agents/{agent_id}/documents", tags=["documents"])
MAX_UPLOAD_BYTES = 50 * 1024 * 1024


@router.get("", response_model=list[DocumentOut])
def list_documents(agent_id: int, db: Session = Depends(get_db)):
    get_agent_or_404(db, agent_id)
    return db.query(Document).filter(Document.agent_id == agent_id).order_by(Document.created_at.desc()).all()


@router.post("", response_model=list[DocumentOut], status_code=201)
async def upload_documents(agent_id: int, files: list[UploadFile] = File(...), db: Session = Depends(get_db)):
    agent = get_agent_or_404(db, agent_id)
    settings = get_settings()
    names = [Path(f.filename or "document").name for f in files]
    for name in names:
        if Path(name).suffix.lower() not in extract.SUPPORTED_EXTENSIONS:
            raise HTTPException(400, f"{name}: unsupported type. Allowed: {', '.join(sorted(extract.SUPPORTED_EXTENSIONS))}")
    saved: list[tuple[str, Path, int, int]] = []
    try:
        for f, name in zip(files, names):
            safe = re.sub(r"[^A-Za-z0-9._-]", "_", name)
            dest = settings.uploads_dir / f"agent_{agent_id}" / f"{uuid.uuid4().hex[:8]}_{safe}"
            dest.parent.mkdir(parents=True, exist_ok=True)
            saved.append((name, dest, 0, 0))
            size = 0
            with dest.open("wb") as out:
                while chunk := await f.read(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_UPLOAD_BYTES:
                        raise HTTPException(413, f"{name}: file exceeds 50 MB")
                    out.write(chunk)
            try:
                pages = extract.page_count(dest)
            except Exception as exc:  # noqa: BLE001
                raise HTTPException(400, f"{name}: could not read file ({exc})") from exc
            saved[-1] = (name, dest, size, pages)
    except BaseException:
        for _, dest, _, _ in saved:
            dest.unlink(missing_ok=True)
        raise
    created = []
    for name, dest, size, pages in saved:
        doc = Document(agent_id=agent_id, filename=name, path=str(dest), size_bytes=size, pages=pages)
        db.add(doc)
        db.commit()
        get_scheduler().submit(db, doc, agent.priority)
        created.append(doc)
    return created


@router.delete("/{document_id}", status_code=204)
def delete_document(agent_id: int, document_id: int, db: Session = Depends(get_db)):
    doc = db.get(Document, document_id)
    if not doc or doc.agent_id != agent_id:
        raise HTTPException(404, "Document not found")
    if doc.status == "processing":
        raise HTTPException(409, "Document is being processed")
    db.query(Job).filter(Job.document_id == document_id, Job.status == "queued").delete()
    db.query(Job).filter(Job.document_id == document_id, Job.status == "failed").update(
        {Job.status: "cancelled", Job.error: "Document was deleted"}
    )
    Path(doc.path).unlink(missing_ok=True)
    vector_store.delete_shard(agent_id, document_id)
    db.delete(doc)
    db.commit()
