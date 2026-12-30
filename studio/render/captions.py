"""Word-timed caption burn-in (REQ-028, LLD §2.6).

Cue geometry comes from the same `PlatformSpec` that `check_captions` reads, so the
renderer and its check cannot drift: the cues this module returns are exactly what
the check is run against, and a cue the check would reject is never burned.
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

from studio.core.config import FFMPEG, PlatformSpec

GLYPH_WIDTH = 0.52      # mean advance of DejaVu Sans Bold as a fraction of its size
LINE_HEIGHT = 1.3       # a cue line's height, outline included, as a multiple of its size


def caption_font_px(width: int) -> int:
    return math.ceil(56 * width / 1080)


def caption_band_top(width: int, height: int, safe: dict) -> float:
    """The highest pixel row a burned-in cue reaches: two lines stacked up from its
    baseline. A chart keeps its data above this row, so a caption never covers it."""
    return height * (1 - safe.get("bottom", 0.1) - 0.02) - 2 * caption_font_px(width) * LINE_HEIGHT
MAX_GAP_S = 0.6         # a pause this long ends a cue: captions breathe with the voice
SENTENCE_END = (".", "!", "?", "।")


# A line or cue never ends on one of these: "…one warns the / small" reads as a
# stumble. Seen in the first real film.
WEAK = frozenset("a an the of to and or but nor in on at by for with from as into onto than "
                 "his her its their your my our this that these those".split())


def _weak(token: str) -> bool:
    return token.lower().strip(",;:") in WEAK


def _phrases(words: list[dict]) -> list[list[dict]]:
    """Split at sentence ends and at pauses: a cue never spans either."""
    out: list[list[dict]] = [[]]
    for w in words:
        if out[-1] and w["start"] - out[-1][-1]["end"] > MAX_GAP_S:
            out.append([])
        out[-1].append(w)
        if str(w["word"]).strip().endswith(SENTENCE_END):
            out.append([])
    return [p for p in out if p]


def _two_lines(tokens: list[str], max_chars: int) -> list[str] | None:
    """The most even break into at most two lines that fit, preferring a break
    that does not leave a weak word at the end of the first line."""
    one = " ".join(tokens)
    if len(one) <= max_chars:
        return [one]
    best = None
    for i in range(1, len(tokens)):
        a, b = " ".join(tokens[:i]), " ".join(tokens[i:])
        if len(a) > max_chars or len(b) > max_chars:
            continue
        cost = abs(len(a) - len(b)) + (40 if _weak(tokens[i - 1]) else 0)
        if best is None or cost < best[0]:
            best = (cost, [a, b])
    return best[1] if best else None


def _split(phrase: list[dict], max_chars: int) -> list[list[dict]]:
    """The fewest cues that hold the phrase, with near-equal text in each, so the
    last word of a sentence is never left alone on screen."""
    tokens = [str(w["word"]).strip() for w in phrase]
    for n in range(1, len(tokens) + 1):
        total = sum(len(t) + 1 for t in tokens)
        cuts, acc, k = [], 0, 1
        for i, t in enumerate(tokens[:-1]):
            acc += len(t) + 1
            if k < n and acc >= total * k / n:
                j = i + 1
                while j > 1 and _weak(tokens[j - 1]) and (not cuts or j - 1 > cuts[-1]):
                    j -= 1                   # hand a trailing weak word to the next cue
                cuts.append(j)
                k += 1
        bounds = [0, *sorted(set(cuts)), len(tokens)]
        parts = [phrase[a:b] for a, b in zip(bounds, bounds[1:]) if b > a]
        if all(_two_lines([str(w["word"]).strip() for w in p], max_chars) for p in parts):
            return parts
    return [[w] for w in phrase]


#: One word at a time, uppercase, centred in the frame: the short-form look (ROADMAP F1,
#: `docs/archive/video-quality/14-FACELESS.md`). Each names its size against the phrase size, its fill,
#: its outline (BorderStyle 1) or box (3) and the box colour. ASS colours are &HAABBGGRR.
WORD_STYLES = {
    "bold-stroke": {"scale": 1.6, "fill": "&H00FFFFFF", "edge": "&H00000000", "border": 1, "outline": 8,
                    "shadow": 0},
    "red-highlight": {"scale": 1.5, "fill": "&H00FFFFFF", "edge": "&H002020E0", "border": 3, "outline": 14,
                      "shadow": 0},
    "sleek": {"scale": 1.3, "fill": "&H00FFFFFF", "edge": "&H40000000", "border": 1, "outline": 2,
              "shadow": 4},
}
CAPTION_STYLES = ("phrase", *WORD_STYLES)
WORD_Y = 0.5            # a one-word cue's baseline: the middle of the frame, where the eye already is
_TRIM = "\"'“”‘’,.;:—–-…()"
# A Devanagari letter body is about two thirds the height of a Latin capital at the same size,
# so a Hindi caption at the English size read as a smaller one. 1.4 brings the body to 0.82 of a
# capital while the vowel signs above and below keep the whole word near the English height.
DEVANAGARI_SCALE = 1.4


def _script_scale(words: list[dict]) -> float:
    return DEVANAGARI_SCALE if any("ऀ" <= ch <= "ॿ" for w in words for ch in str(w["word"])) else 1.0


def build_word_cues(words: list[dict], spec: PlatformSpec, style: str) -> list[dict]:
    """One cue per spoken word, held until the next word starts unless a pause ends it,
    so the screen never blinks empty mid-sentence."""
    size = math.ceil(caption_font_px(spec.width) * WORD_STYLES[style]["scale"] * _script_scale(words))
    words = [w for w in words if str(w["word"]).strip(_TRIM + " ")]
    cues = []
    for i, w in enumerate(words):
        end = w["end"]
        if i + 1 < len(words) and words[i + 1]["start"] - w["end"] <= MAX_GAP_S:
            end = words[i + 1]["start"]
        text = str(w["word"]).strip().strip(_TRIM).upper()
        cues.append({"start": w["start"], "end": max(end, w["start"] + 0.05), "lines": [text],
                     "size_px": size, "y_frac": WORD_Y, "style": style,
                     "words": [{"word": text, "start": w["start"]}]})
    return cues


#: The motion format's captions sit where its references put them (`style_ref.json`), measured as the
#: fraction of the frame's height at the cue's bottom edge.
PLACE_Y = {"top": 0.22, "center": 0.56, "lower_third": 0.8}


def _cased(word: str, how: str) -> str:
    return word.upper() if how == "upper" else word[:1].upper() + word[1:] if how == "title" else word


def off_screen_words(words: list[dict], shots: list[dict]) -> list[dict]:
    """The words a caption must carry: those not already on screen as a kinetic-text graphic."""
    shown = [(s["start_ms"] / 1000, s["end_ms"] / 1000) for s in shots
             if s.get("motion") == "graphic" and (s.get("graphic") or {}).get("type") == "kinetic_text"]
    return [w for w in words if not any(a <= w["start"] < b for a, b in shown)]


def build_style_cues(words: list[dict], spec: PlatformSpec, look: dict) -> list[dict]:
    """The motion format's cues: `words_per_cue` words at a time, cut early at a sentence end or a
    pause, in the style's case and place. Devanagari has no case and keeps its own."""
    size = math.ceil(caption_font_px(spec.width) * 1.25 * _script_scale(words))
    usable = spec.width * (1 - spec.caption_safe_area.get("left", 0.05) - spec.caption_safe_area.get("right", 0.05))
    max_chars = max(8, int(usable / (GLYPH_WIDTH * size)))
    y_frac = PLACE_Y.get(look["caption_place"], 1 - spec.caption_safe_area.get("bottom", 0.1) - 0.02)
    words = [w for w in words if str(w["word"]).strip(_TRIM + " ")]
    groups: list[list[dict]] = []
    for i, w in enumerate(words):
        if (not groups or len(groups[-1]) >= look["words_per_cue"] or w["start"] - words[i - 1]["end"] > MAX_GAP_S
                or str(words[i - 1]["word"]).rstrip().endswith(SENTENCE_END)):
            groups.append([])
        groups[-1].append(w)
    cues = []
    for g in groups:
        tokens = [_cased(str(w["word"]).strip(), look["caption_case"]) for w in g]
        cues.append({"start": g[0]["start"], "end": g[-1]["end"], "size_px": size, "y_frac": y_frac,
                     "lines": _two_lines(tokens, max_chars) or [" ".join(tokens)], "style": "motion",
                     "words": [{"word": tok, "start": w["start"]} for tok, w in zip(tokens, g)]})
    return cues


