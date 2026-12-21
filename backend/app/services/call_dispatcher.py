"""Background loop that places scheduled outbound calls when they are due."""
import asyncio
import logging
from datetime import datetime

from ..config import get_settings
from ..db import SessionLocal
from ..models import CallSchedule
from . import telephony

log = logging.getLogger(__name__)


def dispatch_call(db, sched: CallSchedule) -> CallSchedule:
    issue = telephony.compliance_issue(sched.consent, sched.timezone, datetime.utcnow())
    if issue:
        sched.status, sched.status_detail = "blocked", issue
    else:
        try:
            sched.twilio_sid = telephony.place_call(sched.phone, sched.id)
            sched.status, sched.status_detail = "calling", "Call initiated via Twilio."
        except Exception as exc:  # noqa: BLE001
            sched.status, sched.status_detail = "failed", str(exc)[:500]
    db.commit()
    return sched


async def run_dispatcher():
    interval = get_settings().call_poll_seconds
    while True:
        try:
            with SessionLocal() as db:
                due = db.query(CallSchedule.id).filter(CallSchedule.status == "scheduled", CallSchedule.scheduled_utc <= datetime.utcnow()).all()
                for (sched_id,) in due:
                    sched = (
                        db.query(CallSchedule)
                        .filter(CallSchedule.id == sched_id, CallSchedule.status == "scheduled", CallSchedule.scheduled_utc <= datetime.utcnow())
                        .populate_existing()
                        .first()
                    )
                    if sched:
                        await asyncio.to_thread(dispatch_call, db, sched)
        except Exception:  # noqa: BLE001
            log.exception("call dispatcher failed")
        await asyncio.sleep(interval)
