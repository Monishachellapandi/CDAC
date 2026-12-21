"""Twilio voice webhooks: TwiML for AI phone conversations (outbound and inbound)."""
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session
from twilio.request_validator import RequestValidator
from twilio.twiml.voice_response import Gather, VoiceResponse

from ..config import get_settings
from ..db import get_db
from ..models import Agent, CallSchedule
from .chat import respond

router = APIRouter(prefix="/api/voice", tags=["voice"])
GOODBYES = ("bye", "goodbye", "not interested", "stop calling", "that's all", "no thanks")


async def validated_form(request: Request) -> dict:
    form = dict(await request.form())
    s = get_settings()
    if s.twilio_validate_signature:
        if not s.twilio_auth_token:
            raise HTTPException(403, "Twilio auth token is not configured")
        url = s.public_base_url.rstrip("/") + request.url.path
        if request.url.query:
            url += "?" + request.url.query
        if not RequestValidator(s.twilio_auth_token).validate(url, form, request.headers.get("X-Twilio-Signature", "")):
            raise HTTPException(403, "Invalid Twilio signature")
    return form


def twiml(resp: VoiceResponse) -> Response:
    return Response(content=str(resp), media_type="application/xml")


def gather(resp: VoiceResponse, agent: Agent, action: str, prompt: str):
    g = Gather(input="speech", action=action, method="POST", speech_timeout="auto", language=agent.language)
    g.say(prompt, language=agent.language)
    resp.append(g)
    resp.say("I didn't catch that. Thank you for your time, goodbye!", language=agent.language)
    resp.hangup()


@router.post("/outbound/{schedule_id}")
async def outbound(schedule_id: int, request: Request, db: Session = Depends(get_db)):
    await validated_form(request)
    sched = db.get(CallSchedule, schedule_id)
    if not sched:
        raise HTTPException(404)
    agent = db.get(Agent, sched.agent_id)
    intro = f"Hello {sched.contact_name}, this is {agent.name}, an AI assistant calling from {agent.company_name}."
    if sched.purpose:
        intro += f" I'm calling about {sched.purpose}."
    intro += " How can I help you today?"
    resp = VoiceResponse()
    gather(resp, agent, f"/api/voice/respond/{agent.id}?session=call-{schedule_id}", intro)
    return twiml(resp)


@router.post("/inbound/{agent_id}")
async def inbound(agent_id: int, request: Request, db: Session = Depends(get_db)):
    form = await validated_form(request)
    agent = db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(404)
    resp = VoiceResponse()
    gather(resp, agent, f"/api/voice/respond/{agent.id}?session=in-{form.get('CallSid', 'unknown')}", agent.greeting)
    return twiml(resp)


@router.post("/respond/{agent_id}")
async def respond_speech(agent_id: int, session: str, request: Request, db: Session = Depends(get_db)):
    form = await validated_form(request)
    agent = db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(404)
    speech = (form.get("SpeechResult") or "").strip()
    resp = VoiceResponse()
    if not speech or any(g in speech.lower() for g in GOODBYES):
        resp.say(f"Thank you for talking with {agent.company_name}. Have a great day!", language=agent.language)
        resp.hangup()
        return twiml(resp)
    result = await respond(db, agent, session[:64], speech, "phone")
    gather(resp, agent, f"/api/voice/respond/{agent.id}?session={session}", result["reply"] + " Anything else I can help with?")
    return twiml(resp)


@router.post("/status/{schedule_id}")
async def status_callback(schedule_id: int, request: Request, db: Session = Depends(get_db)):
    form = await validated_form(request)
    sched = db.get(CallSchedule, schedule_id)
    if sched:
        status = form.get("CallStatus", "")
        if status == "completed":
            sched.status = "completed"
        elif status in ("busy", "failed", "no-answer", "canceled"):
            sched.status = "failed"
        sched.status_detail = f"Twilio status: {status}"
        db.commit()
    return Response(status_code=204)
