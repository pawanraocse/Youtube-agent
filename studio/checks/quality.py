"""Measured scores for LOCK 2 and LOCK 3 (AUTONOMY-PLAN §3.2).

The picture and master gates used to record constants (88.0, 90.0). On an `auto`
channel the score decides whether the lock opens, so it is computed here from what
was measured: slideshow share, how well the heard voice matches the script, lip-sync
confidence on presenter shots, the host's identity against the reference portrait,
and the reviewing agent's score. Anything a real render did not measure is a finding,
not a pass: an unmeasured face is not a matching face.
"""

from __future__ import annotations

from studio.checks import Finding
from studio.core.config import ChannelPolicy

WER_LIMIT = 0.15
LIPSYNC_FLOOR = 0.6
IDENTITY_FLOOR = 0.75
# The shortest clip SyncNet can score (scripts/syncnet_score.py): a 16-frame window with
# 8 frames of offset search on each side is 32 frames at the scorer's 25 fps.
SYNCNET_MIN_MS = 1280


def mark_unmeasurable(lipsync: list[dict], shots: list[dict]) -> list[dict]:
    """The lip-sync log with each unscored shot that is shorter than SyncNet's window marked
    `measurable: False` with a reason. Decided from the shot's own length, so a shot long
    enough to score that came back unscored stays a LOCK 3 finding."""
    length = {s["idx"]: s["end_ms"] - s["start_ms"] for s in shots}
    out = []
    for e in lipsync:
        ms = length.get(e["idx"])
        if e.get("confidence") is None and ms is not None and ms < SYNCNET_MIN_MS:
            e = {**e, "measurable": False,
                 "reason": f"{ms} ms is shorter than SyncNet's {SYNCNET_MIN_MS} ms window "
                           "(16 frames plus 8 frames of offset search either side, at 25 fps)"}
        out.append(e)
    return out


def picture_score(slideshow_risk: float, review: dict | None) -> float:
    """100 for a picture that always moves, falling with the share of still images;
    capped by the editor's score when an editor reviewed it."""
    measured = round(100.0 * (1.0 - 0.5 * slideshow_risk), 1)
    return min(measured, float(review["score"])) if review else measured


def check_picture_quality(slideshow_risk: float, policy: ChannelPolicy) -> list[Finding]:
    if slideshow_risk > policy.max_slideshow_risk:
        return [Finding("slideshow", f"{slideshow_risk:.0%} of runtime is still images, over the channel's "
                                     f"{policy.max_slideshow_risk:.0%} limit")]
    return []


def check_text_gate(records: list[dict]) -> list[Finding]:
    """B6's text gate (`checks/text_gate.py`): a picture that kept lettering after every retake."""
    return [Finding("text", f"{r['kind']} for shots {r['shots']} still has text after {len(r['tried'])} takes; "
                            f"kept {r['kept']} (least text, {min(t['area'] for t in r['tried']):.2%} of the frame)")
            for r in records if not r["clean"]]


def master_measurements(voice_report: dict, lipsync: list[dict], identity: list[dict], *,
                        presenter_shots: int, real: bool, policy: ChannelPolicy
                        ) -> tuple[float, list[Finding]]:
    """(score, findings) from the measurements a master carries."""
    out: list[Finding] = []
    score = 100.0
    wers = voice_report.get("wer", [])
    measured = [w for w in wers if w is not None]
    if real and (not wers or len(measured) < len(wers)):
        out.append(Finding("asr", f"{len(wers) - len(measured)} of {len(wers)} lines have no heard-vs-written "
                                  "measurement"))
    if measured:
        mean = sum(measured) / len(measured)
        score -= 200 * mean
        bad = [i for i, w in enumerate(wers) if w is not None and w > WER_LIMIT]
        if bad:
            out.append(Finding("asr", f"{len(bad)} line(s) heard more than {WER_LIMIT:.0%} differently from "
                                      f"the script, first chunk {bad[0]} — likely mispronounced"))
    if presenter_shots:
        confs = [s.get("confidence") for s in lipsync]
        short = sum(s.get("measurable") is False for s in lipsync)
        unscored = sum(s.get("confidence") is None and s.get("measurable") is not False for s in lipsync)
        if len(lipsync) < presenter_shots or (real and unscored):
            out.append(Finding("lipsync", f"{presenter_shots} presenter shot(s), "
                                          f"{sum(c is not None for c in confs)} with a measured lip-sync"
                                          + (f", {short} too short to measure" if short else "")))
        low = [s["idx"] for s in lipsync if s.get("confidence") is not None and s["confidence"] < LIPSYNC_FLOOR]
        if low:
            out.append(Finding("lipsync", f"shots {low[:5]} lip-sync below {LIPSYNC_FLOOR}"))
        known = [c for c in confs if c is not None]
        if known:
            score -= 20 * (1 - min(known))
        if policy.require_identity_check:
            sims = [s.get("similarity") for s in identity]
            if real and (not identity or any(x is None for x in sims)):
                out.append(Finding("identity", "the host's face was not compared with the reference portrait "
                                               "(no licensed face-embedding model is wired)"))
            drift = [s["idx"] for s in identity if s.get("similarity") is not None
                     and s["similarity"] < IDENTITY_FLOOR]
            if drift:
                out.append(Finding("identity", f"shots {drift[:5]} drift from the host's reference face"))
    return round(max(score, 0.0), 1), out
