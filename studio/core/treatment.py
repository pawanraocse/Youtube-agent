"""A fresh treatment for every episode (Task 10, `09-LANDSCAPE.md` item 15).

The channel's look rules live in `channels/<slug>/STYLE.md` and are the same for every
episode. One example episode lives apart from them in `channels/<slug>/demo.json`
(`{"episode": ..., "treatment": {...}}`). The director's brief carries the rules in full but
only the path of the demo, so the treatment is written before the example is read. Ingest
then refuses a storyboard whose treatment matches the demo's in more than two of the six
aspects, which works against every episode coming out the same (item 12).
"""

from __future__ import annotations

import json
from pathlib import Path

from studio.checks import Finding
from studio.core.schemas import TREATMENT_ASPECTS

#: How many of the six aspects must differ from the demo.
MIN_DIFFERENT = 4


def _channel(episode_root: Path) -> Path:
    return Path(episode_root).parents[1]                          # channels/<slug>/episodes/<EP>


def style_rules(episode_root: Path) -> str | None:
    path = _channel(episode_root) / "STYLE.md"
    return path.read_text(encoding="utf-8") if path.exists() else None


def demo_path(episode_root: Path) -> Path | None:
    path = _channel(episode_root) / "demo.json"
    return path if path.exists() else None


def opening_of(shot: dict) -> str:
    motion = shot.get("motion", "kenburns")
    return "host" if motion == "presenter" else "cutaway" if motion in ("drawn", "chart") else "picture"


def check(storyboard: dict, episode_root: Path) -> list[Finding]:
    path = demo_path(episode_root)
    if path is None:
        return []
    demo = json.loads(path.read_text())
    if demo.get("episode") == Path(episode_root).name:
        return []                                                  # the demo episode itself
    treatment = storyboard.get("treatment")
    if not treatment:
        return [Finding("treatment", "this channel has a demo, so the storyboard must carry a treatment "
                                     "written before reading it")]
    found = []
    same = [a for a in TREATMENT_ASPECTS if treatment[a] == demo["treatment"][a]]
    if len(TREATMENT_ASPECTS) - len(same) < MIN_DIFFERENT:
        found.append(Finding("treatment", f"the treatment matches the demo ({demo.get('episode')}) in "
                                          f"{', '.join(same)}; change at least "
                                          f"{MIN_DIFFERENT - len(TREATMENT_ASPECTS) + len(same)} of them"))
    first = opening_of(storyboard["shots"][0])
    if treatment["opening"] != first:
        found.append(Finding("treatment", f"the treatment opens on {treatment['opening']!r} but shot 0 is "
                                          f"{first!r}"))
    return found
