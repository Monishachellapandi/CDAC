from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Agent, Document
from ..rag import vector_store
from ..schemas import AgentIn, AgentOut

router = APIRouter(prefix="/api/agents", tags=["agents"])


def to_out(agent: Agent) -> AgentOut:
    out = AgentOut.model_validate(agent)
    out.document_count = len(agent.documents)
    out.ready_documents = sum(d.status == "ready" for d in agent.documents)
    out.pending_documents = sum(d.status in ("queued", "processing") for d in agent.documents)
    out.failed_documents = sum(d.status == "failed" for d in agent.documents)
    if out.pending_documents:
        out.training_status = "training"
    elif out.failed_documents:
        out.training_status = "attention"
    elif out.ready_documents:
        out.training_status = "ready"
    out.vectors = vector_store.stats(agent.id)["vectors"]
    out.schedule_count = len(agent.schedules)
    return out


def get_agent_or_404(db: Session, agent_id: int) -> Agent:
    agent = db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(404, "Agent not found")
    return agent


@router.get("", response_model=list[AgentOut])
def list_agents(db: Session = Depends(get_db)):
    return [to_out(a) for a in db.query(Agent).order_by(Agent.created_at.desc())]


@router.post("", response_model=AgentOut, status_code=201)
def create_agent(body: AgentIn, db: Session = Depends(get_db)):
    agent = Agent(**body.model_dump())
    if not agent.greeting:
        agent.greeting = f"Hi! I'm {agent.name} from {agent.company_name}. How can I help you today?"
    db.add(agent)
    db.commit()
    return to_out(agent)


@router.get("/{agent_id}", response_model=AgentOut)
def get_agent(agent_id: int, db: Session = Depends(get_db)):
    return to_out(get_agent_or_404(db, agent_id))


@router.put("/{agent_id}", response_model=AgentOut)
def update_agent(agent_id: int, body: AgentIn, db: Session = Depends(get_db)):
    agent = get_agent_or_404(db, agent_id)
    for k, v in body.model_dump().items():
        setattr(agent, k, v)
    db.commit()
    return to_out(agent)


@router.delete("/{agent_id}", status_code=204)
def delete_agent(agent_id: int, db: Session = Depends(get_db)):
    agent = get_agent_or_404(db, agent_id)
    if any(d.status in ("queued", "processing") for d in agent.documents):
        raise HTTPException(409, "Documents are still being processed")
    for d in agent.documents:
        try:
            from pathlib import Path

            Path(d.path).unlink(missing_ok=True)
        except OSError:
            pass
    db.query(Document).filter(Document.agent_id == agent_id).delete()
    from ..models import Job, Message

    db.query(Job).filter(Job.agent_id == agent_id).delete()
    db.query(Message).filter(Message.agent_id == agent_id).delete()
    db.delete(agent)
    db.commit()
    vector_store.delete_agent(agent_id)
