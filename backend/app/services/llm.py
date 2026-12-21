"""Gemini LLM client (REST) with an extractive fallback when no API key is set."""
import logging

import httpx

from ..config import get_settings

log = logging.getLogger(__name__)
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class LLMError(RuntimeError):
    pass


def llm_enabled() -> bool:
    return bool(get_settings().gemini_api_key)


async def generate(system: str, history: list[dict], user: str) -> str:
    s = get_settings()
    contents = [{"role": "model" if m["role"] == "agent" else "user", "parts": [{"text": m["content"]}]} for m in history]
    contents.append({"role": "user", "parts": [{"text": user}]})
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 1024},
    }
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(GEMINI_URL.format(model=s.gemini_model), json=body, headers={"x-goog-api-key": s.gemini_api_key})
    if r.status_code != 200:
        raise LLMError(f"Gemini API error {r.status_code}: {r.text[:300]}")
    data = r.json()
    try:
        parts = data["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts).strip()
    except (KeyError, IndexError) as exc:
        raise LLMError(f"Unexpected Gemini response: {str(data)[:300]}") from exc
