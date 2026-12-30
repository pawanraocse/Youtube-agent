"""Shot planning: the storyboard timed against the voice-over, and the one place an
image prompt is assembled. Pure functions — no I/O, no providers — so the timing
rules and the appearance rule are tested without rendering anything.
"""

from __future__ import annotations

CAMERAS = ["push_in", "pan_right", "pull_out", "pan_left", "tilt_up", "drift", "tilt_down"]
FRAMING = {"establishing": "establishing shot, vast scale, distant figures",
           "wide": "wide shot, full figures in their setting", "medium": "medium shot, waist up",
           "close": "close-up on the face, shallow depth of field",
           # "insert" in the prompt drew inset panels: a collage with white gutters (A/B, real run)
           "insert": "extreme close-up detail filling the whole frame"}
# A shot that casts no one is framed on its setting: "close-up on the face" with no
# character drew a stranger who reads as a second presenter, and an unchecked face.
SCENE_FRAMING = {**FRAMING, "wide": "wide shot of the setting", "medium": "medium shot of the setting",
                 "close": "close detail shot, shallow depth of field"}
NO_FACES = "No person's face in frame; any people are small distant figures or seen from behind"


CLAUSE_END = (",", ";", ":", "—", "–")
MIN_SHOT_MS = 600


#: Motions drawn by code from a spec, never imagined by a model: one clip per planned shot.
DRAWN_IN_CODE = ("chart", "drawn", "graphic")
#: The graphic types that show a picture: with no supplied image, B6 draws the shot's prompt as it.
GRAPHIC_STILLS = ("still_overlay", "map")


def graphic_still(shot: dict) -> bool:
    """A graphic shot whose picture the image model draws from the shot's prompt."""
    g = shot.get("graphic") or {}
    return shot.get("motion") == "graphic" and g.get("type") in GRAPHIC_STILLS and not g.get("image")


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
            # A chart, or a drawn cutaway, animates its whole span as one clip: splitting
            # it would restart the bars growing (or the drawing) mid-sentence.
            limit = (4000 if plan.get("motion") == "aivideo"
                     else (p_end - p_start) if plan.get("motion") in DRAWN_IN_CODE else max_ms)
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
                              "drawn": plan.get("drawn"), "graphic": plan.get("graphic"),
                              # V-1: the join into the planned shot; its later splits are cuts.
                              "transition": plan.get("transition", "cut") if k == 0 else "cut",
                              "ambience": plan.get("ambience") or board.get("ambience") or "none",
                              "still_key": f"{ci}.{pi}",
                              # best-of-N for a presenter shot: a new seed, read by `_present`
                              **({"take": plan["take"]} if plan.get("take") else {})})
                idx += 1
    return _snap_to_clauses(shots, words or [], max_ms) if words else shots


def slideshow_risk(shots: list[dict]) -> float:
    """F-5: the share of runtime that is a still with no camera move, a supplied asset shown
    flat. Ken Burns, parallax and AI clips all move, so they do not count. A number to report;
    the threshold that blocks LOCK 3 is the operator's decision."""
    total = sum(s["end_ms"] - s["start_ms"] for s in shots)
    still = sum(s["end_ms"] - s["start_ms"] for s in shots if s.get("motion") == "asset")
    return still / total if total else 0.0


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
                else s["end_ms"] - s["start_ms"] if s["motion"] in DRAWN_IN_CODE else max_ms for s in g]
        cur, end = g[0]["start_ms"], g[-1]["end_ms"]
        for k in range(1, len(g)):
            rest = len(g) - k
            target = cur + (end - cur) / (rest + 1)
            fit = [(t, clause) for t, clause in gaps
                   if cur + MIN_SHOT_MS <= t <= cur + caps[k - 1]
                   and MIN_SHOT_MS * rest <= end - t <= sum(caps[k:])]
            # A clause gap wins only near the even split: a comma 1.5 s early once left
            # a 0.66 s flash cut and moved the picture off its words (EP02 shot 44).
            near = (end - cur) / (rest + 1) / 2
            pick = (min((t for t, c in fit if c and abs(t - target) <= near), key=lambda t: abs(t - target), default=None)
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
# Shots ask for the clean frame without naming lettering: in an A/B on the real run the
# NO_TEXT list drew watermarks and captions on 3 of 6 stills, this drew them on none.
# NO_TEXT stays on the reference portraits, whose prompt (and so whose face) must not move.
CLEAN_FRAME = "One single continuous full-frame image, plain unmarked surfaces"


def appearance(character: dict) -> str:
    """What a character looks like: the canon without its `setting`. A setting is where a shot
    stands, not who is in it. In the portrait it was drawn behind the face ("a large wall map"),
    and every shot conditioned on that portrait copied the map, its lettering, and at times a
    second copy of the person."""
    return ", ".join(v for k, v in character.get("canon", {}).items() if k != "setting")


def on_screen(shot: dict, cast: dict[str, dict], props: bool = False) -> list[str]:
    """The registered ids a shot names: its people, or with `props=True` its recurring objects."""
    return [c for c in shot.get("character_ids", []) if c in cast and (cast[c].get("role") == "prop") == props]


def compose(style: str, shot: dict, cast: dict[str, dict]) -> str:
    """The only place a prompt is assembled. Appearance comes from the registry, for a
    recurring prop as for a person, so the storyboard never describes either."""
    people = "; ".join(appearance(cast[c]) for c in on_screen(shot, cast))
    things = "; ".join(appearance(cast[c]) for c in on_screen(shot, cast, props=True))
    framing = FRAMING if people else SCENE_FRAMING
    parts = [style, framing.get(shot.get("framing", "medium"), ""), shot["prompt"]]
    if things:
        parts.append(f"In frame, exactly as described — {things}")
    parts.append(f"On screen — {people}" if people else NO_FACES)
    return ". ".join([*(p for p in parts if p), CLEAN_FRAME]) + "."
