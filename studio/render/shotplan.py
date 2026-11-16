"""Shot planning: the storyboard timed against the voice-over, and the one place an
image prompt is assembled. Pure functions — no I/O, no providers — so the timing
rules and the appearance rule are tested without rendering anything.
"""

from __future__ import annotations

CAMERAS = ["push_in", "pan_right", "pull_out", "pan_left", "tilt_up", "drift", "tilt_down"]
FRAMING = {"establishing": "establishing shot, vast scale, distant figures",
           "wide": "wide shot, full figures in their setting", "medium": "medium shot, waist up",
           "close": "close-up on the face, shallow depth of field", "insert": "detail insert shot"}


CLAUSE_END = (",", ";", ":", "—", "–")
MIN_SHOT_MS = 600


def plan_shots(mean_shot_seconds_max: float, timeline: list[dict], board: dict,
               words: list[dict] | None = None) -> list[dict]:
    """Time the storyboard against the voice-over.

    A chunk's span runs to the next chunk's start, so authored pauses are picture
    time too. The span is divided among the chunk's storyboard shots, and any piece
    longer than the format's mean-shot cap is split again with a different camera
    move over the same still — a new angle on the cut costs nothing to render.
    """
    max_ms = int(mean_shot_seconds_max * 1000)
    by_chunk: dict[int, list[dict]] = {}
    for b in board["shots"]:
        by_chunk.setdefault(b["chunk"], []).append(b)
    shots, idx = [], 0
    for ci, seg in enumerate(timeline):
        seg_end = timeline[ci + 1]["start_ms"] if ci + 1 < len(timeline) else seg["end_ms"]
        planned = by_chunk.get(ci) or [{"chunk": ci, "prompt": seg["text"], "character_ids": [],
                                        "framing": "medium", "camera": "push_in", "motion": "kenburns"}]
        span = (seg_end - seg["start_ms"]) // len(planned)
        for pi, plan in enumerate(planned):
            p_start = seg["start_ms"] + pi * span
            p_end = seg_end if pi == len(planned) - 1 else p_start + span
            # AI clips are generated whole, up to five seconds; never split one.
            # Wan renders 49 frames (2 s) and may slow them 2x; a longer shot would hold.
            # A chart animates its whole span as one clip: splitting it would restart
            # the bars growing mid-sentence.
            limit = (4000 if plan.get("motion") == "aivideo"
                     else (p_end - p_start) if plan.get("motion") == "chart" else max_ms)
            n = max(1, -(-(p_end - p_start) // limit))
            step = (p_end - p_start) // n
            for k in range(n):
                start = p_start + k * step
                end = p_end if k == n - 1 else start + step
                cam = plan.get("camera", "push_in") if k == 0 else CAMERAS[(idx + k) % len(CAMERAS)]
                motion = plan.get("motion", "kenburns")
                shots.append({"idx": idx, "beat_id": seg["beat_id"], "start_ms": start, "end_ms": end,
                              "prompt": plan["prompt"], "character_ids": plan.get("character_ids", []),
                              "framing": plan.get("framing", "medium"), "camera": cam,
                              "motion": motion if k == 0 or motion != "aivideo" else "kenburns",
                              "asset": plan.get("asset"), "chart": plan.get("chart"),
                              "ambience": plan.get("ambience") or board.get("ambience") or "none",
                              "still_key": f"{ci}.{pi}"})
                idx += 1
    return _snap_to_clauses(shots, words or [], max_ms) if words else shots


def _snap_to_clauses(shots: list[dict], words: list[dict], max_ms: int) -> list[dict]:
    """REQ-025: re-place the cuts inside each chunk in the silences between words,
    taking a gap after a clause (comma, semicolon, colon, dash) wherever one keeps
    every piece feasible, and the nearest plain gap otherwise — so the picture
    changes where the voice draws breath, never mid-word. Chunk boundaries are
    sentence ends already and stay. No piece leaves its cap or drops under
    MIN_SHOT_MS; where nothing fits, the even split stands."""
    gaps = [((a["end"] + b["start"]) / 2 * 1000, str(a["word"]).endswith(CLAUSE_END))
            for a, b in zip(words, words[1:])]
    groups: list[list[dict]] = []
    for s in shots:
        if groups and groups[-1][0]["still_key"].split(".")[0] == s["still_key"].split(".")[0]:
            groups[-1].append(s)
        else:
            groups.append([s])
    for g in groups:
        caps = [4000 if s["motion"] == "aivideo"
                else s["end_ms"] - s["start_ms"] if s["motion"] == "chart" else max_ms for s in g]
        cur, end = g[0]["start_ms"], g[-1]["end_ms"]
        for k in range(1, len(g)):
            rest = len(g) - k
            target = cur + (end - cur) / (rest + 1)
            fit = [(t, clause) for t, clause in gaps
                   if cur + MIN_SHOT_MS <= t <= cur + caps[k - 1]
                   and MIN_SHOT_MS * rest <= end - t <= sum(caps[k:])]
            pick = (min((t for t, c in fit if c), key=lambda t: abs(t - target), default=None)
                    or min((t for t, _ in fit), key=lambda t: abs(t - target), default=None))
            if pick is None:
                # No word gap fits: keep the even split, but never past this piece's
                # cap or so late that the rest cannot fit theirs.
                lo = max(cur + MIN_SHOT_MS, end - sum(caps[k:]))
                hi = min(cur + caps[k - 1], end - MIN_SHOT_MS * rest)
                pick = min(max(g[k - 1]["end_ms"], lo), hi) if lo <= hi else g[k - 1]["end_ms"]
            g[k - 1]["end_ms"] = g[k]["start_ms"] = int(round(pick))
            cur = g[k]["start_ms"]
    return shots


# FLUX.2 [klein] is distilled and runs without classifier-free guidance, so a
# negative prompt does nothing: the only way to keep lettering out is to ask for
# its absence. Names are never sent for the same reason — a model given a name
# writes it on the picture (seen in the first real render: "THE NARRATER").
NO_TEXT = "No text, letters, captions, signs, logos or watermarks anywhere in the image"


def compose(style: str, shot: dict, cast: dict[str, dict]) -> str:
    """The only place a prompt is assembled. Appearance comes from the registry."""
    people = "; ".join(", ".join(cast[c].get("canon", {}).values())
                       for c in shot.get("character_ids", []) if c in cast)
    parts = [style, FRAMING.get(shot.get("framing", "medium"), ""), shot["prompt"]]
    if people:
        parts.append(f"On screen — {people}")
    return ". ".join([*(p for p in parts if p), NO_TEXT]) + "."