def ass_colour(hex_colour: str) -> str:
    """#rrggbb as ASS's &H00BBGGRR."""
    r, g, b = hex_colour[1:3], hex_colour[3:5], hex_colour[5:7]
    return f"&H00{b}{g}{r}".upper()


def build_cues(words: list[dict], spec: PlatformSpec, *, font_px: int | None = None) -> list[dict]:
    """Group aligned words into cues of at most two lines inside the safe area."""
    size = font_px or math.ceil(caption_font_px(spec.width) * _script_scale(words))
    safe = spec.caption_safe_area
    usable = spec.width * (1 - safe.get("left", 0.05) - safe.get("right", 0.05))
    max_chars = max(8, int(usable / (GLYPH_WIDTH * size)))
    y_frac = 1 - safe.get("bottom", 0.1) - 0.02
    words = [w for w in words if str(w["word"]).strip()]
    cues = []
    for phrase in _phrases(words):
        for part in _split(phrase, max_chars):
            lines = _two_lines([str(w["word"]).strip() for w in part], max_chars) \
                or [str(w["word"]).strip() for w in part][:2]
            cues.append({"start": part[0]["start"], "end": part[-1]["end"], "lines": lines,
                         "size_px": size, "y_frac": y_frac,
                         "words": [{"word": str(w["word"]).strip(), "start": w["start"]}
                                   for w in part]})
    return cues


