"""B6 text gate: generated pictures that carry lettering are drawn again.

An image model asked for "no legible text" still writes signs, labels and stencils, and
invented lettering is what gave EP02's cutaways away as synthetic (B7E, 2026-11-28). This
finds text regions in a still, or in three frames of a hero clip, with a text *detector*
only: nothing is read, because any lettering at all is the defect, whatever it says.

The detector is RapidOCR's PP-OCRv6 det model on the CPU through ONNX (Apache-2.0), loaded
on first use so the mock walk and the default suite never import it. A verdict is cached
beside the file it scored (`<name>.text.json`), so a cached still is scored once and a
resumed render never scores it again.
"""

from __future__ import annotations

import json
import subprocess
import threading
from io import BytesIO
from pathlib import Path
from typing import Callable

from studio.core.config import FFMPEG

#: A region counts as text only above this detector confidence.
MIN_SCORE = 0.6
#: ...covering at least 0.1% of the frame. A box over MAX_AREA counts only when it is a line,
#: LINE_ASPECT or longer: every such box on EP02's stills was a whole object (a ship, a car
#: and figures, 1.9:1, at 0.67-0.72 confidence), while a sign is a long thin line,
MIN_AREA, MAX_AREA, LINE_ASPECT = 0.001, 0.03, 3.0
#: ...with its short side at least this many pixels when the frame is scaled to NORM_WIDTH,
MIN_HEIGHT = 12
NORM_WIDTH = 1280
#: ...and shaped like a line of text: long side over short side in this range, either way up.
#: Upright is allowed because EP02 shot 63's lettering is a stacked placard (34x96 px); the
#: horizontal-only rule passed it. Near-square blobs, the detector's usual false hit, fail.
ASPECT = (1.5, 25.0)
#: Where in a clip frames are sampled, as shares of its length.
CLIP_SAMPLES = (0.25, 0.5, 0.9)
#: Takes drawn after the first one when text remains.
RETAKES = 3
#: In every cached verdict; a verdict scored under other thresholds is scored again.
VERSION = f"pp-ocrv6-det:{MIN_SCORE}:{MIN_AREA}-{MAX_AREA}@{LINE_ASPECT}:{MIN_HEIGHT}:{ASPECT[0]}-{ASPECT[1]}"

_LOCK = threading.Lock()      # B6 renders clips on a thread pool; one detector, one call at a time
_DETECTOR = None


def _detector():
    global _DETECTOR
    if _DETECTOR is None:
        from rapidocr import RapidOCR
        _DETECTOR = RapidOCR(params={"Global.use_cls": False, "Global.use_rec": False,
                                     "Global.log_level": "error"})
    return _DETECTOR


def text_regions(image) -> list[list[int]]:
    """Text boxes in an image (a path or a PIL image) as [x, y, w, h] pixels, after the filters."""
    from PIL import Image
    img = (Image.open(image) if isinstance(image, (str, Path)) else image).convert("RGB")
    width, height = img.size
    with _LOCK:
        out = _detector()(img)
    boxes, scores = getattr(out, "boxes", None), getattr(out, "scores", None)
    if boxes is None or scores is None:
        return []
    scale = NORM_WIDTH / width
    kept = []
    for quad, score in zip(boxes, scores):
        xs, ys = [p[0] for p in quad], [p[1] for p in quad]
        x, y = max(0, min(xs)), max(0, min(ys))
        w, h = max(xs) - x, max(ys) - y
        short, area = min(w, h), w * h / (width * height)
        aspect = max(w, h) / short if short > 0 else 0.0
        if (score >= MIN_SCORE and ASPECT[0] <= aspect <= ASPECT[1] and short * scale >= MIN_HEIGHT
                and MIN_AREA <= area and (area <= MAX_AREA or aspect >= LINE_ASPECT)):
            kept.append([int(x), int(y), int(w), int(h)])
    return kept


def _frames(clip: Path) -> list:
    from PIL import Image
    from studio.render.assemble import probe
    duration = float(probe(clip)["format"]["duration"])
    frames = []
    for share in CLIP_SAMPLES:
        png = subprocess.run(FFMPEG + ["-ss", f"{duration * share:.3f}", "-i", str(clip), "-frames:v", "1",
                                       "-f", "image2pipe", "-vcodec", "png", "-"],
                             check=True, capture_output=True).stdout
        frames.append(Image.open(BytesIO(png)))
    return frames


def measure(path: Path) -> dict:
    """{boxes, area}: the regions found and the share of the frame they cover; for a clip, the
    sampled frame with the most text. Cached at `<path stem>.text.json` under VERSION."""
    cache = path.with_suffix(".text.json")
    if cache.exists():
        verdict = json.loads(cache.read_text(encoding="utf-8"))
        if verdict.get("version") == VERSION:
            return verdict
    from PIL import Image
    images = _frames(path) if path.suffix == ".mp4" else [Image.open(path)]
    best = {"boxes": [], "area": 0.0}
    for img in images:
        boxes = text_regions(img)
        area = round(sum(w * h for _, _, w, h in boxes) / (img.size[0] * img.size[1]), 5)
        if area > best["area"]:
            best = {"boxes": boxes, "area": area}
    verdict = {"version": VERSION, **best}
    cache.write_text(json.dumps(verdict), encoding="utf-8")
    return verdict


def best_take(path_for: Callable[[int], Path], make: Callable[[int, Path], object],
              score: Callable[[Path], dict], retakes: int = RETAKES) -> tuple[Path, list[dict]]:
    """Take 0, then up to `retakes` more while text remains. A take already on disk is scored,
    never drawn again, so a clean cached file is kept as it is. Stops at the first clean take;
    otherwise keeps the one with the least text. Returns (kept file, every take scored)."""
    tried, best = [], None
    for take in range(retakes + 1):
        out = path_for(take)
        if not out.exists():
            make(take, out)
        verdict = score(out)
        tried.append({"take": take, "file": out.name, "boxes": len(verdict["boxes"]), "area": verdict["area"]})
        if best is None or verdict["area"] < best[0]:
            best = (verdict["area"], out)
        if not verdict["boxes"]:
            break
    return best[1], tried
