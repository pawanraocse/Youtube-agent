"""Rank takes of one presenter shot (the same shot rendered with several seeds) by the benchmark's floors.

Each floor is judged on its own (docs/archive/video-quality/01-REFERENCE.md §7); there is never an aggregate score.
Order: first the takes that pass every floor, then the rest by how many floors they miss. Within each group,
takes are compared on their margins, weakest floor first (each margin relative to its floor, sorted ascending,
compared in that order): the take whose worst floor has the most room wins, ties go to the next-worst.

    python3 scripts/presenter_takes.py take0=work/a/score.json[,nocam.json] take1=... [--framing close] [--json]

A take is `name=<delivered score.json>`, optionally `,<no-camera score.json>`: with one, gestures (body
motion) are read from the no-camera clip, because the post camera inflates body_motion (10-LIVELY.md §3).
`--framing close` adds the face-size floor, which applies to close shots only.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

# (name, priority, path in score.json, kind, floor). kind ">=" passes at or above, "<=" at or under,
# "|<=|" on the absolute value. The grade (luma 50-120) is not a per-take check: every take of a shot shares
# the still and the post chain's grade, so it cannot separate takes.
FLOORS = [
    ("lipsync", "Critical", "lipsync.confidence", ">=", 0.60),
    ("lipsync offset ms", "Critical", "lipsync.offset_ms", "|<=|", 80),
    ("identity mean", "Critical", "identity.cosine_mean", ">=", 0.70),
    ("identity min", "Critical", "identity.cosine_min", ">=", 0.50),
    ("mouth mean", "Critical", "mouth_detail.mean", ">=", 6.5),
    ("mouth p10", "Critical", "mouth_detail.p10", ">=", 5.0),
    ("yaw", "Critical", "head_motion.yaw_range_deg", ">=", 20),
    ("pitch", "Critical", "head_motion.pitch_range_deg", ">=", 10),
    ("mouth activity", "Critical", "mouth_activity", ">=", 0.015),
    ("gestures p95", "Critical", "body_motion.p95_px_s", ">=", 25),
    ("body mean", "High", "body_motion.mean_px_s", ">=", 8),
    ("camera", "High", "camera_motion.speed_px_s", ">=", 2),
    ("face sharpness", "High", "face_sharpness", ">=", 80),
    ("flicker", "High", "flicker", "<=", 0.6),
    ("noise", "High", "noise_sigma", "<=", 1.0),
]
FACE_PX = ("face px @1080", "Critical", "face_px_1080", ">=", 300)
NOCAM = {"body_motion.p95_px_s", "body_motion.mean_px_s"}


def _get(score: dict, path: str):
    for k in path.split("."):
        score = score.get(k) if isinstance(score, dict) else None
    return score


def judge(score: dict, nocam: dict | None = None, *, close: bool = False) -> list[dict]:
    """One row per floor: the value, pass or fail, and the margin relative to the floor."""
    rows = []
    for name, prio, path, kind, floor in FLOORS + ([FACE_PX] if close else []):
        src = nocam if (nocam is not None and path in NOCAM) else score
        if path == "face_px_1080":
            v = None if src.get("face_height_ratio") is None else src["face_height_ratio"] * 1080
        else:
            v = _get(src, path)
        if v is None:
            rows.append({"floor": name, "priority": prio, "value": None, "pass": False, "margin": -1.0})
            continue
        v = float(v)
        margin = {">=": (v - floor) / floor, "<=": (floor - v) / floor, "|<=|": (floor - abs(v)) / floor}[kind]
        rows.append({"floor": name, "priority": prio, "value": round(v, 4), "pass": margin >= 0,
                     "margin": round(margin, 4)})
    return rows


def rank(takes: dict[str, list[dict]]) -> list[dict]:
    """Takes ordered: all-pass first, then fewest misses; within a group, leximin on the margins."""
    def order(name):
        rows = takes[name]
        return (sum(not r["pass"] for r in rows), [-m for m in sorted(r["margin"] for r in rows)])
    return [{"take": n, "passes_all": all(r["pass"] for r in takes[n]),
             "misses": [r["floor"] for r in takes[n] if not r["pass"]],
             "weakest": min(takes[n], key=lambda r: r["margin"])["floor"], "floors": takes[n]}
            for n in sorted(takes, key=order)]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("take", nargs="+", help="name=<score.json>[,<no-camera score.json>]")
    ap.add_argument("--framing", default=None, help="the shot's storyboard framing; close adds the face-size floor")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    takes = {}
    for spec in a.take:
        name, _, files = spec.partition("=")
        paths = files.split(",")
        nocam = json.loads(Path(paths[1]).read_text()) if len(paths) > 1 else None
        takes[name] = judge(json.loads(Path(paths[0]).read_text()), nocam, close=a.framing == "close")
    ranked = rank(takes)
    if a.json:
        print(json.dumps(ranked, indent=1))
        return 0
    names = [r["take"] for r in ranked]
    print("| Floor | " + " | ".join(names) + " |")
    print("|---|" + "---|" * len(names))
    for i, row in enumerate(ranked[0]["floors"]):
        cells = []
        for r in ranked:
            f = r["floors"][i]
            cells.append(f"{f['value']}" + ("" if f["pass"] else " **MISS**"))
        print(f"| {row['floor']} | " + " | ".join(cells) + " |")
    for k, r in enumerate(ranked, 1):
        print(f"{k}. {r['take']}: " + ("passes every floor" if r["passes_all"] else "misses " + ", ".join(r["misses"]))
              + f"; weakest floor {r['weakest']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
