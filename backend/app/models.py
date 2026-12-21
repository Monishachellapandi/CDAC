from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now():
    return datetime.utcnow()


class Agent(Base):
    __tablename__ = "agents"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    company_name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    products: Mapped[str] = mapped_column(Text, default="")
    pricing: Mapped[str] = mapped_column(Text, default="")
    policies: Mapped[str] = mapped_column(Text, default="")
    tone: Mapped[str] = mapped_column(String(60), default="friendly")
    language: Mapped[str] = mapped_column(String(20), default="en-US")
    greeting: Mapped[str] = mapped_column(Text, default="")
    priority: Mapped[int] = mapped_column(Integer, default=1)  # 0 low, 1 normal, 2 high
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    documents: Mapped[list["Document"]] = relationship(back_populates="agent", cascade="all, delete-orphan")
    schedules: Mapped[list["CallSchedule"]] = relationship(back_populates="agent", cascade="all, delete-orphan")


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("agents.id"))
    filename: Mapped[str] = mapped_column(String(255))
    path: Mapped[str] = mapped_column(String(500))
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    pages: Mapped[int] = mapped_column(Integer, default=0)
    chunks: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued|processing|ready|failed
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    agent: Mapped[Agent] = relationship(back_populates="documents")


class Job(Base):
    """A knowledge-preparation job managed by the queue-aware scheduler."""

    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("agents.id"))
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued|running|completed|failed
    priority: Mapped[int] = mapped_column(Integer, default=1)
    backend: Mapped[str] = mapped_column(String(20), default="local")
    ranks: Mapped[int] = mapped_column(Integer, default=1)
    threads: Mapped[int] = mapped_column(Integer, default=1)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    pages: Mapped[int] = mapped_column(Integer, default=0)
    queue_length_at_submit: Mapped[int] = mapped_column(Integer, default=0)
    predicted_runtime_s: Mapped[float] = mapped_column(Float, default=0.0)
    predicted_wait_s: Mapped[float] = mapped_column(Float, default=0.0)
    actual_runtime_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    actual_wait_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    stage_timings: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str] = mapped_column(Text, default="")
    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class LabRun(Base):
    """HPC Lab experiment: one document processed serially and with MPI + OpenMP."""

    __tablename__ = "lab_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    agent_id: Mapped[int] = mapped_column(Integer)
    document_id: Mapped[int] = mapped_column(Integer)
    filename: Mapped[str] = mapped_column(String(255))
    pages: Mapped[int] = mapped_column(Integer, default=0)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    ranks: Mapped[int] = mapped_column(Integer, default=2)
    threads: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued|serial|hpc|completed|failed
    serial: Mapped[dict] = mapped_column(JSON, default=dict)
    hpc: Mapped[dict] = mapped_column(JSON, default=dict)
    comparison: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class CallSchedule(Base):
    __tablename__ = "call_schedules"
    id: Mapped[int] = mapped_column(primary_key=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("agents.id"))
    contact_name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(32))
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")
    scheduled_local: Mapped[datetime] = mapped_column(DateTime)  # wall-clock time in `timezone`
    scheduled_utc: Mapped[datetime] = mapped_column(DateTime)
    purpose: Mapped[str] = mapped_column(Text, default="")
    consent: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="scheduled")  # scheduled|calling|completed|failed|blocked|cancelled
    status_detail: Mapped[str] = mapped_column(Text, default="")
    twilio_sid: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    agent: Mapped[Agent] = relationship(back_populates="schedules")


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("agents.id"))
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    channel: Mapped[str] = mapped_column(String(10), default="text")  # text|voice|phone
    role: Mapped[str] = mapped_column(String(10))  # user|agent
    content: Mapped[str] = mapped_column(Text)
    sources: Mapped[list] = mapped_column(JSON, default=list)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
