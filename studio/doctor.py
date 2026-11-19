"""`studio doctor` (IMPROVEMENT-PLAN 0.5): is this machine ready to make and publish?

The static checks read PATH and files. `--live` also makes one line of voice, captions
it, builds and decodes a 3-second MP4, generates one still, animates one hero clip and
reads the channel the OAuth token belongs to. It uses the same providers an episode
uses, so each model loads once. Nothing is uploaded and no episode is touched.
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from studio.checks import check_licences
from studio.core.config import FFMPEG, ROOT, Format
from studio.providers import MUSIC_LIBRARY, build
from studio.providers.kokoro import DEFAULT_VOICE
from studio.providers.music import validate_manifest

YOUTUBE_DIR = ROOT / "data" / "youtube"
DRILL_TEXT = "Readiness check."
#: Roles whose weights must be allowed and verified before a real render (as in pipeline B9).
MEDIA_ROLES = ("image", "video", "hero_video", "depth", "tts", "align", "music", "lipsync")
#: What a failed live step is expected to raise. Each lands on its check; none is swallowed.
EXPECTED = (RuntimeError, OSError, ValueError, ImportError, subprocess.CalledProcessError)


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str

    def __str__(self) -> str:
        return f"{'PASS' if self.ok else 'FAIL'} {self.name}: {self.detail}"


def static_checks(fmt: Format, client_secret: Path, token: Path) -> list[Check]:
    out = []
    for tool in ("ffmpeg", "ffprobe"):
        found = shutil.which(tool)
        out.append(Check(tool, found is not None, found or "not on PATH"))
    out.append(Check("oauth client", client_secret.exists(), str(client_secret)))
    out.append(Check("oauth token", token.exists(),
                     str(token) if token.exists() else "missing — run `studio youtube-auth`"))
    findings = check_licences({k: v for k, v in fmt.providers.items() if k in MEDIA_ROLES})
    out.append(Check("licences", not findings,
                     "; ".join(str(f) for f in findings) or "every media weight allowed and verified"))
    if fmt.providers.get("music") == "library":
        problems = validate_manifest(MUSIC_LIBRARY)
        out.append(Check("music library", not problems, "; ".join(problems) or str(MUSIC_LIBRARY)))
    return out


def live_checks(fmt: Format, work: Path) -> list[Check]:
    """Every step runs once, in order. A failure is recorded on its own check and the rest still run."""
    providers = build("youtube", fmt, work / "drop")
    work.mkdir(parents=True, exist_ok=True)
    wav, still, clip = work / "voice.wav", work / "still.png", work / "hero.mp4"
    checks = [
        _step("voice", lambda: _speak(providers["tts"], wav)),
        _step("captions", lambda: _align(providers["align"], wav)),
        _step("ffmpeg round trip", lambda: _round_trip(work / "decode.mp4")),
        _step("image", lambda: _still(providers["image"], still)),
        _step("hero clip", lambda: _hero(fmt, providers["video"], still, clip)),
        _step("channel", providers["publish"].channel_title),
    ]
    return checks


#: Where each non-YouTube platform's one-time setup leaves its token (AUTONOMY-PLAN §5).
PLATFORM_TOKENS = {"instagram_reels": "meta", "facebook_reels": "meta", "tiktok": "tiktok", "linkedin": "linkedin"}


def platform_checks(platforms: tuple[str, ...], data: Path) -> list[Check]:
    """A token file for every platform the channel posts to. Presence only: whether it
    still works is learned on the first upload, which reports a revoked one by name."""
    out = []
    for p in platforms:
        if p in PLATFORM_TOKENS:
            tok = data / PLATFORM_TOKENS[p] / "token.json"
            out.append(Check(f"{p} token", tok.exists(), str(tok) if tok.exists() else f"missing: {tok}"))
    return out


def run_doctor(fmt: Format, *, live: bool, platforms: tuple[str, ...] = ()) -> list[Check]:
    checks = static_checks(fmt, YOUTUBE_DIR / "client_secret.json", YOUTUBE_DIR / "token.json")
    checks += platform_checks(platforms, ROOT / "data")
    if fmt.providers.get("lipsync") == "musetalk":
        cmd = ROOT / "data" / "models" / "musetalk" / "command.json"
        checks.append(Check("musetalk command", cmd.exists(), str(cmd) if cmd.exists()
                            else f"missing: {cmd} — the H-2 spike writes it"))
    if live:
        checks += live_checks(fmt, ROOT / "data" / "doctor")
    return checks


def _step(name: str, fn) -> Check:
    try:
        return Check(name, True, fn())
    except EXPECTED as exc:
        return Check(name, False, f"{type(exc).__name__}: {exc}")


def _speak(tts, wav: Path) -> str:
    tts.speak(DRILL_TEXT, wav, voice=DEFAULT_VOICE)
    if not wav.exists() or wav.stat().st_size == 0:
        raise RuntimeError(f"no voice written to {wav}")
    return f"{wav.stat().st_size} bytes of {DEFAULT_VOICE}"


def _align(align, wav: Path) -> str:
    words = align.align(wav, DRILL_TEXT)
    if not words:
        raise ValueError("whisper heard no words in the test line")
    return f"{len(words)} word timings"


def _round_trip(out: Path) -> str:
    subprocess.run([*FFMPEG,
                    "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=30:duration=3",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out)],
                   check=True, capture_output=True)
    decode = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-f", "null", "-"],
                            capture_output=True, text=True)
    if decode.returncode or decode.stderr.strip():
        raise RuntimeError(f"decode reported errors: {decode.stderr.strip()[:200]}")
    return "3.0 s MP4 built and decoded with no errors"


def _still(image, out: Path) -> str:
    image.generate("Readiness check: a plain grey card.", out, width=1920, height=1080)
    if not out.exists():
        raise RuntimeError(f"no still written to {out}")
    return f"{out.name} generated"


def _hero(fmt: Format, video, still: Path, out: Path) -> str:
    if not fmt.providers.get("hero_video"):
        return f"{fmt.name} has no hero_video; skipped"
    motion = "aivideo:push_in"
    video.prepare([(still, motion)])
    video.animate(still, out, duration_ms=1000, motion=motion)
    if not out.exists():
        raise RuntimeError(f"no clip written to {out}")
    return "1.0 s hero clip generated"
