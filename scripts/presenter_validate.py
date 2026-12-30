"""Render presenter shots through the studio's own presenter pass, for validation (Task 6).

Builds the inputs `b6_shots` would hand `stages.media._present` for presenter shots cut from an
existing episode's voice-over, and calls it with the real `presenter` provider that
`providers.build` makes for a channel naming `presenter_render`. The clip, its record and the
lipsync/identity/presenter JSON land under --root; nothing in the channel is written.

    .venv/bin/python scripts/presenter_validate.py --root data/models/presenter-t6/e2e/close \\
        --shot 67400:72240:close:drift:/path/to/still.png [--shot ...] [--config presenter-v2.3]

Each --shot is start_ms:end_ms:framing:camera:still. The episode is autotest-EP01 by default.
--prompts names a JSON list with one storyboard prompt per --shot (Task 9: per-shot acting direction);
without it every shot gets PROMPT. --takes names one take per --shot (Task 9.5: best-of-N seeds; 0, the default,
is the shot's original seed and cache key).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from studio.core.config import ROOT, ChannelPolicy, Format, Pack  # noqa: E402
from studio.core.context import Context  # noqa: E402
from studio.providers import MODELS, _presenter  # noqa: E402
from studio.providers.lipsync import MuseTalkLipSync  # noqa: E402
from studio.stages.media import _present  # noqa: E402

PROMPT = "The host alone in a quiet room in front of a bare wall, speaking to the camera"


def shot_prompts(path: Path | None, n: int) -> list[str]:
    """One storyboard prompt per shot: PROMPT for all, or the JSON list in `path`, which must have n."""
    if path is None:
        return [PROMPT] * n
    prompts = json.loads(path.read_text())
    if not (isinstance(prompts, list) and len(prompts) == n and all(isinstance(p, str) and p for p in prompts)):
        raise SystemExit(f"{path}: needs a JSON list of {n} non-empty prompts, one per --shot")
    return prompts


def shot_takes(spec: str | None, n: int) -> list[int]:
    """One take per shot: all 0, or the comma list in `spec`, which must have n non-negative integers."""
    if spec is None:
        return [0] * n
    takes = [int(t) for t in spec.split(",")]
    if len(takes) != n or min(takes) < 0:
        raise SystemExit(f"--takes {spec}: needs {n} non-negative integers, one per --shot")
    return takes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--shot", action="append", required=True)
    ap.add_argument("--config", default="presenter-v2.3")
    ap.add_argument("--channel", default="autotest")
    ap.add_argument("--episode", default="EP01")
    ap.add_argument("--host", default="host-01")
    ap.add_argument("--prompts", type=Path, help="JSON list: one storyboard prompt per --shot")
    ap.add_argument("--takes", help="comma list: one take per --shot (0 = the original seed)")
    ap.add_argument("--ref", type=Path, help="the host's reference portrait (default: the one signed in likeness.json)")
    a = ap.parse_args()

    ep = ROOT / "channels" / a.channel / "episodes" / a.episode
    root = a.root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    vo = root / "vo_en.wav"
    if not vo.exists():
        vo.symlink_to(ep / "vo_en.wav")
    chars = ROOT / "channels" / a.channel / "characters" / a.host
    portrait = a.ref or chars / next(iter(json.loads((chars / "likeness.json").read_text()).values()))["ref"]
    shots, stills, prompts = [], {}, shot_prompts(a.prompts, len(a.shot))
    takes = shot_takes(a.takes, len(a.shot))
    for i, spec in enumerate(a.shot):
        start, end, framing, camera, still = spec.split(":", 4)
        stills[f"s{i}"] = Path(still).resolve()
        shots.append({"idx": i, "beat_id": f"b{i}", "start_ms": int(start), "end_ms": int(end), "framing": framing,
                      "camera": camera, "motion": "presenter", "character_ids": [a.host], "prompt": prompts[i],
                      "still_key": f"s{i}", **({"take": takes[i]} if takes[i] else {})})

    def frame_ms(s: dict) -> int:           # b6_shots' own rule
        return round((round(s["end_ms"] * 30 / 1000) - round(s["start_ms"] * 30 / 1000)) * 1000 / 30)

    policy = ChannelPolicy.load(ROOT / "channels" / a.channel)
    ctx = Context(episode_id=f"{a.channel}-{a.episode}", topic="presenter validation", root=root, store=None,
                  cas=None, fmt=Format.load("presenter"), pack=Pack.load("geography-economics"), policy=policy,
                  providers={"presenter": _presenter(a.config, MuseTalkLipSync(MODELS / "musetalk" / "command.json")),
                             "identity": None, "_real": True})
    done = _present(ctx, shots, stills, {a.host: portrait}, frame_ms)
    print(json.dumps({"clips": [str(c) for _, c in done], "records": str(root / "presenter.json")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
