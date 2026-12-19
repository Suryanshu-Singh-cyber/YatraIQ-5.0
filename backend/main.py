"""YatraIQ 5.0 FastAPI Application Entrypoint."""
from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.routes import router
from backend.config import settings
from backend.domain.engine import evaluate_journey
from backend.storage.db import db

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.seed_demos_if_empty()
    # Ensure initial assessments & alerts exist for demo journeys
    for j in db.list_journeys():
        if not db.get_decision_history(j.id, limit=1):
            res = evaluate_journey(j, db.get_observations(j.id))
            db.record_decision(j.id, j.revision, res)
            db.save_alerts(res.get("alerts", []))
    yield


app = FastAPI(
    title="YatraIQ 5.0 API",
    description=(
        "Global Agentic Travel Intelligence, Tourism and Journey Recovery Platform. "
        "Powered by one canonical decision engine with explicit data-mode provenance."
    ),
    version="5.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

_RATE_LIMIT_PATHS = ("/api/ai/", "/api/voice/", "/api/trip/compare")
_RATE_LIMIT_MAX = 30
_RATE_LIMIT_WINDOW_SECONDS = 600
_rate_hits: dict[str, deque[float]] = defaultdict(deque)


@app.middleware("http")
async def public_demo_rate_limit(request: Request, call_next):
    """In public demo mode, cap paid AI/voice calls per client IP to protect quota."""
    path = request.url.path
    if settings.public_demo_mode and request.method != "OPTIONS" and any(path.startswith(p) for p in _RATE_LIMIT_PATHS):
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        client_ip = forwarded or (request.client.host if request.client else "unknown")
        now = time.time()
        hits = _rate_hits[client_ip]
        while hits and now - hits[0] > _RATE_LIMIT_WINDOW_SECONDS:
            hits.popleft()
        if len(hits) >= _RATE_LIMIT_MAX:
            return JSONResponse(
                status_code=429,
                content={"detail": "Public demo AI/voice limit reached. Please try again in a few minutes."},
            )
        hits.append(now)
    return await call_next(request)

app.include_router(router)


@app.get("/")
def root() -> dict[str, str]:
    return {
        "name": "YatraIQ 5.0",
        "tagline": "Every journey. Every connection. One intelligent travel companion.",
        "docs": "/docs",
        "health": "/api/health",
    }
