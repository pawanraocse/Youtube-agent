"""B6 text gate: generated pictures that carry lettering are drawn again.

An image model asked for "no legible text" still writes signs, labels and stencils, and
invented lettering is what gave EP02's cutaways away as synthetic (B7E, 2026-11-28). This
finds text regions in a still, or in sampled frames of a cutaway clip, with a text *detector*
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
#: The frame is also scored turned a quarter: the det model scores upright lettering below its
#: box threshold. EP02 shot 63's two vertical container labels were found only turned (0.68-0.73).
#: Turned, only a box that is an upright line counts: other turned hits on EP02 were rows of
#: portholes, a chair and a chain.
TURNS = (0, 90)
#: Where in a clip frames are sampled, as shares of its length. 0.98 because a push-in shows its
#: closest crop, so its largest glyphs, at the very end (EP02 shot 63, B7E 2026-11-29).
CLIP_SAMPLES = (0.25, 0.5, 0.9, 0.98)
#: A clip has text only when this many sampled frames do. Lettering in the picture stays through
#: a camera move; on EP02's 38 cutaway clips each one-frame hit was a hull, a crane or a person.
CLIP_MIN_FRAMES = 2
#: A generated (Wan) clip is sampled every GEN_STEP_S and at 0.98 instead: a model invents pixels
#: at any moment, and the A14B spike's shot 0 grew hull lettering only in its last second, between
#: CLIP_SAMPLES. Calibrated on the spike's A14B clips of EP02 shots 0, 34 and 63 (2026-11-30): one
#: hit was enough to flag shot 63 on two frames of a roof stain (0.95-1.0 s, score 0.64, 235x117
#: px), so a generated clip, too, needs GEN_MIN_FRAMES. Shot 0's lettering is not seen by the
#: detector at any time or zoom (2x and 3x tiles), so this gate does not catch it.
GEN_STEP_S = 0.5
GEN_MIN_FRAMES = 2
#: Takes drawn after the first one when text remains.
RETAKES = 3
#: In every cached verdict; a verdict scored under other thresholds is scored again.
VERSION = f"pp-ocrv6-det:turns{len(TURNS)}:frames{len(CLIP_SAMPLES)}/{CLIP_MIN_FRAMES}:{MIN_SCORE}:{MIN_AREA}-{MAX_AREA}@{LINE_ASPECT}:{MIN_HEIGHT}:{ASPECT[0]}-{ASPECT[1]}"

GEN_VERSION = f"{VERSION}:gen{GEN_STEP_S}s/{GEN_MIN_FRAMES}"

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
    scale = NORM_WIDTH / width
    kept = []
    for turn in TURNS:
        with _LOCK:
            out = _detector()(img.rotate(-turn, expand=True) if turn else img)
        boxes, scores = getattr(out, "boxes", None), getattr(out, "scores", None)
        if boxes is None or scores is None:
            continue
        for quad, score in zip(boxes, scores):
            xs, ys = [p[0] for p in quad], [p[1] for p in quad]
            x, y = max(0, min(xs)), max(0, min(ys))
            w, h = max(xs) - x, max(ys) - y
            if turn:        # turned clockwise: map the box back onto the upright frame
                x, y, w, h = y, max(0, height - (x + w)), h, w
                if h < LINE_ASPECT * w:     # turned, only an upright line counts (a chair, a chain did not)
                    continue
            short, area = min(w, h), w * h / (width * height)
            aspect = max(w, h) / short if short > 0 else 0.0
            if (score >= MIN_SCORE and ASPECT[0] <= aspect <= ASPECT[1] and short * scale >= MIN_HEIGHT
                    and MIN_AREA <= area and (area <= MAX_AREA or aspect >= LINE_ASPECT)):
                kept.append([int(x), int(y), int(w), int(h)])
    return kept


def sample_shares(duration: float, generated: bool) -> list[float]:
    """Where a clip is sampled, as shares of its length."""
    if not generated or duration <= 0:
        return list(CLIP_SAMPLES)
    steps = int(duration / GEN_STEP_S)
    return sorted({round(k * GEN_STEP_S / duration, 4) for k in range(1, steps + 1)
                   if k * GEN_STEP_S < duration * 0.98} | {0.98})


def _frames(clip: Path, generated: bool = False) -> list:
    from PIL import Image
    from studio.render.assemble import probe
    duration = float(probe(clip)["format"]["duration"])
    frames = []
    for share in sample_shares(duration, generated):
        at = min(duration * share, max(0.0, duration - 0.1))    # a seek past the last frame yields none
        png = subprocess.run(FFMPEG + ["-ss", f"{at:.3f}", "-i", str(clip), "-frames:v", "1",
                                       "-f", "image2pipe", "-vcodec", "png", "-"],
                             check=True, capture_output=True).stdout
        frames.append(Image.open(BytesIO(png)))
    return frames


def measure(path: Path, generated: bool = False) -> dict:
    """{boxes, area}: the regions found and the share of the frame they cover; for a clip, the
    sampled frame with the most text, when at least CLIP_MIN_FRAMES of them have any. A `generated`
    clip (Wan) is sampled densely (`sample_shares`) and needs GEN_MIN_FRAMES. Cached at
    `<path stem>.text.json` under VERSION, or GEN_VERSION for a generated clip."""
    clip = path.suffix == ".mp4"
    version = GEN_VERSION if generated and clip else VERSION
    cache = path.with_suffix(".text.json")
    if cache.exists():
        verdict = json.loads(cache.read_text(encoding="utf-8"))
        if verdict.get("version") == version:
            return verdict
    from PIL import Image
    images = (_frames(path, generated=True) if generated else _frames(path)) if clip else [Image.open(path)]
    best, hits = {"boxes": [], "area": 0.0}, 0
    for img in images:
        boxes = text_regions(img)
        hits += bool(boxes)
        area = round(sum(w * h for _, _, w, h in boxes) / (img.size[0] * img.size[1]), 5)
        if area > best["area"]:
            best = {"boxes": boxes, "area": area}
    if len(images) > 1 and hits < (GEN_MIN_FRAMES if generated else CLIP_MIN_FRAMES):
        best = {"boxes": [], "area": 0.0}
    verdict = {"version": version, **best}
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
