"""
HTTP routes:
  POST /upload            – receive audio file, save to storage/audio/
  POST /transcribe/{file_id} – start async transcription, return task_id (202)
  GET  /download/{task_id}   – export result as txt or srt
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, UploadFile
from fastapi.responses import PlainTextResponse, Response

from backend.config import ALLOWED_AUDIO_EXTENSIONS, AUDIO_DIR, EXPORTS_DIR, MODEL_NAME
from backend.task_manager import TaskStatus, registry
from backend.utils.formats import render

logger = logging.getLogger(__name__)

router = APIRouter()


# ──────────────────────────────────────────────────────────────────────────────
# POST /upload
# ──────────────────────────────────────────────────────────────────────────────


@router.post("/upload")
async def upload(file: UploadFile) -> dict:
    """
    Accept a multipart audio upload and persist it to ``storage/audio/``.

    Returns ``{"file_id": "<uuid>", "filename": "<original name>"}``
    """
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file extension '{suffix}'. Allowed: {sorted(ALLOWED_AUDIO_EXTENSIONS)}",
        )

    file_id = str(uuid.uuid4())
    dest = AUDIO_DIR / f"{file_id}{suffix}"

    contents = await file.read()
    dest.write_bytes(contents)
    logger.info("Uploaded %s → %s (%d bytes)", file.filename, dest, len(contents))

    return {"file_id": file_id, "filename": file.filename}


# ──────────────────────────────────────────────────────────────────────────────
# POST /transcribe/{file_id}
# ──────────────────────────────────────────────────────────────────────────────


def _run_transcription(task_id: str) -> None:
    """
    Synchronous transcription worker – executed in FastAPI's thread-pool.

    Progress updates are pushed to the task's asyncio.Queue via
    ``registry.set_progress`` which uses ``loop.call_soon_threadsafe``.
    """
    from backend.asr.engine import transcribe

    task = registry.get(task_id)
    if task is None:
        return

    registry.set_running(task_id)

    def on_progress(pct: int) -> None:
        registry.set_progress(task_id, pct)

    try:
        audio_path = AUDIO_DIR / _find_audio(task.file_id)
        result = transcribe(str(audio_path), on_progress=on_progress)
        registry.set_result(task_id, result["text"], result["segments"])
    except Exception as exc:
        logger.exception("Transcription failed for task %s", task_id)
        registry.set_error(task_id, str(exc))


def _find_audio(file_id: str) -> str:
    """Return the filename (with extension) matching *file_id* inside AUDIO_DIR."""
    matches = list(AUDIO_DIR.glob(f"{file_id}.*"))
    if not matches:
        raise FileNotFoundError(f"Audio file for file_id={file_id} not found in {AUDIO_DIR}")
    return matches[0].name


@router.post("/transcribe/{file_id}", status_code=202)
async def transcribe_file(file_id: str, background_tasks: BackgroundTasks) -> dict:
    """
    Kick off an async transcription for *file_id*.

    Returns immediately with ``{"task_id": "<uuid>", "status": "queued"}`` (HTTP 202).
    Monitor progress via ``WS /progress/{task_id}``.
    """
    # Verify the file exists
    matches = list(AUDIO_DIR.glob(f"{file_id}.*"))
    if not matches:
        raise HTTPException(status_code=404, detail=f"file_id={file_id!r} not found")

    task = registry.create(file_id)
    background_tasks.add_task(_run_transcription, task.task_id)

    return {"task_id": task.task_id, "status": task.status}


# ──────────────────────────────────────────────────────────────────────────────
# GET /download/{task_id}
# ──────────────────────────────────────────────────────────────────────────────


@router.get("/download/{task_id}")
async def download(
    task_id: str,
    format: Annotated[str, Query(pattern="^(txt|srt)$")] = "txt",
) -> Response:
    """
    Export the transcription result as plain text or SRT subtitles.

    Returns 409 if the task is not yet complete, 404 if unknown.
    """
    task = registry.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail=f"task_id={task_id!r} not found")
    if task.status != TaskStatus.DONE:
        raise HTTPException(
            status_code=409,
            detail=f"Task is not complete yet (status={task.status}). Retry after done.",
        )

    content = render(task.segments, format)
    media_type = "text/plain; charset=utf-8"
    filename = f"transcript_{task_id[:8]}.{format}"

    # Cache to exports directory
    export_path = EXPORTS_DIR / filename
    export_path.write_text(content, encoding="utf-8")

    return PlainTextResponse(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
