"""The upgrade watch's sign-in-free half: what the newest Hugging Face sweep found that the last one did not.

`scripts/architect-watch.sh` runs `scripts/hf_sweep.py` and then this, before `claude -p`, so every timer
run leaves `docs/architect/sweep-<date>.md` even when the agent cannot sign in (every run from
2026-12-17 to 12-24 failed on that and left nothing). It lists, per studio role, the models in the
sweep's `worth_a_look` that the previous sweep did not have, with the sweep's own cheap flags. It reads
no model card and judges nothing: that stays studio-scout's job. New GitHub repositories (by topic and
by lab organisation) and new releases of the runners the studio uses are listed after the models.

Only the newest sweep and watch reports stay in docs/architect, where `studio doctor` and the scout
read them; each run moves the older ones to docs/archive/architect. Stdlib only.

Usage: python scripts/sweep_digest.py [<data/architect> <docs/architect> [<docs/archive/architect>]]
       python scripts/sweep_digest.py --archive-watch   (after the scout writes its report)
"""
from __future__ import annotations

import json
import shutil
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


def _cell(text) -> str:
    return " ".join(str(text or "").split()).replace("|", "/")


def archive_older(docs: Path, archive: Path, pattern: str) -> list[Path]:
    """Move every report matching `pattern` but the newest (by its dated name) from `docs` to `archive`."""
    reports = sorted(docs.glob(pattern))
    moved = []
    for old in reports[:-1]:
        archive.mkdir(parents=True, exist_ok=True)
        moved.append(Path(shutil.move(str(old), archive / old.name)))
    return moved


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
    gh, gh_before = cur.get("github") or {}, set()
    if old:
        gh_before = {r["id"] for r in (json.loads(old.read_text()).get("github") or {}).get("repos", [])}
    # A topic repo must declare a known open licence: GitHub topics draw star-farmed repos with no licence
    # (on 2026-12-30, about twenty "Windows plugin" repos at ~700 stars, all made the same day). A lab's own
    # organisation is trusted whatever its licence field says; the scout reads the licence itself.
    unseen = [r for r in gh.get("repos", []) if r["id"] not in gh_before and not r.get("known")]
    repos = [r for r in unseen if r.get("licence_flag") == "ok"
             or (str(r.get("why", "")).startswith("org:") and r.get("licence_flag") != "nc")]
    left_out = len(unseen) - len(repos)
    if repos:
        out += ["## GitHub: new repositories", "", "| Repository | Found by | Stars | Licence | Created | What it says |",
                "|---|---|---|---|---|---|"]
        out += [f"| [{r['id']}]({r.get('url', '')}) | {r.get('why')} | {r.get('stars')} | {r.get('licence')} "
                f"({r.get('licence_flag')}) | {r.get('created')} | {_cell(r.get('description'))} |" for r in repos]
        out.append("")
    if left_out:
        out += [f"{left_out} more new topic repositories were left out: non-commercial, or no known licence "
                "(most such repos are star-farmed and may carry malware; never clone one).", ""]
    if gh.get("releases"):
        out += ["## Releases of tools the studio runs", ""]
        out += [f"- {r['repo']} [{r.get('tag')}]({r.get('url', '')}), {r.get('published')}" for r in gh["releases"]]
        out.append("")
    if cur.get("papers"):
        out += ["## Papers", ""] + [f"- [{p.get('title')}]({p.get('url', '')})" for p in cur["papers"]] + [""]
    if cur.get("errors"):
        out += ["## Errors", ""] + [f"- {e}" for e in cur["errors"]] + [""]
    return "\n".join(out).rstrip() + "\n"


def main(data: Path = ROOT / "data" / "architect", docs: Path = ROOT / "docs" / "architect",
         archive: Path = ROOT / "docs" / "archive" / "architect") -> Path | None:
    sweeps = _sweeps(data)
    if not sweeps:
        return None
    new, old = sweeps[-1], (sweeps[-2] if len(sweeps) > 1 else None)
    docs.mkdir(parents=True, exist_ok=True)
    dest = docs / f"sweep-{json.loads(new.read_text())['date']}.md"
    dest.write_text(digest(new, old), encoding="utf-8")
    archive_older(docs, archive, "sweep-*.md")
    return dest


if __name__ == "__main__":
    if sys.argv[1:] == ["--archive-watch"]:
        moved = archive_older(ROOT / "docs" / "architect", ROOT / "docs" / "archive" / "architect", "watch-*.md")
        sys.stdout.write(f"archived {len(moved)} watch reports\n")
        sys.exit(0)
    args = [Path(a) for a in sys.argv[1:4]]
    written = main(*args) if len(args) >= 2 else main()
    sys.stdout.write(f"{written or 'no sweep found'}\n")
