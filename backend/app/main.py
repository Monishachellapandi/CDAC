import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .api import agents, calls, chat, dashboard, documents, jobs, lab, voice
from .config import get_settings
from .db import SessionLocal, init_db
from .models import LabRun
from .scheduler.queue import get_scheduler
from .services.call_dispatcher import run_dispatcher

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
settings = get_settings()
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with SessionLocal() as db:
        db.query(LabRun).filter(LabRun.status.in_(["queued", "serial", "hpc"])).update(
            {"status": "failed", "error": "Server restarted during the run"}, synchronize_session=False
        )
        db.commit()
    scheduler = get_scheduler()
    await scheduler.start()
    dispatcher = asyncio.create_task(run_dispatcher())
    yield
    dispatcher.cancel()
    await scheduler.stop()


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)
for r in (agents, documents, jobs, lab, chat, calls, voice, dashboard):
    app.include_router(r.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}


if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        file = (FRONTEND_DIST / path).resolve()
        if path and file.is_relative_to(FRONTEND_DIST.resolve()) and file.is_file():
            return FileResponse(file)
        return FileResponse(FRONTEND_DIST / "index.html")
