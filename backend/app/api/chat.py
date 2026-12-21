from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Message
from ..schemas import ChatIn, ChatOut, MessageOut
from ..services import agent_brain
from .agents import get_agent_or_404

router = APIRouter(prefix="/api/agents/{agent_id}", tags=["chat"])


def history_for(db: Session, agent_id: int, session_id: str) -> list[dict]:
    rows = (
        db.query(Message)
        .filter(Message.agent_id == agent_id, Message.session_id == session_id)
        .order_by(Message.created_at.desc())
        .limit(10)
        .all()
    )
    return [{"role": m.role, "content": m.content} for m in reversed(rows)]


async def respond(db: Session, agent, session_id: str, text: str, channel: str) -> dict:
    history = history_for(db, agent.id, session_id)
    result = await agent_brain.answer(agent, text, history, channel="phone" if channel == "phone" else channel)
    db.add(Message(agent_id=agent.id, session_id=session_id, channel=channel, role="user", content=text))
    db.add(
        Message(
            agent_id=agent.id, session_id=session_id, channel=channel, role="agent",
            content=result["reply"], sources=result["sources"], latency_ms=result["latency_ms"],
        )
    )
    db.commit()
    return result


@router.post("/chat", response_model=ChatOut)
async def chat(agent_id: int, body: ChatIn, db: Session = Depends(get_db)):
    agent = get_agent_or_404(db, agent_id)
    return await respond(db, agent, body.session_id, body.message, body.channel)


@router.get("/messages", response_model=list[MessageOut])
def messages(agent_id: int, session_id: str | None = None, limit: int = 200, db: Session = Depends(get_db)):
    get_agent_or_404(db, agent_id)
    q = db.query(Message).filter(Message.agent_id == agent_id)
    if session_id:
        q = q.filter(Message.session_id == session_id)
    return q.order_by(Message.created_at.desc()).limit(min(limit, 1000)).all()[::-1]
