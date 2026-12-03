"""Music providers (REQ-049, REQ-027, LLD §2.7).

Three sources, all zero-cost:

- `ProceduralMusic` synthesises an ambient pad with FFmpeg. It is the studio's own
  work, so there is no third-party owner and no clearance question on any platform.
  It is a bed, not a score, and the format default.
- `AceStepMusic` generates a bed per episode with ACE-Step 1.5 (MIT, D-6), adopted as a
  channel opt-in after E52. Its `licenses.yaml` row must carry a human `verified_on`
  before a real master opens, and it falls back to `ProceduralMusic` when it cannot run.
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

from studio.core.config import FFMPEG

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
    def score(self, mood: str, duration_ms: int, out: Path, *, track: str | None = None,
              key: str = "") -> dict | None:
        """`track` names a library track, so it cannot be honoured here: b8 routes a pinned
        track to `LibraryMusic`. `key` is unused; the bed depends on the mood alone."""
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


#: D-6 / E52: what ACE-Step is asked for in each mood. Every caption ends with the bed clause, so a
#: track stays under a voice; `instrumental` is also set, and E52 heard no words in any mood.
ACE_BED = "instrumental background music bed for documentary narration, no vocals, steady, unobtrusive, mixes under a voice"
ACE_MOODS = {
    "devotional": "gentle Indian devotional ambient, tanpura drone, soft bansuri flute, warm pads",
    "epic": "cinematic orchestral, slow building strings and low brass, soft taiko, heroic but restrained",
    "tense": "dark suspense underscore, low pulsing synth, ticking percussion, minor key",
    "calm": "calm ambient, soft piano and warm pads, slow tempo",
    "upbeat": "light upbeat acoustic, plucked guitar, claps, positive",
}
ACE_MIN_S, ACE_MAX_S = 10, 600
ACE_DIR = Path(__file__).resolve().parents[2] / "data" / "models" / "ace-step-1.5"
ACE_GUARD = {"memory_max": "14G", "swap_max": "1G", "kill_below_mib": 2500}


class AceStepMusic:
    """A bed generated for this episode by ACE-Step 1.5 (MIT; turbo DiT, 8 steps, INT8, CPU offload),
    in its own venv under `run_capped.sh` (`scripts/ace_music_run.py`). A channel opts in with
    `music: ace-step-1.5`; `check_licences` keeps a real master shut until `verified_on` is set.

    Unlike the procedural loop, an ACE bed ends in its own fade (E52), so it is asked for at the
    episode's length (10-600 s) and trimmed, never looped. Anything it cannot make (no venv, a
    failed run, over 600 s) falls back to the procedural bed, and the manifest says why."""

    NAME = "ace-step-1.5"

    def __init__(self, venv: Path = ACE_DIR / "venv"):
        self.venv = Path(venv)

    def _run(self, request: dict, out: Path) -> dict:
        from studio.providers.presenter import guarded
        out = Path(out).resolve()  # the guard runs from ACE-Step's src/, so every path must be absolute
        req = out.with_suffix(".request.json")
        req.write_text(json.dumps(request))
        script = Path(__file__).resolve().parents[2] / "scripts" / "ace_music_run.py"
        return guarded([str(self.venv / "bin" / "python"), str(script), str(req), str(out)],
                       cwd=ACE_DIR / "src", log_dir=out.parent / "logs", name="ace-music",
                       guard=ACE_GUARD, cooldown_s=10)

    def score(self, mood: str, duration_ms: int, out: Path, *, track: str | None = None,
              key: str = "") -> dict | None:
        seconds = max(duration_ms / 1000, 1.0)
        mood = mood if mood in ACE_MOODS else "calm"
        seed = int(hashlib.sha256(f"{self.NAME}|{key}|{mood}".encode()).hexdigest()[:8], 16) or 1
        request = {"caption": f"{ACE_MOODS[mood]}, {ACE_BED}", "instrumental": True, "seed": seed,
                   "seconds": min(max(int(seconds + 0.999), ACE_MIN_S), ACE_MAX_S)}
        out.parent.mkdir(parents=True, exist_ok=True)
        raw = out.with_suffix(".ace.wav")
        try:
            if seconds > ACE_MAX_S:
                raise RuntimeError(f"{seconds:.0f} s is over ACE-Step's {ACE_MAX_S} s")
            if not (self.venv / "bin" / "python").exists():
                raise RuntimeError(f"no ACE-Step venv at {self.venv}")
            peaks = self._run(request, raw)
        except Exception as exc:  # the episode still gets a bed; the manifest records why
            bed = ProceduralMusic().score(mood, duration_ms, out)
            return {**bed, "fallback": {"from": self.NAME, "reason": f"{type(exc).__name__}: {exc}"}}
        fade = min(4.0, seconds / 4)
        subprocess.run(FFMPEG + ["-i", str(raw), "-af",
                                 f"atrim=0:{seconds:.3f},afade=t=in:d={fade:.2f},"
                                 f"afade=t=out:st={seconds - fade:.3f}:d={fade:.2f}",
                                 "-ar", "48000", "-ac", "2", "-t", f"{seconds:.3f}", str(out)],
                       check=True, capture_output=True)
        raw.unlink(missing_ok=True)
        sha = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()[:10]
        return {"file": str(out), "id": f"{self.NAME}-{mood}-{sha}",
                "source": "generated locally by ACE-Step 1.5 turbo (MIT), studio/providers/music.py",
                "licence": "MIT", "credit": None, "cleared_for": list(ALL_PLATFORMS),
                "request": request, "peaks": peaks}


#: A-2. Licences a library track may carry. An allow-list, so an unknown licence is refused
#: rather than guessed at. NC (no commercial use), ND (no derivatives; a mix is one) and SA
#: (the whole video would inherit the licence) are never allowed.
ALLOWED_LICENCES = {"CC0-1.0", "PDM-1.0", "CC-BY-3.0", "CC-BY-4.0", "Pixabay", "own work"}
NEEDS_CREDIT = {"CC-BY-3.0", "CC-BY-4.0"}


def validate_manifest(manifest: Path) -> list[str]:
    """Every reason a track in `music/manifest.json` may not be used. Empty means usable."""
    if not manifest.exists():
        return [f"no music manifest at {manifest}"]
    problems, seen = [], set()
    for i, t in enumerate(json.loads(manifest.read_text()).get("tracks", [])):
        tid = t.get("id") or f"#{i}"
        if tid in seen:
            problems.append(f"{tid}: duplicate id")
        seen.add(tid)
        lic = t.get("licence")
        if lic not in ALLOWED_LICENCES:
            problems.append(f"{tid}: licence {lic!r} is not one of {sorted(ALLOWED_LICENCES)}")
        if lic in NEEDS_CREDIT and not t.get("credit"):
            problems.append(f"{tid}: {lic} needs a `credit` line for the description")
        if not t.get("source"):
            problems.append(f"{tid}: no `source` URL — where the track and its licence were taken from")
        moods = t.get("moods") or []
        if not moods or set(moods) - set(MOODS):
            problems.append(f"{tid}: moods {moods} must be a non-empty subset of {sorted(MOODS)}")
        if set(t.get("cleared_for", [])) - set(ALL_PLATFORMS):
            problems.append(f"{tid}: cleared_for names an unknown platform; use {ALL_PLATFORMS}")
        if not (manifest.parent / t.get("file", "")).is_file():
            problems.append(f"{tid}: file {t.get('file')!r} is missing")
    return problems


class LibraryMusic:
    """A human-curated library (A-2) with a picker (A-3). Tracks carry `moods`, `licence`,
    `credit`, `source` and `cleared_for`; `validate_manifest` refuses a library with any
    unusable track rather than skipping it, so a bad entry is fixed, not hidden."""

    def __init__(self, manifest: Path, platform: str = "youtube-long") -> None:
        self.manifest, self.platform = manifest, platform

    def pick(self, mood: str, *, track: str | None = None, key: str = "") -> dict | None:
        """The pinned `track` if the storyboard names one; otherwise a track of this mood,
        cleared for the platform, chosen by `key` (the episode id) so a series rotates
        through its matches instead of repeating one. None when nothing fits."""
        if not self.manifest.exists():
            if track:
                raise FileNotFoundError(f"music track {track!r} is pinned but there is no {self.manifest}")
            return None
        problems = validate_manifest(self.manifest)
        if problems:
            raise ValueError("music library is not usable: " + "; ".join(problems))
        tracks = json.loads(self.manifest.read_text()).get("tracks", [])
        if track:
            found = next((t for t in tracks if t["id"] == track), None)
            if found is None:
                raise ValueError(f"music track {track!r} is pinned but not in {self.manifest}")
            return dict(found)
        match = sorted((t for t in tracks if mood in t["moods"] and self.platform in t.get("cleared_for", [])),
                       key=lambda t: t["id"])
        if not match:
            return None
        return dict(match[int(hashlib.sha256(key.encode()).hexdigest(), 16) % len(match)])

    def score(self, mood: str, duration_ms: int, out: Path, *, track: str | None = None,
              key: str = "") -> dict | None:
        chosen = self.pick(mood, track=track, key=key)
        if chosen is None:
            return None
        src = self.manifest.parent / chosen["file"]
        seconds = max(duration_ms / 1000, 1.0)
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(FFMPEG + ["-stream_loop", "-1", "-i", str(src), "-t", f"{seconds:.3f}",
                                 "-af", f"afade=t=out:st={max(seconds - 3, 0):.3f}:d=3",
                                 "-ar", "48000", "-ac", "2", str(out)],
                       check=True, capture_output=True)
        chosen["file"] = str(out)
        return chosen


class MockMusic:
    """Silence. The default suite never synthesises a bed."""

    def score(self, mood: str, duration_ms: int, out: Path, *, track: str | None = None,
              key: str = "") -> dict | None:
        return None
