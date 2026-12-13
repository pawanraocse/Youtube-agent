"""What helps a finished video find and keep its audience, for any channel.

YouTube recommends what viewers click and then keep watching. Those two numbers are earned
by the packaging (title and thumbnail) and the opening seconds, and both are learned from
what the last videos did. This module holds the deterministic half: facts a machine can
compute or check. The judgement half (which title, why viewers left) stays with the agents.

- `chapters`: description timestamps from the voice timeline, by YouTube's rules.
- `hook_findings`: the opening, measured: speech starts at once, and no greeting.
- `next_publish_at`: the next scheduled slot in the channel's time zone.
- `ass_to_srt`: the burned-in captions as a caption track YouTube can index and translate.
- `retention_summary`: where viewers left, mapped to the words on screen at that moment.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from studio.checks import Finding

#: YouTube Help 9884579: the first timestamp is 00:00, at least three, each at least 10 s.
CHAPTER_MIN_S = 10.0
CHAPTER_MIN_COUNT = 3
#: Speech must start within this many seconds: a silent or logo opening loses the swipe.
HOOK_ONSET_S = {"long": 1.0, "short": 0.5}
#: The point a video's hook is judged at, in seconds: the first 30 s of a long video, the
#: first 3 s of a Short (where the swipe happens).
HOOK_AT_S = {"long": 30.0, "short": 3.0}
#: A scheduled upload never goes out sooner than this, so a slow upload cannot miss its slot.
SCHEDULE_LEAD = timedelta(minutes=30)


def clock(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60:02d}:{s % 60:02d}"


def chapters(timeline: list[dict], titles: dict[str, str]) -> tuple[str, list[str]]:
    """The description's chapter block ("00:00 title" lines) from the voice timeline: one
    chapter per titled beat, starting at the beat's first line. A chapter shorter than
    10 s is folded into the one before it. Returns ("", reasons) when YouTube's rules
    cannot be met, so no broken chapter list is ever published."""
    if not timeline or not titles:
        return "", ["no chapter titles in the publish plan"] if timeline else ["no voice timeline"]
    starts: list[tuple[float, str]] = []
    seen: set[str] = set()
    for line in timeline:
        beat = line.get("beat_id")
        if beat in seen:
            continue
        seen.add(beat)
        if titles.get(beat):
            starts.append((line["start_ms"] / 1000, titles[beat].strip()))
    end = max(x["end_ms"] for x in timeline) / 1000
    problems = []
    kept: list[tuple[float, str]] = []
    for i, (at, title) in enumerate(starts):
        at = 0.0 if not kept else at
        if kept and at - kept[-1][0] < CHAPTER_MIN_S:
            problems.append(f"{title!r} starts {at - kept[-1][0]:.1f} s after the chapter before; folded into it")
            continue
        kept.append((at, title))
    while len(kept) > 1 and end - kept[-1][0] < CHAPTER_MIN_S:
        problems.append(f"{kept[-1][1]!r} runs {end - kept[-1][0]:.1f} s to the end; folded into the one before")
        kept.pop()
    if len(kept) < CHAPTER_MIN_COUNT:
        return "", problems + [f"{len(kept)} chapters; YouTube needs at least {CHAPTER_MIN_COUNT}"]
    return "\n".join(f"{clock(at)} {title}" for at, title in kept), problems


#: Openings that spend the first seconds on a greeting instead of the story, in the
#: languages the studio writes. Matched in the first line only.
GREETINGS = ("welcome back", "welcome to", "hey guys", "hi everyone", "hello everyone", "in today's video",
             "in this video", "don't forget to subscribe",
             "नमस्ते दोस्तों", "नमस्कार दोस्तों", "हेलो दोस्तों", "हैलो दोस्तों", "स्वागत है",
             "आज के इस वीडियो में", "आज के वीडियो में", "इस वीडियो में", "चैनल को सब्सक्राइब")


def hook_findings(timeline: list[dict], kind: str) -> list[Finding]:
    """The opening, measured from the voice timeline. Warnings: a reason to look, not a block."""
    if not timeline:
        return [Finding("hook", "no voice timeline to measure the opening from", warn=True)]
    first = min(timeline, key=lambda x: x["start_ms"])
    out = []
    onset = first["start_ms"] / 1000
    if onset > HOOK_ONSET_S[kind]:
        out.append(Finding("hook", f"speech starts at {onset:.1f} s; open on a line within "
                           f"{HOOK_ONSET_S[kind]:.1f} s", warn=True))
    text = first.get("text", "").lower()
    hit = next((g for g in GREETINGS if g in text), None)
    if hit:
        out.append(Finding("hook", f"the first line opens on a greeting ({hit!r}); open on the problem", warn=True))
    return out


def next_publish_at(at: str, tz: str, now: datetime | None = None) -> str:
    """The next `at` (HH:MM in `tz`) at least SCHEDULE_LEAD from now, as UTC ISO 8601."""
    zone = ZoneInfo(tz)
    now = (now or datetime.now(timezone.utc)).astimezone(zone)
    hh, mm = (int(x) for x in at.split(":"))
    slot = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if slot < now + SCHEDULE_LEAD:
        slot += timedelta(days=1)
    return slot.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ass_time(t: str) -> float:
    h, m, s = t.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def ass_cues(ass: str) -> list[tuple[float, float, str]]:
    """(start, end, text) per caption, from a burned-in .ass. The studio's captions light
    each word in turn, one Dialogue per word; those are merged back into one cue per line."""
    cues: list[tuple[float, float, str]] = []
    for line in ass.splitlines():
        if not line.startswith("Dialogue:"):
            continue
        parts = line.split(",", 9)
        text = re.sub(r"\{[^}]*\}", "", parts[9]).replace("\\N", "\n").replace("\\n", "\n").strip()
        start, end = _ass_time(parts[1]), _ass_time(parts[2])
        if not text:
            continue
        if cues and cues[-1][2] == text and start - cues[-1][1] < 0.05:
            cues[-1] = (cues[-1][0], end, text)
        else:
            cues.append((start, end, text))
    return cues


def ass_to_srt(ass: str) -> str:
    def stamp(t: float) -> str:
        ms = round(t * 1000)
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    return "\n".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{text}\n"
                     for i, (a, b, text) in enumerate(ass_cues(ass), 1))


def _said_at(cues: list[tuple[float, float, str]], t: float) -> str:
    near = min(cues, key=lambda c: 0 if c[0] <= t <= c[1] else min(abs(c[0] - t), abs(c[1] - t)), default=None)
    return near[2].replace("\n", " ") if near else ""


def retention_summary(curve: list[tuple[float, float]], seconds: float, kind: str,
                      cues: list[tuple[float, float, str]], top: int = 3) -> dict:
    """Facts from YouTube's audience-retention curve, [(elapsedVideoTimeRatio, audienceWatchRatio)]:
    the share still watching at the hook point and at the end, and the `top` steepest drops,
    each with the words on screen when it happened. A Short's ratio can pass 1 (replays)."""
    curve = sorted(curve)
    if len(curve) < 2:
        return {"points": len(curve)}

    def at(t: float) -> float:
        r = t / seconds
        for (r0, w0), (r1, w1) in zip(curve, curve[1:]):
            if r0 <= r <= r1:
                return w0 + (w1 - w0) * (r - r0) / ((r1 - r0) or 1)
        return curve[-1][1] if r > curve[-1][0] else curve[0][1]

    steps = [(r0, r1, w0 - w1) for (r0, w0), (r1, w1) in zip(curve, curve[1:])]
    worst = sorted((s for s in steps if s[2] > 0), key=lambda s: -s[2])[:top]
    hook_t = min(HOOK_AT_S[kind], seconds)
    return {
        "hook_at": clock(hook_t), "kept_at_hook": round(at(hook_t), 3), "kept_at_end": round(curve[-1][1], 3),
        "drops": [{"at": clock(r0 * seconds), "lost": round(d, 3), "on_screen": _said_at(cues, (r0 + r1) / 2 * seconds)}
                  for r0, r1, d in sorted(worst)],
    }
