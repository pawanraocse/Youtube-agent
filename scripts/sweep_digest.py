"""The upgrade watch's sign-in-free half: what the newest Hugging Face sweep found that the last one did not.

`scripts/architect-watch.sh` runs `scripts/hf_sweep.py` and then this, before `claude -p`, so every timer
run leaves `docs/architect/sweep-<date>.md` even when the agent cannot sign in (every run from
2026-12-17 to 12-24 failed on that and left nothing). It lists, per studio role, the models in the
sweep's `worth_a_look` that the previous sweep did not have, with the sweep's own cheap flags. It reads
no model card and judges nothing: that stays studio-scout's job. Stdlib only.

Usage: python scripts/sweep_digest.py [<data/architect> <docs/architect>]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
#: Pipeline tags a studio role reads, by role (ops/model-watch.yaml `roles`).
ROLES = {
    "hero_video / acted_scenes": ("image-to-video", "text-to-video", "video-to-video", "image-text-to-video"),
    "tts / voice": ("text-to-speech", "audio-to-audio"),
    "image": ("text-to-image", "image-to-image"),
    "joint and other media": ("any-to-any", "text-to-audio", "automatic-speech-recognition"),
}


def _sweeps(data: Path) -> list[Path]:
    return sorted(data.glob("hf-sweep-*.json")) if data.is_dir() else []


def digest(new: Path, old: Path | None) -> str:
    """The Markdown digest of sweep `new` against the earlier sweep `old` (None: no earlier one)."""
    cur = json.loads(new.read_text())
    before = {m["id"] for m in json.loads(old.read_text())["models"]} if old else set()
    by_id = {m["id"]: m for m in cur["models"]}
    fresh = [by_id[i] for i in cur["worth_a_look"] if i in by_id and i not in before]
    since = f"since the sweep of {json.loads(old.read_text())['date']}" if old else "(no earlier sweep to compare)"
    out = [f"# Hugging Face sweep, {cur['date']}", "",
           f"{len(fresh)} models worth a look are new {since}, out of {len(cur['models'])} swept; "
           f"{len(cur.get('errors', []))} errors. No agent has read these cards: the flags are the sweep's own "
           "(licence from the card's metadata, Q4 size estimated from the parameter count against the 8 GB card). "
           "studio-scout reads the cards on its next run (`/studio-architect watch`).", ""]
    for role, tags in ROLES.items():
        rows = [m for m in fresh if str(m.get("pipeline")) in tags]
        if not rows:
            continue
        out += [f"## {role}", "", "| Model | Pipeline | Licence | Params (B) | Q4 GB | Created |", "|---|---|---|---|---|---|"]
        for m in sorted(rows, key=lambda m: -(m.get("trending") or 0)):
            out.append(f"| [{m['id']}]({m.get('url', '')}) | {m.get('pipeline')} | {m.get('licence')} "
                       f"({m.get('licence_flag')}) | {m.get('params_b') or '?'} | {m.get('q4_gb') or '?'} | "
                       f"{str(m.get('created') or '')[:10]} |")
        out.append("")
    if cur.get("papers"):
        out += ["## Papers", ""] + [f"- [{p.get('title')}]({p.get('url', '')})" for p in cur["papers"]] + [""]
    if cur.get("errors"):
        out += ["## Errors", ""] + [f"- {e}" for e in cur["errors"]] + [""]
    return "\n".join(out).rstrip() + "\n"


def main(data: Path = ROOT / "data" / "architect", docs: Path = ROOT / "docs" / "architect") -> Path | None:
    sweeps = _sweeps(data)
    if not sweeps:
        return None
    new, old = sweeps[-1], (sweeps[-2] if len(sweeps) > 1 else None)
    docs.mkdir(parents=True, exist_ok=True)
    dest = docs / f"sweep-{json.loads(new.read_text())['date']}.md"
    dest.write_text(digest(new, old), encoding="utf-8")
    return dest


if __name__ == "__main__":
    args = [Path(a) for a in sys.argv[1:3]]
    written = main(*args) if len(args) == 2 else main()
    sys.stdout.write(f"{written or 'no sweep found'}\n")
