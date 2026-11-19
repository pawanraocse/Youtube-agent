"""Sound effects placed from the shot plan (A-4).

A whoosh rides each dissolve or dip, a click lands as a product screen (an `asset` shot)
comes up, and an impact lands on each AI hero clip. The rule reads only the shot plan, so
the same storyboard always places the same effects. Effects come from a hand-curated CC0
folder (`sfx/manifest.json`) and are opt-in per storyboard (`"sfx": true`), because not
every show wants them. Each effect sits at its manifest `gain_db`, under the voice and
not ducked, like the ambience bed it is layered with.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

from studio.core.config import FFMPEG, ROOT

SFX_LIBRARY = ROOT / "sfx" / "manifest.json"
TAGS = ("whoosh", "click", "impact")
ALLOWED = {"CC0-1.0", "PDM-1.0", "own work"}
WHOOSH_LEAD_MS = 250   # a whoosh starts a little before the cut, so its peak lands on it


def validate(manifest: Path) -> list[str]:
    """Every reason an effect in the manifest may not be used. Empty means usable."""
    if not manifest.exists():
        return [f"no sfx manifest at {manifest}"]
    problems, seen = [], set()
    for i, e in enumerate(json.loads(manifest.read_text()).get("sfx", [])):
        eid = e.get("id") or f"#{i}"
        if eid in seen:
            problems.append(f"{eid}: duplicate id")
        seen.add(eid)
        if e.get("licence") not in ALLOWED:
            problems.append(f"{eid}: licence {e.get('licence')!r} is not one of {sorted(ALLOWED)}")
        if not e.get("source"):
            problems.append(f"{eid}: no `source` URL")
        if e.get("tag") not in TAGS:
            problems.append(f"{eid}: tag {e.get('tag')!r} is not one of {list(TAGS)}")
        if not isinstance(e.get("gain_db"), (int, float)) or e["gain_db"] > 0:
            problems.append(f"{eid}: gain_db must be a number at or below 0")
        if not (manifest.parent / e.get("file", "")).is_file():
            problems.append(f"{eid}: file {e.get('file')!r} is missing")
    return problems


def cues(shots: list[dict]) -> list[tuple[str, int]]:
    """(tag, start_ms) per effect. Only the first piece of a planned shot gets one: the
    shot plan splits a long entry into several pieces that share a `still_key`."""
    out = []
    for i, s in enumerate(shots):
        if i and s.get("still_key") == shots[i - 1].get("still_key"):
            continue
        if i and s.get("transition", "cut") != "cut":
            out.append(("whoosh", max(s["start_ms"] - WHOOSH_LEAD_MS, 0)))
        if s.get("motion") == "asset":
            out.append(("click", s["start_ms"]))
        elif s.get("motion") == "aivideo":
            out.append(("impact", s["start_ms"]))
    return out


def sfx_track(shots: list[dict], duration_ms: int, out: Path, *, key: str = "",
              manifest: Path = SFX_LIBRARY) -> Path | None:
    """One stereo track of every cue, `duration_ms` long. None when no cue has an effect
    of its tag in the library. A library with any unusable entry is refused, not skipped."""
    problems = validate(manifest)
    if problems:
        raise ValueError("sfx library is not usable: " + "; ".join(problems))
    by_tag: dict[str, list[dict]] = {}
    for e in sorted(json.loads(manifest.read_text())["sfx"], key=lambda e: e["id"]):
        by_tag.setdefault(e["tag"], []).append(e)
    placed = []
    for n, (tag, at_ms) in enumerate(cues(shots)):
        pool = by_tag.get(tag)
        if pool:  # rotate through the tag's effects, the same way on every render
            placed.append((pool[int(hashlib.sha256(f"{key}:{n}".encode()).hexdigest(), 16) % len(pool)], at_ms))
    if not placed:
        return None
    inputs, chains = [], []
    for i, (e, at_ms) in enumerate(placed):
        inputs += ["-i", str(manifest.parent / e["file"])]
        chains.append(f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                      f"volume={e['gain_db']}dB,adelay={at_ms}|{at_ms}[s{i}]")
    mix = "".join(f"[s{i}]" for i in range(len(placed)))
    graph = ";".join(chains) + f";{mix}amix=inputs={len(placed)}:normalize=0:duration=longest," \
        f"apad,atrim=0:{duration_ms / 1000:.3f}[out]"
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(FFMPEG + [*inputs, "-filter_complex", graph, "-map", "[out]", "-ar", "48000", "-ac", "2",
                             str(out)], check=True, capture_output=True)
    return out


def layer(a: Path | None, b: Path | None, out: Path) -> Path | None:
    """Sum two beds (ambience and effects) into one, at their own levels."""
    if a is None or b is None:
        return a or b
    subprocess.run(FFMPEG + ["-i", str(a), "-i", str(b), "-filter_complex",
                             "[0:a][1:a]amix=inputs=2:normalize=0:duration=longest[out]",
                             "-map", "[out]", "-ar", "48000", "-ac", "2", str(out)],
                   check=True, capture_output=True)
    return out
