"""YatraIQ 5.0 FastAPI Application Entrypoint."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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
    allow_origins=settings.cors_origins + ["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/")
def root() -> dict[str, str]:
    return {
        "name": "YatraIQ 5.0",
        "tagline": "Every journey. Every connection. One intelligent travel companion.",
        "docs": "/docs",
        "health": "/api/health",
    }
