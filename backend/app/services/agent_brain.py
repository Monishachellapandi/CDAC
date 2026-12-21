"""RAG answer generation shared by text chat, browser voice and phone calls."""
import logging
import re
import time

from ..config import get_settings
from ..models import Agent
from ..rag import embeddings, vector_store
from . import llm

log = logging.getLogger(__name__)


def agent_profile(agent: Agent) -> str:
    parts = [f"Company: {agent.company_name}"]
    for label, value in (("About", agent.description), ("Products & services", agent.products), ("Pricing", agent.pricing), ("Policies", agent.policies)):
        if value and value.strip():
            parts.append(f"{label}: {value.strip()}")
    return "\n".join(parts)


def retrieve(agent_id: int, query: str, k: int | None = None) -> list[dict]:
    k = k or get_settings().top_k
    qv = embeddings.embed([query])
    return vector_store.search(agent_id, qv, k, query)


def build_system_prompt(agent: Agent, contexts: list[dict], channel: str) -> str:
    ctx = "\n\n".join(f"[{i + 1}] ({c['filename']}, p.{c['page']}) {c['text']}" for i, c in enumerate(contexts)) or "(no documents uploaded)"
    style = (
        "You are speaking on a phone/voice call: answer in 1-3 short conversational sentences, no lists, no markdown, no URLs."
        if channel in ("voice", "phone")
        else "Answer concisely in plain text; short bullet points are fine."
    )
    return (
        f"You are {agent.name}, an AI sales agent for {agent.company_name}. Tone: {agent.tone}.\n"
        "Help customers with products, services, pricing and policies and guide them towards a purchase.\n"
        "Use ONLY the company profile and the retrieved knowledge below. If the answer is not there, say you are not sure "
        "and offer to connect them with a human sales representative. Never invent prices or policies.\n"
        f"{style}\n\nCOMPANY PROFILE\n{agent_profile(agent)}\n\nRETRIEVED KNOWLEDGE\n{ctx}"
    )


def fallback_answer(agent: Agent, contexts: list[dict], question: str = "") -> str:
    if not contexts:
        return (
            f"Thanks for reaching out to {agent.company_name}! I don't have details on that yet. "
            "A sales representative will follow up with you."
        )
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", contexts[0]["text"]) if s.strip()]
    q = vector_store.tokenize(question)
    windows = [" ".join(sentences[i : i + 2]) for i in range(max(1, len(sentences) - 1))]
    best = max(windows, key=lambda w: len(q & vector_store.tokenize(w[:500]))) if q else contexts[0]["text"]
    return f"Here is what I found in {agent.company_name}'s information: {best[:500]}"


async def answer(agent: Agent, question: str, history: list[dict], channel: str = "text") -> dict:
    t0 = time.perf_counter()
    contexts = retrieve(agent.id, question)
    used_llm = False
    if llm.llm_enabled():
        try:
            reply = await llm.generate(build_system_prompt(agent, contexts, channel), history[-10:], question)
            used_llm = bool(reply)
        except llm.LLMError as exc:
            log.warning("%s", exc)
            reply = ""
        if not reply:
            reply = fallback_answer(agent, contexts, question)
    else:
        reply = fallback_answer(agent, contexts, question)
    sources = [{"filename": c["filename"], "page": c["page"], "score": round(c["score"], 3), "text": c["text"][:240]} for c in contexts]
    return {"reply": reply, "sources": sources, "latency_ms": round((time.perf_counter() - t0) * 1000, 1), "llm": used_llm}
