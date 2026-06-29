"""
ASR inference wrapper using mlx-whisper.

Key design choices
------------------
* Model is loaded once and cached at module level to avoid repeated disk/HF
  downloads across requests.
* Progress is derived by monkey-patching ``mlx_whisper.transcribe.tqdm.tqdm``
  inside the transcribe call.  mlx-whisper's internal loop calls
  ``pbar.update(delta_frames)`` after each Whisper segment decode; we
  intercept those calls to compute ``(accumulated / total) * 100`` and invoke
  the caller's ``on_progress`` callback.  The original tqdm class is restored
  in a ``finally`` block so other callers are unaffected.
* ``transcribe()`` is a plain synchronous function – FastAPI runs it in a
  thread-pool executor when invoked via BackgroundTasks, which is exactly what
  we want for a blocking Metal/MLX computation.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any, Callable

import importlib

import mlx_whisper

# mlx_whisper/__init__.py does `from .transcribe import transcribe`, which
# overwrites the `mlx_whisper.transcribe` *attribute* with the function.
# `import mlx_whisper.transcribe as x` is equivalent to attribute access, so
# it would also give us the function.  importlib.import_module always returns
# the actual module object from sys.modules, bypassing the attribute shadow.
_transcribe_mod = importlib.import_module("mlx_whisper.transcribe")

from backend.config import MODEL_NAME

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# Model cache
# ──────────────────────────────────────────────────────────────────────────────

_model_lock = threading.Lock()
_model_cache: dict[str, Any] = {}


def load_model(model_name: str = MODEL_NAME) -> Any:
    """Return a cached mlx-whisper model, downloading on first call."""
    with _model_lock:
        if model_name not in _model_cache:
            logger.info("Loading model %s …", model_name)
            import mlx_whisper.load_models as _load

            _model_cache[model_name] = _load.load_model(model_name)
            logger.info("Model %s loaded.", model_name)
        return _model_cache[model_name]


# ──────────────────────────────────────────────────────────────────────────────
# tqdm monkey-patch helpers
# ──────────────────────────────────────────────────────────────────────────────

class _ProgressTqdm:
    """Drop-in tqdm replacement that calls on_progress after each segment."""

    def __init__(
        self,
        *args: Any,
        total: int | None = None,
        on_progress: Callable[[int], None] | None = None,
        **kwargs: Any,
    ) -> None:
        self._total = total or 1
        self._n = 0
        self._on_progress = on_progress

    def update(self, n: int = 1) -> None:
        self._n = min(self._n + n, self._total)
        pct = int(self._n / self._total * 100)
        if self._on_progress is not None:
            try:
                self._on_progress(pct)
            except Exception:
                pass

    def __enter__(self) -> "_ProgressTqdm":
        return self

    def __exit__(self, *_: Any) -> None:
        pass

    # mlx_whisper sometimes accesses pbar.n directly
    @property
    def n(self) -> int:
        return self._n


class _TqdmModule:
    """Wraps the real tqdm module but replaces tqdm.tqdm with _ProgressTqdm."""

    def __init__(self, real_tqdm_module: Any, on_progress: Callable[[int], None]) -> None:
        self._real = real_tqdm_module
        self._on_progress = on_progress

    def tqdm(self, *args: Any, **kwargs: Any) -> _ProgressTqdm:
        kwargs.pop("unit", None)
        kwargs.pop("disable", None)
        return _ProgressTqdm(*args, on_progress=self._on_progress, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._real, name)


# ──────────────────────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────────────────────

def transcribe(
    audio_path: str | Path,
    *,
    model_name: str = MODEL_NAME,
    on_progress: Callable[[int], None] | None = None,
    language: str | None = None,
    word_timestamps: bool = False,
) -> dict[str, Any]:
    """
    Transcribe *audio_path* using mlx-whisper.

    Parameters
    ----------
    audio_path:
        Path to the audio file (any format supported by librosa/ffmpeg).
    model_name:
        HuggingFace repo or local directory for the MLX-converted Whisper
        weights.  Defaults to ``config.MODEL_NAME``.
    on_progress:
        Callable receiving a single int (0-100).  Called from the *current*
        thread after each decoded segment.  If you need cross-thread delivery,
        wrap with ``loop.call_soon_threadsafe`` before passing here.
    language:
        ISO-639-1 language code, e.g. ``"zh"`` or ``"en"``.  ``None`` means
        auto-detect.
    word_timestamps:
        Whether to request word-level timestamps from Whisper.

    Returns
    -------
    dict with keys ``"text"`` (str) and ``"segments"`` (list[dict]).
    """
    import tqdm as _tqdm_pkg

    audio_path = str(audio_path)
    logger.info("Transcribing %s with model %s", audio_path, model_name)

    # Pre-warm model so the first progress tick is meaningful, not model-load time.
    # load_model() logs "Loading …" and "loaded." so the user can see progress.
    logger.info("Loading model into GPU memory (may take 30-90s on first call) …")
    load_model(model_name)
    logger.info("Model ready – starting audio decode …")

    real_tqdm = _transcribe_mod.tqdm  # the module object used inside transcribe.py

    if on_progress is not None:
        patched = _TqdmModule(real_tqdm, on_progress)
    else:
        patched = real_tqdm  # no-op: leave as-is

    try:
        _transcribe_mod.tqdm = patched  # type: ignore[attr-defined]
        result: dict[str, Any] = mlx_whisper.transcribe(
            audio_path,
            path_or_hf_repo=model_name,
            verbose=False,
            language=language,
            word_timestamps=word_timestamps,
        )
    finally:
        _transcribe_mod.tqdm = real_tqdm  # always restore

    logger.info("Transcription complete for %s", audio_path)
    return {
        "text": result.get("text", ""),
        "segments": _sanitize_segments(result.get("segments", [])),
    }


def _sanitize_segments(segments: list[Any]) -> list[dict[str, Any]]:
    """
    Convert segments to plain JSON-serialisable Python dicts.

    mlx_whisper may embed MLX or numpy arrays in the ``tokens`` field.
    We drop ``tokens`` (not needed by the API) and coerce any remaining
    non-primitive values to Python scalars so json.dumps never fails.
    """
    clean = []
    for seg in segments:
        entry: dict[str, Any] = {}
        for k, v in seg.items():
            if k == "tokens":
                continue  # not needed downstream
            entry[k] = _to_python(v)
        clean.append(entry)
    return clean


def _to_python(v: Any) -> Any:
    """Recursively convert MLX/numpy arrays and exotic types to Python primitives."""
    try:
        import mlx.core as mx  # type: ignore
        if isinstance(v, mx.array):
            return v.tolist()
    except ImportError:
        pass
    try:
        import numpy as np
        if isinstance(v, np.ndarray):
            return v.tolist()
        if isinstance(v, (np.integer, np.floating)):
            return v.item()
    except ImportError:
        pass
    if isinstance(v, dict):
        return {kk: _to_python(vv) for kk, vv in v.items()}
    if isinstance(v, (list, tuple)):
        return [_to_python(x) for x in v]
    return v