def _ts(seconds: float) -> str:
    cs = max(0, round(seconds * 100))
    h, rem = divmod(cs, 360000)
    m, rem = divmod(rem, 6000)
    s, cs = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")")


# The word being spoken is drawn in gold (#FFD700; ASS colours are &HBBGGRR&): the
# eye follows the voice, the way short-form captions are read.
HIGHLIGHT = r"\c&H00D7FF&"


def _events(c: dict, highlight: str | None) -> list[tuple[float, float, str]]:
    """One event per spoken word, each the whole cue with that word coloured. The
    cue's text and line break are unchanged, so the frame never reflows mid-cue.
    A cue whose words do not rebuild its lines exactly is burned static."""
    lines, words = c["lines"], c.get("words") or []
    tokens = [w["word"] for w in words]
    brk = next((i for i in range(1, len(tokens) + 1) if " ".join(tokens[:i]) == lines[0]), None)
    if not highlight or brk is None or " ".join(tokens) != " ".join(lines):
        return [(c["start"], c["end"], r"\N".join(_escape(ln) for ln in lines))]
    out = []
    for k, w in enumerate(words):
        marked = [f"{{{highlight}}}{_escape(t)}{{\\r}}" if j == k else _escape(t)
                  for j, t in enumerate(tokens)]
        text = " ".join(marked[:brk]) + (r"\N" + " ".join(marked[brk:]) if brk < len(marked) else "")
        end = words[k + 1]["start"] if k + 1 < len(words) else c["end"]
        out.append((w["start"], end, text))
    return out


