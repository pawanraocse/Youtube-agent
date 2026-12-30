"""One motion shot as a page: base.html around the shot type's script, with the shot's values and the
channel's style as JSON (F3 P4, docs/video-quality/15-REFERENCE-STYLE.md).

The same page renders through Hyperframes (it registers `window.__timelines["main"]`) and through
`studio/render/drawn.py` (it defines `window.render(t)`), so the fallback draws exactly what Hyperframes
would have. Shot text reaches the page as JSON and is set with `textContent`, never parsed as HTML.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path

from studio.core.schemas import MotionShot

HERE = Path(__file__).parent
BASE = HERE / "base.html"
SHOTS = HERE / "shots"
#: Bumped when a template or the page changes, so cached clips are drawn again.
VERSION = "3"
SIZES = {"16:9": (1920, 1080), "9:16": (1080, 1920)}
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")
REMOTE = re.compile(r"(?:src|href)\s*=\s*[\"']?\s*(?:https?:)?//|url\(\s*[\"']?\s*(?:https?:)?//|"
                    r"\bimport\s*\(|\bfetch\s*\(|XMLHttpRequest")


def page(shot: MotionShot, style: dict, image_name: str | None = None) -> str:
    """The shot's HTML. `style` is style_ref.json's `judged` block; `image_name` is the still's file name
    inside the project's assets folder."""
    w, h = SIZES[shot.aspect]
    params = shot.model_dump(mode="json")
    if shot.image:
        params["image"] = f"assets/{image_name}"
    script = (SHOTS / f"{shot.type}.js").read_text(encoding="utf-8")
    keep = ("background", "text", "accent", "weight", "ease", "enter_ms", "transition", "caption_case", "highlight_word")
    html = BASE.read_text(encoding="utf-8")
    for key, value in (("W", str(w)), ("H", str(h)), ("SECONDS", f"{shot.duration_ms / 1000:.3f}"),
                       ("PARAMS", _js_json(params)), ("STYLE", _js_json({k: style[k] for k in keep})),
                       ("SHOT", script)):
        html = html.replace("{{" + key + "}}", value)
    if REMOTE.search(html):
        raise ValueError(f"the {shot.type} page loads or calls something remote; every asset must be local")
    return html


def _js_json(value: dict) -> str:
    """JSON that is safe inside a <script>: no '</script>' or HTML comment can close it early."""
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e")


def project(shot: MotionShot, style: dict, cache: Path, gsap: Path, font: Path) -> tuple[Path, str]:
    """Write the shot's Hyperframes project under `cache`; returns (folder, key). The key covers the page,
    the still's bytes, the font and VERSION, so the same shot is never drawn twice."""
    image = Path(shot.image) if shot.image else None
    if image is not None and (not image.is_file() or image.suffix.lower() not in IMAGE_SUFFIXES):
        raise ValueError(f"{shot.type} shot: {image} is not a still ({', '.join(IMAGE_SUFFIXES)})")
    name = f"still{image.suffix.lower()}" if image else None
    html = page(shot, style, name)
    digest = hashlib.sha256()
    for part in (VERSION.encode(), html.encode(), font.read_bytes(), image.read_bytes() if image else b""):
        digest.update(hashlib.sha256(part).digest())
    key = digest.hexdigest()[:16]
    folder = cache / f"shot-{key}"
    (folder / "assets").mkdir(parents=True, exist_ok=True)
    (folder / "index.html").write_text(html, encoding="utf-8")
    shutil.copyfile(gsap, folder / "assets" / "gsap.min.js")
    shutil.copyfile(font, folder / "assets" / "font.ttf")
    if image is not None:
        shutil.copyfile(image, folder / "assets" / name)
    return folder, key
