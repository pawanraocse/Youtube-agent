"""The motion renderer (F3 P4): one MotionShot to one clip, drawn by Hyperframes on the CPU.

Every call goes through `studio.style.hyperframes`, which uses Linux Node and keeps the Windows GPU out of
Chrome's reach (two renders that could reach it hung the Windows display on 2026-12-30). If Hyperframes
fails, the same page is captured by `studio/render/drawn.py` instead; `last` says which drew the clip and
why. A clip is cached by its content (compose.project), so a re-run draws nothing that has not changed.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from studio.core.schemas import MotionShot
from studio.render.motion import compose


def _duration(path: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                 "default=nw=1:nk=1", str(path)], capture_output=True, text=True,
                                check=True).stdout.strip())


class HyperframesMotion:
    """`render(shot, style, out)`. `style` is style_ref.json's `judged` block, after LOCK 0."""

    name = "hyperframes"

    def __init__(self, cache: Path, *, fallback: bool = True) -> None:
        self.cache, self.fallback = Path(cache), fallback
        self.last: dict = {}

    def render(self, shot: MotionShot | dict, style: dict, out: Path) -> Path:
        from studio import style as hf
        shot = MotionShot.model_validate(shot)
        folder, key = compose.project(shot, style, self.cache, hf.GSAP, hf.FONT_FILES[style["font"]])
        clip = self.cache / f"shot-{key}.mp4"
        self.last = {"key": key, "renderer": "cache", "page": str(folder / "index.html")}
        if not clip.exists():
            part = clip.with_suffix(".part.mp4")
            try:
                hf.hyperframes("render", str(folder), "-o", str(part), "--strict", "--quiet")
                self.last["renderer"] = "hyperframes"
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired, RuntimeError) as exc:
                if not self.fallback:
                    raise
                from studio.render.drawn import render_drawn
                w, h = compose.SIZES[shot.aspect]
                render_drawn(folder / "index.html", part, duration_ms=shot.duration_ms, width=w, height=h)
                why = getattr(exc, "stderr", None) or str(exc)
                self.last.update(renderer="drawn", why=str(why).strip()[-300:])
            got = _duration(part)
            if abs(got - shot.duration_ms / 1000) > 0.1:
                part.unlink()
                raise RuntimeError(f"{shot.type} shot came out {got:.2f} s, not {shot.duration_ms / 1000:.2f} s")
            part.replace(clip)
        out = Path(out)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(clip, out)
        return out


class MockMotion:
    """A moving test pattern of the right length and frame, for mock walks. It moves because a real
    graphic moves: a flat colour trips LOCK 3's held-frame check, which a real graphic does not."""

    name = "mock"

    def render(self, shot: MotionShot | dict, style: dict, out: Path) -> Path:
        shot = MotionShot.model_validate(shot)
        w, h = compose.SIZES[shot.aspect]
        out = Path(out)
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                        f"testsrc2=s={w}x{h}:r=30:d={shot.duration_ms / 1000:.3f}",
                        "-pix_fmt", "yuv420p", str(out)], capture_output=True, check=True)
        return out
