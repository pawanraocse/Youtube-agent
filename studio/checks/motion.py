"""The motion format's checks before LOCK 2 (F3): the cut matches the pace of the references its
style was learned from, and no frame of it is a frame of a reference. Both read files only; neither
renders anything."""

from __future__ import annotations

import subprocess
from pathlib import Path

from studio.checks import Finding
from studio.core.config import FFMPEG

#: How far the episode's pace may sit from the references' average (the plan, 2026-12-30).
PACE_TOLERANCE = 0.25
#: dHash on a 17x16 grey frame: 256 bits. Re-encodes and small crops of one picture stay within
#: about 8% of the bits; different pictures differ in about half of them. [MEDIUM] the usual
#: perceptual-hash behaviour, checked here on the fixtures in tests/test_motion_format.py only.
HASH_W, HASH_H, COPY_BITS = 17, 16, 20
#: A frame this flat (a plain background, a fade) has no picture to copy and is skipped.
FLAT = 24


def check_style_match(shots: list[dict], measured: dict) -> list[Finding]:
    """Cuts per minute and mean shot length against the references' averages. A measure the
    references did not give is not checked."""
    if not shots:
        return []
    seconds = [(s["end_ms"] - s["start_ms"]) / 1000 for s in shots]
    ours = {"cuts_per_min": (len(shots) - 1) / (sum(seconds) / 60), "shot_mean_s": sum(seconds) / len(seconds)}
    out = []
    for key, label in (("cuts_per_min", "cuts per minute"), ("shot_mean_s", "mean shot seconds")):
        want = (measured.get(key) or {}).get("value")
        if want and abs(ours[key] - want) > PACE_TOLERANCE * want:
            out.append(Finding("style", f"{label} {ours[key]:.2f}, the references average {want:.2f} "
                                        f"(from {', '.join(measured[key]['from'])}); within "
                                        f"{PACE_TOLERANCE:.0%} is the style's pace"))
    return out


def frame_hashes(video: Path, fps: float = 1.0, limit: int = 600) -> list[tuple[float, int]]:
    """(seconds, dHash) for one frame each 1/fps seconds, skipping flat frames."""
    raw = subprocess.run(FFMPEG + ["-i", str(video), "-vf", f"fps={fps},scale={HASH_W}:{HASH_H},format=gray",
                                   "-frames:v", str(limit), "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    size, out = HASH_W * HASH_H, []
    for n in range(len(raw) // size):
        px = raw[n * size:(n + 1) * size]
        if max(px) - min(px) < FLAT:
            continue
        bits = 0
        for r in range(HASH_H):
            row = px[r * HASH_W:(r + 1) * HASH_W]
            for c in range(HASH_W - 1):
                bits = (bits << 1) | (row[c] > row[c + 1])
        out.append((n / fps, bits))
    return out


def check_not_a_copy(picture: Path, references: list[tuple[str, Path]]) -> list[Finding]:
    """A frame of the picture within COPY_BITS of a frame of a reference. References with no media
    here (YouTube is never downloaded) are not compared, and are named so."""
    ours = frame_hashes(picture)
    out = []
    for rid, media in references:
        if not media.is_file():
            continue
        theirs = frame_hashes(media)
        hit = min(((bin(a ^ b).count("1"), t, u) for t, a in ours for u, b in theirs), default=None)
        if hit and hit[0] <= COPY_BITS:
            out.append(Finding("copy", f"the picture at {hit[1]:.0f} s matches reference {rid} at {hit[2]:.0f} s "
                                       f"({hit[0]} of {(HASH_W - 1) * HASH_H} bits differ): a reference is "
                                       "studied, never reused"))
    return out