def write_ass(cues: list[dict], spec: PlatformSpec, out: Path, *, font: str = "DejaVu Sans",
              highlight: str | None = HIGHLIGHT, style: str = "phrase", look: dict | None = None) -> Path:
    size = cues[0]["size_px"] if cues else math.ceil(56 * spec.width / 1080)
    margin_v = round(spec.height * (1 - (cues[0]["y_frac"] if cues else 0.88)))
    margin_h = round(spec.width * spec.caption_safe_area.get("left", 0.05))
    word_look = WORD_STYLES.get(style)
    if look is not None:        # the motion format: the style's own text, outline and accent colours
        fill, edge = ass_colour(look["text"]), ass_colour(look["background"])
        highlight = rf"\c{ass_colour(look['accent'])}&" if look["highlight_word"] else None
        line = (f"Style: Cap,{font},{size},{fill},{fill},{edge},&H80000000,"
                f"-1,0,0,0,100,100,0,0,1,{max(3, size // 14)},0,2,{margin_h},{margin_h},{margin_v},1\n\n")
    elif word_look is None:
        line = (f"Style: Cap,{font},{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,"
                f"-1,0,0,0,100,100,0,0,1,{max(3, size // 18)},2,2,{margin_h},{margin_h},{margin_v},1\n\n")
    else:
        highlight = None        # one word on screen: nothing to pick out
        line = (f"Style: Cap,{font},{size},{word_look['fill']},{word_look['fill']},{word_look['edge']},{word_look['edge']},"
                f"-1,0,0,0,100,100,0,0,{word_look['border']},{word_look['outline']},{word_look['shadow']},2,"
                f"{margin_h},{margin_h},{margin_v},1\n\n")
    head = (
        "[Script Info]\nScriptType: v4.00+\n"
        f"PlayResX: {spec.width}\nPlayResY: {spec.height}\nWrapStyle: 2\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour,"
        " BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle,"
        " BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"{line}"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    body = "".join(
        f"Dialogue: 0,{_ts(start)},{_ts(end)},Cap,,0,0,0,,{text}\n"
        for c in cues for start, end, text in _events(c, highlight)
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(head + body, encoding="utf-8")
    return out


def burn_captions(video: Path, words: list[dict], out: Path, *, spec: PlatformSpec,
                  font: str = "DejaVu Sans", style: str = "phrase",
                  font_px: int | None = None, look: dict | None = None) -> tuple[Path, list[dict]]:
    """Burn word-timed captions into `video`. Returns the output and the cues burned,
    so the caller can run `check_captions` on exactly what reached the frame.
    `font_px` overrides a phrase cue's size (a short reads on a phone: `render/shorts.py`).
    `look`, the motion format's style (`graphic_style.json`), replaces `style` with its own cues."""
    if style not in CAPTION_STYLES:
        raise ValueError(f"caption style {style!r} is unknown — choose from {', '.join(CAPTION_STYLES)}")
    cues = (build_style_cues(words, spec, look) if look is not None
            else build_cues(words, spec, font_px=font_px) if style == "phrase" else build_word_cues(words, spec, style))
    ass = write_ass(cues, spec, out.with_suffix(".ass"), font=font, style=style, look=look)
    out.parent.mkdir(parents=True, exist_ok=True)
    # The filter argument is a path inside a filtergraph: colons and quotes must be
    # escaped, or a path with either silently loses its captions. Complex shaping (HarfBuzz)
    # places Devanagari vowel signs correctly; the default shaper drew "क्रेडिट" as "क्रेडटि".
    arg = str(ass.resolve()).replace("\\", "\\\\").replace(":", r"\:").replace("'", r"\'")
    proc = subprocess.run(
        FFMPEG + ["-i", str(video), "-vf", f"ass='{arg}':shaping=complex",
                  "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                  "-pix_fmt", "yuv420p", "-c:a", "copy", str(out)],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"caption burn failed for {video}: {proc.stderr.strip()[-300:]}")
    return out, cues
