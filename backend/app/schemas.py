from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class AgentIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    company_name: str = Field(min_length=1, max_length=200)
    description: str = ""
    products: str = ""
    pricing: str = ""
    policies: str = ""
    tone: str = "friendly"
    language: str = "en-US"
    greeting: str = ""
    priority: int = Field(1, ge=0, le=2)


class AgentOut(ORM, AgentIn):
    id: int
    created_at: datetime
    document_count: int = 0
    ready_documents: int = 0
    pending_documents: int = 0
    failed_documents: int = 0
    training_status: str = "not_started"
    vectors: int = 0
    schedule_count: int = 0


class DocumentOut(ORM):
    id: int
    agent_id: int
    filename: str
    size_bytes: int
    pages: int
    chunks: int
    status: str
    created_at: datetime


class JobOut(ORM):
    id: int
    agent_id: int
    document_id: int
    status: str
    priority: int
    backend: str
    ranks: int
    threads: int
    size_bytes: int
    pages: int
    queue_length_at_submit: int
    predicted_runtime_s: float
    predicted_wait_s: float
    actual_runtime_s: float | None
    actual_wait_s: float | None
    stage_timings: dict
    error: str
    submitted_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    filename: str = ""
    agent_name: str = ""


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: str = Field(min_length=1, max_length=64)
    channel: str = Field("text", pattern="^(text|voice)$")


class ChatOut(BaseModel):
    reply: str
    sources: list[dict]
    latency_ms: float
    llm: bool


class ScheduleIn(BaseModel):
    contact_name: str = Field(min_length=1, max_length=120)
    phone: str = Field(pattern=r"^\+[1-9]\d{6,14}$", description="E.164 format, e.g. +919876543210")
    timezone: str = "Asia/Kolkata"
    scheduled_local: datetime
    purpose: str = ""
    consent: bool = False


class ScheduleOut(ORM):
    id: int
    agent_id: int
    contact_name: str
    phone: str
    timezone: str
    scheduled_local: datetime
    scheduled_utc: datetime
    purpose: str
    consent: bool
    status: str
    status_detail: str
    twilio_sid: str
    created_at: datetime
    agent_name: str = ""


class MessageOut(ORM):
    id: int
    session_id: str
    channel: str
    role: str
    content: str
    sources: list
    latency_ms: float
    created_at: datetime
