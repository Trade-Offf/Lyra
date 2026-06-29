"""
Lyra ASR – FastAPI application entry-point.

Start with:
    uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import asyncio
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.progress import ws_router
from backend.api.routes import router
from backend.config import AUDIO_DIR, CORS_ORIGINS, EXPORTS_DIR
from backend.task_manager import registry

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s – %(message)s",
)

app = FastAPI(
    title="Lyra ASR API",
    version="0.1.0",
    description="MLX-Whisper transcription backend (Phase 0 baseline)",
)

# ──────────────────────────────────────────────────────────────────────────────
# CORS
# ──────────────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ──────────────────────────────────────────────────────────────────────────────
# Routes
# ──────────────────────────────────────────────────────────────────────────────
app.include_router(router)
app.include_router(ws_router)


# ──────────────────────────────────────────────────────────────────────────────
# Lifespan events
# ──────────────────────────────────────────────────────────────────────────────
@app.on_event("startup")
async def startup() -> None:
    # Ensure storage directories exist
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # Give the TaskRegistry a reference to the running event loop so that
    # background threads can push progress events via call_soon_threadsafe.
    registry.loop = asyncio.get_running_loop()


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}
