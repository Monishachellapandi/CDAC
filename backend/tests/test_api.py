import time
from datetime import datetime, timedelta

import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def make_pdf(path, pages=3):
    doc = pymupdf.open()
    for i in range(pages):
        doc.new_page().insert_text((50, 72), f"Page {i + 1}. The Pro plan costs 35 dollars per user per month. Refunds within 30 days.")
    doc.save(path)


def wait_ready(client, agent_id, timeout=180):
    end = time.time() + timeout
    while time.time() < end:
        docs = client.get(f"/api/agents/{agent_id}/documents").json()
        if docs and all(d["status"] in ("ready", "failed") for d in docs):
            return docs
        time.sleep(1)
    raise AssertionError("documents not processed in time")


def test_end_to_end(client, tmp_path):
    r = client.post("/api/agents", json={"name": "Ava", "company_name": "Acme", "pricing": "Pro: $35/user/month"})
    assert r.status_code == 201
    agent_id = r.json()["id"]

    pdf = tmp_path / "kb.pdf"
    make_pdf(pdf)
    with open(pdf, "rb") as f:
        r = client.post(f"/api/agents/{agent_id}/documents", files=[("files", ("kb.pdf", f, "application/pdf"))])
    assert r.status_code == 201, r.text

    docs = wait_ready(client, agent_id)
    assert docs[0]["status"] == "ready" and docs[0]["chunks"] > 0

    jobs = client.get("/api/jobs").json()
    assert jobs[0]["status"] == "completed" and jobs[0]["actual_runtime_s"] > 0

    r = client.post(f"/api/agents/{agent_id}/chat", json={"message": "How much is the Pro plan?", "session_id": "s1"})
    assert r.status_code == 200
    body = r.json()
    assert body["sources"] and "35" in body["sources"][0]["text"]

    assert client.get("/api/dashboard").json()["counts"]["agents"] >= 1
    assert client.get("/api/scheduler").json()["total_cores"] >= 1


def test_unsupported_upload_rejected(client):
    agent_id = client.post("/api/agents", json={"name": "B", "company_name": "C"}).json()["id"]
    r = client.post(f"/api/agents/{agent_id}/documents", files=[("files", ("x.exe", b"bin", "application/octet-stream"))])
    assert r.status_code == 400


def test_schedule_requires_consent_and_calling_hours(client):
    agent_id = client.post("/api/agents", json={"name": "B", "company_name": "C"}).json()["id"]
    tomorrow = (datetime.utcnow() + timedelta(days=1)).replace(hour=11, minute=0, second=0, microsecond=0)
    base = {"contact_name": "Ravi", "phone": "+919876543210", "timezone": "Asia/Kolkata", "scheduled_local": tomorrow.isoformat()}

    r = client.post(f"/api/agents/{agent_id}/schedules", json=base)
    assert r.status_code == 400 and "consent" in r.json()["detail"].lower()

    r = client.post(f"/api/agents/{agent_id}/schedules", json={**base, "consent": True, "scheduled_local": tomorrow.replace(hour=23).isoformat()})
    assert r.status_code == 400 and "calling hours" in r.json()["detail"]

    r = client.post(f"/api/agents/{agent_id}/schedules", json={**base, "consent": True})
    assert r.status_code == 201
    sched = r.json()
    assert sched["scheduled_utc"].startswith(tomorrow.strftime("%Y-%m-%d"))

    r = client.post(f"/api/schedules/{sched['id']}/call-now")
    if r.status_code == 400:
        assert "calling hours" in r.json()["detail"]
        assert client.get(f"/api/agents/{agent_id}/schedules").json()[0]["status"] == "scheduled"
    else:
        assert r.json()["status"] == "failed"


def test_rejected_batch_indexes_nothing(client):
    agent_id = client.post("/api/agents", json={"name": "B", "company_name": "C"}).json()["id"]
    files = [("files", ("ok.txt", b"Plans start at 10 USD.", "text/plain")), ("files", ("bad.exe", b"bin", "application/octet-stream"))]
    assert client.post(f"/api/agents/{agent_id}/documents", files=files).status_code == 400
    assert client.get(f"/api/agents/{agent_id}/documents").json() == []
