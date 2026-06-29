"""
Phase 0 – Measurement framework.

Metrics
-------
* RTF  (Real-Time Factor)  = transcription_wall_time / audio_duration
  Target: RTF < 0.15 with whisper-large-v3-turbo on M4 Pro.
* WER  (Word Error Rate)   via jiwer (already installed).
* P50/P95 latency per segment.

Usage (CLI)
-----------
    python -m backend.asr.benchmark --audio sample.wav --ref "ground truth text"

Usage (Python)
--------------
    from backend.asr.benchmark import measure
    results = measure("sample.wav", ref_text="ground truth text")
    print(results)
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path
from typing import Any


def _audio_duration(audio_path: str | Path) -> float:
    """Return the duration of *audio_path* in seconds using librosa."""
    import librosa  # type: ignore

    duration: float = librosa.get_duration(path=str(audio_path))
    return duration


def measure(
    audio_path: str | Path,
    ref_text: str = "",
    model_name: str | None = None,
    verbose: bool = True,
) -> dict[str, Any]:
    """
    Transcribe *audio_path* and compute RTF + WER against *ref_text*.

    Parameters
    ----------
    audio_path:
        Path to the audio file to benchmark.
    ref_text:
        Ground-truth transcript for WER computation.  Pass an empty string to
        skip WER (useful when you only care about RTF).
    model_name:
        Override the model.  Defaults to ``config.MODEL_NAME``.
    verbose:
        Print a summary table to stdout.

    Returns
    -------
    dict with keys:
        ``audio_duration_s``, ``wall_time_s``, ``rtf``,
        ``wer`` (float | None), ``text`` (str).
    """
    from backend.asr.engine import transcribe
    from backend.config import MODEL_NAME as DEFAULT_MODEL

    model_name = model_name or DEFAULT_MODEL
    audio_path = Path(audio_path)

    audio_duration = _audio_duration(audio_path)

    t0 = time.perf_counter()
    result = transcribe(str(audio_path), model_name=model_name)
    wall_time = time.perf_counter() - t0

    rtf = wall_time / max(audio_duration, 1e-6)
    hyp_text: str = result["text"]

    wer_value: float | None = None
    if ref_text.strip():
        import jiwer  # type: ignore

        wer_value = jiwer.wer(ref_text, hyp_text)

    report = {
        "audio_duration_s": round(audio_duration, 3),
        "wall_time_s": round(wall_time, 3),
        "rtf": round(rtf, 4),
        "wer": round(wer_value, 4) if wer_value is not None else None,
        "text": hyp_text,
    }

    if verbose:
        print("\n── Benchmark Results ─────────────────────────────")
        print(f"  Model          : {model_name}")
        print(f"  Audio duration : {audio_duration:.1f}s")
        print(f"  Wall time      : {wall_time:.2f}s")
        print(f"  RTF            : {rtf:.4f}  (target < 0.15)")
        if wer_value is not None:
            print(f"  WER            : {wer_value:.4f}")
        print("──────────────────────────────────────────────────\n")

    return report


def _cli() -> None:
    parser = argparse.ArgumentParser(description="Lyra ASR benchmark")
    parser.add_argument("--audio", required=True, help="Path to audio file")
    parser.add_argument("--ref", default="", help="Reference transcript for WER")
    parser.add_argument("--model", default=None, help="Override MODEL_NAME")
    args = parser.parse_args()
    measure(args.audio, ref_text=args.ref, model_name=args.model)


if __name__ == "__main__":
    _cli()
