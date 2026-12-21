from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Agent, CallSchedule
from ..schemas import ScheduleIn, ScheduleOut
from ..services import telephony
from ..services.call_dispatcher import dispatch_call
from .agents import get_agent_or_404

router = APIRouter(prefix="/api", tags=["calls"])


def to_out(db: Session, s: CallSchedule) -> ScheduleOut:
    out = ScheduleOut.model_validate(s)
    agent = db.get(Agent, s.agent_id)
    out.agent_name = agent.name if agent else ""
    return out


@router.get("/calls", response_model=list[ScheduleOut])
def list_all(db: Session = Depends(get_db)):
    return [to_out(db, s) for s in db.query(CallSchedule).order_by(CallSchedule.scheduled_utc.desc())]


@router.get("/agents/{agent_id}/schedules", response_model=list[ScheduleOut])
def list_schedules(agent_id: int, db: Session = Depends(get_db)):
    get_agent_or_404(db, agent_id)
    rows = db.query(CallSchedule).filter(CallSchedule.agent_id == agent_id).order_by(CallSchedule.scheduled_utc)
    return [to_out(db, s) for s in rows]


@router.post("/agents/{agent_id}/schedules", response_model=ScheduleOut, status_code=201)
def create_schedule(agent_id: int, body: ScheduleIn, db: Session = Depends(get_db)):
    get_agent_or_404(db, agent_id)
    try:
        ZoneInfo(body.timezone)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise HTTPException(400, f"Unknown timezone {body.timezone}") from exc
    local = body.scheduled_local.replace(tzinfo=None)
    utc = telephony.local_to_utc(local, body.timezone)
    if utc < datetime.utcnow():
        raise HTTPException(400, "Scheduled time is in the past")
    issue = telephony.compliance_issue(body.consent, body.timezone, utc)
    if issue:
        raise HTTPException(400, issue)
    sched = CallSchedule(agent_id=agent_id, **body.model_dump(exclude={"scheduled_local"}), scheduled_local=local, scheduled_utc=utc)
    db.add(sched)
    db.commit()
    return to_out(db, sched)


@router.post("/schedules/{schedule_id}/call-now", response_model=ScheduleOut)
def call_now(schedule_id: int, db: Session = Depends(get_db)):
    sched = db.get(CallSchedule, schedule_id)
    if not sched:
        raise HTTPException(404, "Schedule not found")
    if sched.status == "calling":
        raise HTTPException(409, "Call already in progress")
    issue = telephony.compliance_issue(sched.consent, sched.timezone, datetime.utcnow())
    if issue:
        raise HTTPException(400, issue)
    return to_out(db, dispatch_call(db, sched))


@router.post("/schedules/{schedule_id}/cancel", response_model=ScheduleOut)
def cancel(schedule_id: int, db: Session = Depends(get_db)):
    sched = db.get(CallSchedule, schedule_id)
    if not sched:
        raise HTTPException(404, "Schedule not found")
    if sched.status == "scheduled":
        sched.status, sched.status_detail = "cancelled", "Cancelled by user."
        db.commit()
    return to_out(db, sched)


@router.delete("/schedules/{schedule_id}", status_code=204)
def delete(schedule_id: int, db: Session = Depends(get_db)):
    sched = db.get(CallSchedule, schedule_id)
    if not sched:
        raise HTTPException(404, "Schedule not found")
    db.delete(sched)
    db.commit()
