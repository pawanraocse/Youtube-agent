"""Music providers (REQ-049, REQ-027, LLD §2.7).

Two sources, both zero-cost and both clear on every platform by construction:

- `ProceduralMusic` synthesises an ambient pad with FFmpeg. It is the studio's own
  work, so there is no third-party owner and no clearance question on any platform.
  It is a bed, not a score: it exists so no episode ships in silence while a
  commercially verified music model (ACE-Step 1.5, D-6) is not yet installed.
- `LibraryMusic` picks a track a human has added to `music/manifest.json` with its
  licence and per-platform clearance. It returns None when nothing matches, and the
  master then carries narration only.

Both return the manifest `check_master` already consumes.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

FFMPEG = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
ALL_PLATFORMS = ["youtube-long", "youtube_shorts", "facebook_reels", "instagram_reels", "tiktok"]
LOOP_S = 32          # four chords of eight seconds; every frequency is periodic in it

# Chord progressions as MIDI note numbers, low to high. Chosen by mood, never by topic.
MOODS: dict[str, list[list[int]]] = {
    "devotional": [[50, 57, 62, 66], [47, 54, 59, 62], [43, 50, 55, 59], [45, 52, 57, 61]],
    "epic":       [[50, 57, 62, 65], [46, 53, 58, 62], [41, 48, 53, 57], [48, 55, 60, 64]],
    "tense":      [[45, 52, 57, 60], [46, 53, 58, 61], [45, 52, 57, 60], [44, 51, 56, 59]],
    "calm":       [[48, 55, 60, 64], [45, 52, 57, 60], [41, 48, 53, 57], [43, 50, 55, 59]],
    "upbeat":     [[48, 55, 60, 64], [43, 50, 55, 59], [45, 52, 57, 60], [41, 48, 53, 57]],
}


def _freq(midi: int) -> float:
    """Equal temperament, rounded to a multiple of 1/LOOP_S Hz so the loop is
    seamless: a sine whose period does not divide the loop clicks at the seam."""
    f = 440.0 * 2 ** ((midi - 69) / 12)
    return round(f * LOOP_S) / LOOP_S


def _loop_expr(chords: list[list[int]]) -> str:
    """One aevalsrc expression: each chord is a set of sines under a cos^2 window.
    Adjacent windows overlap by half and sum to one, so chords cross-fade without
    a phase discontinuity (each sine keeps its own continuous phase)."""
    seg = LOOP_S / len(chords)
    terms = []
    for i, chord in enumerate(chords):
        centre = seg * i + seg / 2
        d = f"(mod(t-{centre}+{LOOP_S / 2},{LOOP_S})-{LOOP_S / 2})"
        window = f"if(lt(abs({d}),{seg}),pow(cos(PI*{d}/{2 * seg}),2),0)"
        notes = "+".join(f"{0.6 if n == chord[0] else 0.35}*sin(2*PI*{_freq(n)}*t)" for n in chord)
        terms.append(f"{window}*({notes})")
    return "0.18*(" + "+".join(terms) + ")"


class ProceduralMusic:
    def score(self, mood: str, duration_ms: int, out: Path) -> dict | None:
        chords = MOODS.get(mood, MOODS["calm"])
        out.parent.mkdir(parents=True, exist_ok=True)
        loop = out.with_suffix(".loop.wav")
        subprocess.run(FFMPEG + ["-f", "lavfi", "-i",
                                 f"aevalsrc='{_loop_expr(chords)}':s=48000:d={LOOP_S}",
                                 "-ac", "1", str(loop)], check=True, capture_output=True)
        seconds = max(duration_ms / 1000, 1.0)
        fade = min(4.0, seconds / 4)
        chain = (f"[0:a]atrim=0:{seconds:.3f},aecho=0.8:0.6:420|680:0.25|0.18,"
                 "lowpass=f=2200,tremolo=f=0.12:d=0.25,"
                 f"afade=t=in:d={fade:.2f},afade=t=out:st={seconds - fade:.3f}:d={fade:.2f}[m]")
        subprocess.run(FFMPEG + ["-stream_loop", "-1", "-i", str(loop), "-filter_complex", chain,
                                 "-map", "[m]", "-ar", "48000", "-ac", "2", "-t", f"{seconds:.3f}",
                                 str(out)], check=True, capture_output=True)
        loop.unlink(missing_ok=True)
        sha = hashlib.sha256(_loop_expr(chords).encode()).hexdigest()[:10]
        return {"file": str(out), "id": f"procedural-{mood}-{sha}",
                "source": "procedural ffmpeg synthesis (studio/providers/music.py)",
                "licence": "own work", "credit": None, "cleared_for": list(ALL_PLATFORMS)}


class LibraryMusic:
    """A human-curated library. Tracks carry `moods`, `licence` and `cleared_for`."""

    def __init__(self, manifest: Path) -> None:
        self.manifest = manifest

    def score(self, mood: str, duration_ms: int, out: Path) -> dict | None:
        if not self.manifest.exists():
            return None
        tracks = json.loads(self.manifest.read_text()).get("tracks", [])
        match = [t for t in tracks if mood in t.get("moods", [])] or tracks
        if not match:
            return None
        track = dict(match[0])
        src = Path(track["file"])
        if not src.is_absolute():
            src = self.manifest.parent / src
        if not src.exists():
            raise FileNotFoundError(f"music track {track.get('id')!r} is listed but missing at {src}")
        seconds = max(duration_ms / 1000, 1.0)
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(FFMPEG + ["-stream_loop", "-1", "-i", str(src), "-t", f"{seconds:.3f}",
                                 "-af", f"afade=t=out:st={max(seconds - 3, 0):.3f}:d=3",
                                 "-ar", "48000", "-ac", "2", str(out)],
                       check=True, capture_output=True)
        track["file"] = str(out)
        return track


class MockMusic:
    """Silence. The default suite never synthesises a bed."""

    def score(self, mood: str, duration_ms: int, out: Path) -> dict | None:
        return None
