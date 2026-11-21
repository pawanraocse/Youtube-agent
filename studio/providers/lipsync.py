"""Lip-sync and identity for presenter shots (H-2, H-3).

A presenter shot is rendered like any other still-plus-camera clip, then its mouth is
re-drawn to the line's audio. Each call returns a measurement, because on an `auto`
channel LOCK 3 opens only on measured lip-sync and identity (`checks/quality.py`).

MuseTalk 1.5 is the model. It and its helper weights were verified in `licenses.yaml` on
2026-11-21, except face-parse-bisenet, which is forbidden. It runs in its own venv through
`scripts/musetalk_run.py`, which swaps that parser for a jaw mask and mmpose for DWPose
ONNX. Its entry point is not called by name here: the H-2 spike wrote
`data/models/musetalk/command.json` with the exact argv, with `{video}`, `{audio}` and
`{out}` placeholders, so this module never guesses its interface.
The wrapper scores every clip it makes with LatentSync's SyncNet (`scripts/syncnet_score.py`)
and writes `<out>.json` beside it; its `confidence` and `offset_ms` are returned here. A clip
the wrapper could not score returns `None`, which is a LOCK 3 finding on a real render.
"""

from __future__ import annotations

import json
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


class MuseTalkLipSync:
    VERSION = "musetalk-1.5"

    def __init__(self, config: Path) -> None:
        self.config = Path(config)

    def sync(self, clip: Path, audio: Path, out: Path) -> dict:
        if not self.config.exists():
            raise RuntimeError(f"no MuseTalk command at {self.config} — the H-2 spike writes it "
                               '({"argv": [...], "cwd": "..."} with {video}, {audio} and {out} placeholders)')
        cfg = json.loads(self.config.read_text())
        argv = [a.format(video=clip, audio=audio, out=out) for a in cfg["argv"]]
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(argv, cwd=cfg.get("cwd"), check=True, capture_output=True)
        if not out.exists():
            raise RuntimeError(f"MuseTalk exited 0 but wrote no {out}")
        report = out.with_suffix(".json")
        score = json.loads(report.read_text()) if report.exists() else {}
        return {"provider": "musetalk", "confidence": score.get("confidence"),
                "offset_ms": score.get("offset_ms")}


class MockIdentity:
    """Stands in for a face-embedding comparison. No licensed real one is wired (DEBT-005)."""

    def similarity(self, clip: Path, reference: Path | None) -> float | None:
        return 1.0
