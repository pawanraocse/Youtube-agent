"""scripts/sweep_digest.py: the part of the upgrade watch that needs no sign-in. Every timer run sweeps
Hugging Face and writes what is new since the last sweep, so a watch whose `claude -p` cannot sign in
still leaves a dated record of new models instead of nothing (2026-12-17 to 12-24)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "sweep_digest.py"


def _digest():
    spec = importlib.util.spec_from_file_location("sweep_digest", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sweep(path: Path, day: str, models: list[dict], worth: list[str], papers=()) -> Path:
    path.write_text(json.dumps({"date": day, "models": models, "worth_a_look": worth,
                                "papers": list(papers), "errors": []}))
    return path


def _m(mid, pipeline="image-to-video", **kw):
    return {"id": mid, "pipeline": pipeline, "created": "2026-12-20T00:00:00Z", "licence": "apache-2.0",
            "licence_flag": "ok", "known": False, "params_b": 5.0, "q4_gb": 3.0, "trending": 10,
            "url": f"https://huggingface.co/{mid}", **kw}


def test_only_models_new_since_the_last_sweep_are_listed_by_role(tmp_path):
    d = _digest()
    old = _sweep(tmp_path / "hf-sweep-2026-12-14.json", "2026-12-14", [_m("a/old")], ["a/old"])
    new = _sweep(tmp_path / "hf-sweep-2026-12-25.json", "2026-12-25",
                 [_m("a/old"), _m("b/video-new"), _m("c/tts-new", pipeline="text-to-speech", q4_gb=None),
                  _m("d/chat", pipeline="text-generation"), _m("e/big", q4_gb=20.0)],
                 ["a/old", "b/video-new", "c/tts-new", "d/chat"],
                 papers=[{"title": "A video paper", "url": "https://huggingface.co/papers/1"}])
    md = d.digest(new, old)
    assert md.startswith("# Hugging Face sweep, 2026-12-25")
    assert "b/video-new" in md and "c/tts-new" in md and "a/old" not in md
    assert "d/chat" not in md                       # no studio role reads chat models
    assert "e/big" not in md                        # not in worth_a_look: too large to run here
    assert "No agent has read these cards" in md and "A video paper" in md
    assert "since the sweep of 2026-12-14" in md


def test_with_no_previous_sweep_everything_worth_a_look_is_new(tmp_path):
    d = _digest()
    new = _sweep(tmp_path / "hf-sweep-2026-12-25.json", "2026-12-25", [_m("b/video-new")], ["b/video-new"])
    md = d.digest(new, None)
    assert "b/video-new" in md and "no earlier sweep" in md


def test_main_picks_the_newest_two_sweeps_and_writes_the_digest(tmp_path):
    d = _digest()
    data, docs = tmp_path / "data", tmp_path / "docs"
    data.mkdir()
    _sweep(data / "hf-sweep-2026-12-10.json", "2026-12-10", [], [])
    _sweep(data / "hf-sweep-2026-12-14.json", "2026-12-14", [_m("a/old")], ["a/old"])
    _sweep(data / "hf-sweep-2026-12-25.json", "2026-12-25", [_m("a/old"), _m("b/new")], ["a/old", "b/new"])
    out = d.main(data, docs)
    assert out == docs / "sweep-2026-12-25.md" and "b/new" in out.read_text()
    assert "since the sweep of 2026-12-14" in out.read_text()


def test_no_sweep_at_all_writes_nothing(tmp_path):
    assert _digest().main(tmp_path / "data", tmp_path / "docs") is None


def test_new_github_repos_and_releases_are_listed_apart_from_hugging_face(tmp_path):
    d = _digest()
    old = tmp_path / "hf-sweep-2026-12-14.json"
    old.write_text(json.dumps({"date": "2026-12-14", "models": [], "worth_a_look": [], "papers": [], "errors": [],
                               "github": {"repos": [{"id": "a/old-repo"}], "releases": []}}))
    new = tmp_path / "hf-sweep-2026-12-25.json"
    repo = lambda rid, flag="ok": {"id": rid, "why": "topic:talking-head", "stars": 300, "licence": "mit",
                                   "licence_flag": flag, "known": False, "created": "2026-12-20",
                                   "description": "a | pipe", "url": f"https://github.com/{rid}"}
    new.write_text(json.dumps({"date": "2026-12-25", "models": [], "worth_a_look": [], "papers": [], "errors": [],
                               "github": {"repos": [repo("a/old-repo"), repo("b/new-repo"), repo("c/nc", "nc"),
                                                    repo("d/farmed", "check"),
                                                    {**repo("Lab/new-model", "check"), "why": "org:Lab"}],
                                          "releases": [{"repo": "comfyanonymous/ComfyUI", "tag": "v0.49.0",
                                                        "published": "2026-12-27", "url": "https://x"}]}}))
    md = d.digest(new, old)
    assert "## GitHub: new repositories" in md and "b/new-repo" in md
    assert "a/old-repo" not in md and "c/nc" not in md          # seen last time; non-commercial
    assert "d/farmed" not in md and "Lab/new-model" in md          # topic repos need a known licence; a lab's do not
    assert "2 more new topic repositories were left out" in md
    assert "a / pipe" in md                                     # a pipe in a description cannot break the table
    assert "## Releases of tools the studio runs" in md and "v0.49.0" in md


def test_older_sweep_and_watch_reports_move_to_the_archive_and_the_newest_stay(tmp_path):
    d = _digest()
    data, docs, archive = tmp_path / "data", tmp_path / "docs", tmp_path / "archive"
    data.mkdir()
    docs.mkdir()
    for name in ("sweep-2026-12-14.md", "watch-2026-12-14.md", "watch-2026-12-25.md", "PROPOSALS.md"):
        (docs / name).write_text(name)
    _sweep(data / "hf-sweep-2026-12-25.json", "2026-12-25", [], [])
    d.main(data, docs, archive)
    assert sorted(p.name for p in docs.iterdir()) == ["PROPOSALS.md", "sweep-2026-12-25.md",
                                                      "watch-2026-12-14.md", "watch-2026-12-25.md"]
    assert (archive / "sweep-2026-12-14.md").read_text() == "sweep-2026-12-14.md"
    d.archive_older(docs, archive, "watch-*.md")                # after the scout writes its report
    assert sorted(p.name for p in docs.iterdir()) == ["PROPOSALS.md", "sweep-2026-12-25.md", "watch-2026-12-25.md"]
    assert (archive / "watch-2026-12-14.md").exists()
