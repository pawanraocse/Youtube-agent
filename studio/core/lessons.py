"""The channel's lessons file: what its reviews found, read before the next prompt (Task 10).

Every B7E and B9Q review names its three worst problems with a fix each. Ingest records
them in `channels/<slug>/lessons.json`, one entry per episode and stage (a re-review
replaces its own entry), and the writer's and director's briefs carry the most recent, so
the next script and storyboard are written knowing what went wrong last time.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

#: How many recent entries a brief carries; older ones stay in the file.
RECENT = 12


def _path(episode_root: Path) -> Path:
    return Path(episode_root).parents[1] / "lessons.json"         # channels/<slug>/episodes/<EP>


def record(episode_root: Path, stage: str, worst: list[dict]) -> Path:
    path = _path(episode_root)
    entries = json.loads(path.read_text()) if path.exists() else []
    episode = Path(episode_root).name
    entries = [e for e in entries if (e["episode"], e["stage"]) != (episode, stage)]
    entries.append({"episode": episode, "stage": stage, "date": date.today().isoformat(),
                    "worst": worst})
    path.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    return path


def recent(episode_root: Path, n: int = RECENT) -> list[dict]:
    path = _path(episode_root)
    return json.loads(path.read_text())[-n:] if path.exists() else []
