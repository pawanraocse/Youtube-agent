"""D-5 (TODO A2, B3, B4): objective packaging and script rules, run when B1 and B3 are
ingested. Only rules a machine can decide without taste live here; craft stays with the
writer and the critic.
"""

from __future__ import annotations

import re

from studio.checks import Finding
from studio.core.config import Format

TITLE_MAX = 100        # YouTube refuses longer
TITLE_SEARCH = 60      # desktop search truncates after this
WPM = 150              # planning rate; MockTTS measures 156, Kokoro is not yet measured
LENGTH_SLACK = 0.15    # a script within 15 % of the format's band passes
FILLER = {"a", "an", "the", "of", "to", "in", "on", "and", "or", "for", "is", "are", "was", "it",
          "this", "that", "with", "how", "why", "what", "who", "when", "your", "you", "we", "our"}
#: Openings that spend the first seconds on nothing (TODO B3). Matched in the first two chunks.
BANNED_OPENINGS = ("before we get started", "before we begin", "welcome back", "welcome to",
                   "subscribe", "hit the bell", "smash that", "hey guys", "hi everyone",
                   "hello everyone", "my name is", "in today's video", "in this video",
                   # Hindi: the same greetings, as written in Devanagari scripts.
                   "नमस्ते दोस्तों", "नमस्कार दोस्तों", "हेलो दोस्तों", "हैलो दोस्तों", "स्वागत है",
                   "आज के इस वीडियो में", "आज के वीडियो में", "इस वीडियो में", "चैनल को सब्सक्राइब")


#: Hype words (TODO A4). A warning, never a block: "secret" can be literally true.
HYPE = ("amazing", "insane", "ultimate", "secret", "shocking", "unbelievable", "incredible",
        "mind-blowing", "epic", "crazy", "jaw-dropping", "game-changer", "game-changing",
        "you won't believe", "must-see", "life-changing", "revolutionary")


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def check_packaging(p: dict) -> list[Finding]:
    titles = p.get("titles", [])
    out = [Finding("title", f"{len(t)} characters, limit is {TITLE_MAX}: {t[:40]!r}…")
           for t in titles if len(t) > TITLE_MAX]
    if titles and min(len(t) for t in titles) > TITLE_SEARCH:
        out.append(Finding("title", f"no title fits {TITLE_SEARCH} characters; search cuts the rest"))
    for t in titles:
        shouting = [w for w in re.findall(r"[A-Za-z]{3,}", t) if w.isupper()]
        if len(shouting) > 2:
            out.append(Finding("title", f"{len(shouting)} all-caps words in {t!r}; at most 2"))
    thumb = (p.get("thumbnail_text") or "").strip()
    if not thumb:
        out.append(Finding("thumbnail_text", "missing — the three words or fewer printed on the thumbnail"))
    else:
        if len(thumb.split()) > 3:
            out.append(Finding("thumbnail_text", f"{len(thumb.split())} words, limit is 3"))
        shared = sorted((set(_words(thumb)) & set(_words(titles[0] if titles else ""))) - FILLER)
        if shared:
            out.append(Finding("thumbnail_text", f"repeats the lead title ({', '.join(shared)}); "
                               "different words, same promise"))
    for where, text in [*((f"title {i}", t) for i, t in enumerate(titles)), ("thumbnail_text", thumb)]:
        hits = [h for h in HYPE if re.search(rf"(?<![a-z]){re.escape(h)}(?![a-z])", text.lower())]
        if hits:
            out.append(Finding("hype", f"{where} uses {', '.join(hits)}; a number, name or date "
                               "says more", warn=True))
    return out


def check_opening(script_chunks: list[dict]) -> list[Finding]:
    head = " ".join(c.get("text", "") for c in script_chunks[:2]).lower()
    hits = [b for b in BANNED_OPENINGS if b in head]
    return [Finding("opening", f"the first lines spend the hook on {hits[0]!r}; open on the story")] if hits else []


def check_script_length(script_chunks: list[dict], fmt: Format) -> list[Finding]:
    words = sum(len(c.get("text", "").split()) for c in script_chunks)
    lo, hi = fmt.length_minutes
    floor, ceiling = lo * WPM * (1 - LENGTH_SLACK), hi * WPM * (1 + LENGTH_SLACK)
    if floor <= words <= ceiling:
        return []
    return [Finding("length", f"{words} words is about {words / WPM:.1f} min at {WPM} wpm; "
                    f"{fmt.name} runs {lo}–{hi} min ({floor:.0f}–{ceiling:.0f} words)")]
