"""
Convert Whisper segments to plain text and SubRip (SRT) format.
"""

from __future__ import annotations

from typing import Any


def _fmt_timestamp(seconds: float) -> str:
    """Format *seconds* as ``HH:MM:SS,mmm`` (SRT standard)."""
    seconds = max(0.0, seconds)
    total_ms = int(round(seconds * 1000))
    ms = total_ms % 1000
    total_s = total_ms // 1000
    s = total_s % 60
    total_m = total_s // 60
    m = total_m % 60
    h = total_m // 60
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def segments_to_txt(segments: list[dict[str, Any]]) -> str:
    """Join all segment texts into a single plain-text string."""
    return "\n".join(seg.get("text", "").strip() for seg in segments if seg.get("text", "").strip())


def segments_to_srt(segments: list[dict[str, Any]]) -> str:
    """Render segments as SRT subtitle content."""
    lines: list[str] = []
    for idx, seg in enumerate(segments, start=1):
        text = seg.get("text", "").strip()
        if not text:
            continue
        start = _fmt_timestamp(float(seg.get("start", 0)))
        end = _fmt_timestamp(float(seg.get("end", 0)))
        lines.append(f"{idx}\n{start} --> {end}\n{text}\n")
    return "\n".join(lines)


def render(segments: list[dict[str, Any]], fmt: str) -> str:
    """Dispatch to txt or srt renderer.  *fmt* is ``'txt'`` or ``'srt'``."""
    if fmt == "srt":
        return segments_to_srt(segments)
    return segments_to_txt(segments)
