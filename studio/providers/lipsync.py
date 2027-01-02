"""Lip-sync and identity measurements for presenter shots (H-2, H-3), and the audio slice a
presenter shot is rendered against.

Real presenter shots are rendered by the talking-head model (`providers/presenter.py`), which
syncs the mouth itself. On the mock and agent sets there is no such model, so `MockLipSync`
stands in and `stages/media.py` records its measurement, because on an `auto` channel LOCK 3
opens only on measured lip-sync and identity (`checks/quality.py`).
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from studio.core.config import FFMPEG


def cut_audio(source: Path, out: Path, *, start_ms: int, end_ms: int) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(FFMPEG + ["-ss", f"{start_ms / 1000:.3f}", "-i", str(source),
                             "-t", f"{(end_ms - start_ms) / 1000:.3f}", "-ac", "1", "-ar", "16000", str(out)],
                   check=True, capture_output=True)
    return out


class MockLipSync:
    """Copies the clip and reports a perfect measurement, so a mock walk covers the path."""

    VERSION = "mock-1"

    def sync(self, clip: Path, audio: Path, out: Path) -> dict:
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(clip, out)
        return {"provider": "mock", "confidence": 1.0, "offset_ms": 0}


class MockIdentity:
    """Stands in for a face-embedding comparison. No licensed real one is wired (DEBT-005)."""

    def similarity(self, clip: Path, reference: Path | None) -> float | None:
        return 1.0
