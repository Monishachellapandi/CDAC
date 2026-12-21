from collections import Counter
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..models import Agent, CallSchedule, Document, Job, Message
from ..rag.embeddings import embedder_name
from ..services.llm import llm_enabled

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    s = get_settings()
    jobs = db.query(Job).all()
    done = [j for j in jobs if j.status == "completed" and j.actual_runtime_s]
    since = datetime.utcnow() - timedelta(days=6)
    msgs = db.query(Message).filter(Message.created_at >= since.replace(hour=0, minute=0, second=0), Message.role == "user").all()
    per_day = Counter(m.created_at.strftime("%Y-%m-%d") for m in msgs)
    by_channel = Counter(m.channel for m in msgs)
    days = [(since + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7)]
    calls = db.query(CallSchedule).all()
    return {
        "counts": {
            "agents": db.query(Agent).count(),
            "documents": db.query(Document).count(),
            "ready_documents": db.query(Document).filter(Document.status == "ready").count(),
            "jobs_queued": sum(j.status == "queued" for j in jobs),
            "jobs_running": sum(j.status == "running" for j in jobs),
            "jobs_completed": len(done),
            "jobs_failed": sum(j.status == "failed" for j in jobs),
            "conversations": db.query(Message.session_id).distinct().count(),
            "calls_scheduled": sum(c.status == "scheduled" for c in calls),
            "calls_completed": sum(c.status == "completed" for c in calls),
        },
        "messages_per_day": [{"day": d[5:], "messages": per_day.get(d, 0)} for d in days],
        "messages_by_channel": [{"channel": k, "count": v} for k, v in by_channel.items()],
        "backend_usage": [{"backend": k, "jobs": v} for k, v in Counter(j.backend for j in jobs).items()],
        "prediction_accuracy": [
            {"job": f"#{j.id}", "predicted": round(j.predicted_runtime_s, 2), "actual": round(j.actual_runtime_s, 2)}
            for j in sorted(done, key=lambda j: j.id)[-15:]
        ],
        "avg_runtime_s": round(sum(j.actual_runtime_s for j in done) / len(done), 2) if done else None,
        "avg_wait_s": round(sum(j.actual_wait_s or 0 for j in done) / len(done), 2) if done else None,
        "integrations": {
            "llm": f"Gemini ({s.gemini_model})" if llm_enabled() else "Fallback (no GEMINI_API_KEY)",
            "embeddings": embedder_name(),
            "twilio": s.twilio_enabled,
            "public_base_url": s.public_base_url or None,
        },
    }
