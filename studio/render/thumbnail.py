"""A video's custom thumbnail, drawn in code: a crop of an existing still (a character's
reference portrait, a frame of the master) and the packaging's `thumbnail_text`, laid out by
`pages/thumbnail.html` in headless Chrome. No image model and no GPU: a model cannot be
trusted to spell, and the pack bans lettering in prompts."""

from __future__ import annotations

import base64
import subprocess
from pathlib import Path

from studio.core.config import FFMPEG
from studio.render.drawn import render_still

PAGE = Path(__file__).with_name("pages") / "thumbnail.html"
#: YouTube's 16:9 size for videos; a Short's thumbnail is 9:16.
SIZE = {"video": (1280, 720), "short": (1080, 1920)}
#: The strictest category's limit (Movies, 2 MiB); a JPEG at q=3 of this size is far below it.
MAX_BYTES = 2 * 1024 * 1024


def render_thumbnail(image: Path, out: Path, *, text: str, kind: str = "video",
                     crop: tuple[int, int, int, int] | None = None,
                     bg: str = "#5a1424", ink: str = "#fbf3e2") -> Path:
    """`out` (a .jpg) at YouTube's size for `kind`. `crop` is (x, y, w, h) in the source's pixels."""
    width, height = SIZE[kind]
    out.parent.mkdir(parents=True, exist_ok=True)
    cut = out.with_suffix(".src.png")
    png = out.with_suffix(".png")
    chain = (f"crop={crop[2]}:{crop[3]}:{crop[0]}:{crop[1]}," if crop else "") + f"scale={width}:-2"
    try:
        subprocess.run(FFMPEG + ["-i", str(image), "-vf", chain, "-frames:v", "1", "-update", "1", str(cut)],
                       check=True, capture_output=True)
        uri = "data:image/png;base64," + base64.b64encode(cut.read_bytes()).decode()
        render_still(PAGE, png, params={"image": uri, "text": text, "bg": bg, "ink": ink},
                     width=width, height=height)
        subprocess.run(FFMPEG + ["-i", str(png), "-q:v", "3", "-frames:v", "1", "-update", "1", str(out)],
                       check=True, capture_output=True)
    finally:
        cut.unlink(missing_ok=True)
        png.unlink(missing_ok=True)
    if out.stat().st_size > MAX_BYTES:
        raise RuntimeError(f"{out} is {out.stat().st_size} bytes, over YouTube's {MAX_BYTES}")
    return out
