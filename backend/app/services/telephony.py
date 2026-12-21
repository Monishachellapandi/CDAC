"""Twilio outbound calling with calling-hours and consent checks."""
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from ..config import get_settings

log = logging.getLogger(__name__)


def local_to_utc(local: datetime, tz: str) -> datetime:
    return local.replace(tzinfo=ZoneInfo(tz)).astimezone(ZoneInfo("UTC")).replace(tzinfo=None)


def compliance_issue(consent: bool, tz: str, when_utc: datetime) -> str | None:
    """Return a reason the call may not be placed, or None if allowed."""
    s = get_settings()
    if not consent:
        return "Customer consent has not been recorded."
    local = when_utc.replace(tzinfo=ZoneInfo("UTC")).astimezone(ZoneInfo(tz))
    if not (s.call_window_start_hour <= local.hour < s.call_window_end_hour):
        return (
            f"Outside permitted calling hours ({s.call_window_start_hour}:00-{s.call_window_end_hour}:00 "
            f"{tz}); local time would be {local:%H:%M}."
        )
    return None


def place_call(to: str, schedule_id: int) -> str:
    s = get_settings()
    if not s.twilio_enabled:
        raise RuntimeError("Twilio is not configured (TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN / TWILIO_FROM_NUMBER).")
    if not s.public_base_url:
        raise RuntimeError("PUBLIC_BASE_URL is not set; Twilio needs a public URL to fetch call instructions.")
    from twilio.rest import Client

    base = s.public_base_url.rstrip("/")
    client = Client(s.twilio_account_sid, s.twilio_auth_token)
    call = client.calls.create(
        to=to,
        from_=s.twilio_from_number,
        url=f"{base}/api/voice/outbound/{schedule_id}",
        status_callback=f"{base}/api/voice/status/{schedule_id}",
        status_callback_event=["initiated", "ringing", "answered", "completed"],
    )
    return call.sid
