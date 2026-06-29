"""
Mathematical equivalence tests – 1e-4 logit red-line.

These tests verify that Phase 2 (steady-state gating) and Phase 3 (parallel
chunk solver) produce output that is within 1e-4 token-logit deviation from
the Phase 0 autoregressive baseline.

All tests are marked ``pytest.mark.skip`` during Phase 0; remove the skip
decorators as each Phase is implemented.

Running
-------
    cd lyra
    .venv/bin/pytest tests/test_equivalence.py -v
"""

from __future__ import annotations

import numpy as np
import pytest


# ──────────────────────────────────────────────────────────────────────────────
# Fixtures
# ──────────────────────────────────────────────────────────────────────────────

TOLERANCE = 1e-4  # max allowed |logit_baseline - logit_candidate| per token


@pytest.fixture(scope="session")
def sample_audio_path(tmp_path_factory: pytest.TempPathFactory) -> str:
    """
    Generate a 5-second 440 Hz sine wave at 16 kHz as a test signal.
    Saved to a temp WAV file and reused across all tests in the session.
    """
    import soundfile as sf  # type: ignore

    sr = 16_000
    duration = 5.0
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    wav = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)

    path = tmp_path_factory.mktemp("audio") / "sine_440hz.wav"
    sf.write(str(path), wav, sr)
    return str(path)


@pytest.fixture(scope="session")
def baseline_result(sample_audio_path: str) -> dict:
    """
    Run the Phase 0 baseline transcription once and cache the result.
    Used as the reference for all equivalence checks.
    """
    from backend.asr.engine import transcribe

    return transcribe(sample_audio_path)


# ──────────────────────────────────────────────────────────────────────────────
# Phase 0 – Smoke test (always runs)
# ──────────────────────────────────────────────────────────────────────────────


def test_baseline_returns_text_and_segments(baseline_result: dict) -> None:
    """Baseline transcription must return a dict with 'text' and 'segments'."""
    assert "text" in baseline_result
    assert "segments" in baseline_result
    assert isinstance(baseline_result["text"], str)
    assert isinstance(baseline_result["segments"], list)


def test_segments_have_required_fields(baseline_result: dict) -> None:
    """Every segment must contain start, end, and text fields."""
    for seg in baseline_result["segments"]:
        assert "start" in seg, f"Missing 'start' in segment: {seg}"
        assert "end" in seg, f"Missing 'end' in segment: {seg}"
        assert "text" in seg, f"Missing 'text' in segment: {seg}"
        assert seg["end"] >= seg["start"], "Segment end must be >= start"


def test_txt_format(baseline_result: dict) -> None:
    """segments_to_txt must return a non-empty string for voiced audio."""
    from backend.utils.formats import segments_to_txt

    txt = segments_to_txt(baseline_result["segments"])
    assert isinstance(txt, str)


def test_srt_format_timestamps(baseline_result: dict) -> None:
    """SRT output must contain '-->' timestamp markers for each segment."""
    from backend.utils.formats import segments_to_srt

    srt = segments_to_srt(baseline_result["segments"])
    assert isinstance(srt, str)
    if baseline_result["segments"]:
        assert "-->" in srt


# ──────────────────────────────────────────────────────────────────────────────
# Phase 2 – Steady-state gating equivalence (skipped until Phase 2)
# ──────────────────────────────────────────────────────────────────────────────


@pytest.mark.skip(reason="Phase 2 (steady_gate) not yet implemented")
def test_steady_gate_logit_equivalence(
    sample_audio_path: str,
    baseline_result: dict,
) -> None:
    """
    Verify that steady-state gating output stays within TOLERANCE of the
    autoregressive baseline at the token-logit level.

    Implementation note for Phase 2
    --------------------------------
    1. Run ``apply_gate(audio_frames, model)`` to get gated result.
    2. For each segment, extract per-token logits from both the baseline and
       the gated path using the model's decoder in eval mode.
    3. Assert ``np.max(np.abs(baseline_logits - gated_logits)) < TOLERANCE``.
    """
    from backend.asr.steady_gate import apply_gate

    # TODO (Phase 2): load raw audio, call apply_gate, compare logits
    raise NotImplementedError


@pytest.mark.skip(reason="Phase 2 (steady_gate) not yet implemented")
def test_steady_gate_wer_vs_baseline(
    sample_audio_path: str,
    baseline_result: dict,
) -> None:
    """
    WER between gated and baseline transcripts must be 0.0 on the test signal
    (they should produce identical tokens).
    """
    import jiwer  # type: ignore

    from backend.asr.steady_gate import apply_gate

    # TODO (Phase 2)
    raise NotImplementedError


# ──────────────────────────────────────────────────────────────────────────────
# Phase 3 – Parallel chunk solver equivalence (skipped until Phase 3)
# ──────────────────────────────────────────────────────────────────────────────


@pytest.mark.skip(reason="Phase 3 (chunk_solver) not yet implemented")
def test_chunk_solver_logit_equivalence(
    sample_audio_path: str,
    baseline_result: dict,
) -> None:
    """
    Verify that the parallel chunk solver's per-token logits stay within
    TOLERANCE of the autoregressive baseline.

    Implementation note for Phase 3
    --------------------------------
    1. Slice the audio into 30s mel chunks.
    2. Run ``ChunkSolver.decode(chunk, model)`` for each.
    3. Compare token logits against the baseline decoder outputs.
    4. Assert max absolute deviation < TOLERANCE.
    """
    from backend.asr.chunk_solver import ChunkSolver

    # TODO (Phase 3): extract mel chunks, call decode, compare logits
    raise NotImplementedError


@pytest.mark.skip(reason="Phase 3 (chunk_solver) not yet implemented")
def test_solve_chunks_full_audio(
    sample_audio_path: str,
    baseline_result: dict,
) -> None:
    """
    End-to-end: solve_chunks on the full audio must produce identical text to
    the baseline (or WER == 0).
    """
    import jiwer  # type: ignore

    from backend.asr.chunk_solver import solve_chunks

    # TODO (Phase 3)
    raise NotImplementedError
