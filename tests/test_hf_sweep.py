"""scripts/hf_sweep.py: the upgrade watch's generic net, including every new model of each open-weight lab."""

import importlib.util
from pathlib import Path

import yaml

SCRIPT = Path(__file__).parents[1] / "scripts" / "hf_sweep.py"


def _sweep():
    spec = importlib.util.spec_from_file_location("hf_sweep", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_a_labs_new_models_are_listed_whatever_their_likes_and_old_ones_are_not():
    s = _sweep()
    served = {"Wan-AI": [{"id": "Wan-AI/Wan4.0-T2V", "createdAt": "2026-12-07T10:00:00Z", "likes": 0,
                          "cardData": {"license": "apache-2.0"}, "tags": []},
                         {"id": "Wan-AI/Wan2.1-T2V-14B", "createdAt": "2025-02-25T00:00:00Z", "likes": 9000}]}

    def getter(path, params):
        lab = dict(params)["author"]
        if lab not in served:
            raise OSError("404")
        return served[lab]

    rows, errors = s.lab_rows(["Wan-AI", "no-such-lab"], "2026-11-17", set(), getter)
    assert [(r["id"], r["why"], r["licence_flag"]) for r in rows] == [("Wan-AI/Wan4.0-T2V", "lab:Wan-AI", "ok")]
    assert errors == ["lab no-such-lab: 404"]           # one lab failing never loses the rest


def test_the_watch_names_the_chinese_open_weight_labs_and_the_models_still_awaiting_weights():
    watch = yaml.safe_load((Path(__file__).parents[1] / "ops" / "model-watch.yaml").read_text())
    labs = set(watch["sweep"]["labs"])
    assert {"Wan-AI", "Qwen", "tencent", "ByteDance-Seed", "meituan-longcat", "zai-org", "stepfun-ai",
            "MiniMaxAI", "deepseek-ai", "KwaiVGI"} <= labs
    assert all({"name", "seen", "check", "why"} <= set(p) for p in watch["pending_weights"])


def _repo(name, created, stars=120, spdx="apache-2.0", desc="a video model"):
    return {"full_name": name, "html_url": f"https://github.com/{name}", "created_at": created,
            "pushed_at": created, "stargazers_count": stars, "license": {"spdx_id": spdx} if spdx else None,
            "description": desc}


def test_github_finds_new_repos_by_topic_and_by_lab_org_with_the_sweeps_flags():
    s = _sweep()
    seen = []

    def getter(path, params):
        seen.append((path, dict(params)))
        if path == "search/repositories":
            assert "created:>=2026-12-09" in dict(params)["q"] and "stars:>=50" in dict(params)["q"]
            return {"items": [_repo("a/talking-head", "2026-12-20T00:00:00Z"),
                              _repo("b/nc-model", "2026-12-21T00:00:00Z", spdx="cc-by-nc-4.0")]}
        if path == "users/Wan-Video/repos":
            return [_repo("Wan-Video/Wan4", "2026-12-28T00:00:00Z", stars=3),
                    _repo("Wan-Video/Wan2.2", "2025-07-28T00:00:00Z")]
        if path == "users/no-such-org/repos":
            raise OSError("404")
        return []

    cfg = {"topics": ["talking-head"], "orgs": ["Wan-Video", "no-such-org"], "releases": [], "min_stars": 50,
           "per_topic": 10}
    repos, releases, errors = s.github_rows(cfg, "2026-12-09", {"wan2.2"}, getter)
    by_id = {r["id"]: r for r in repos}
    assert set(by_id) == {"a/talking-head", "b/nc-model", "Wan-Video/Wan4"}   # Wan2.2 is older than the window
    assert by_id["a/talking-head"]["why"] == "topic:talking-head" and by_id["a/talking-head"]["licence_flag"] == "ok"
    assert by_id["b/nc-model"]["licence_flag"] == "nc"
    assert by_id["Wan-Video/Wan4"]["why"] == "org:Wan-Video"            # a lab's new repo, whatever its stars
    assert releases == [] and errors == ["github org no-such-org: 404"]    # one org failing never loses the rest


def test_github_lists_new_releases_of_the_tools_the_studio_runs():
    s = _sweep()

    def getter(path, params):
        assert path == "repos/comfyanonymous/ComfyUI/releases"
        return [{"tag_name": "v0.49.0", "name": "v0.49.0", "published_at": "2026-12-27T00:00:00Z",
                 "html_url": "https://github.com/comfyanonymous/ComfyUI/releases/tag/v0.49.0", "draft": False},
                {"tag_name": "v0.47.0", "published_at": "2026-11-01T00:00:00Z", "html_url": "x", "draft": False}]

    cfg = {"topics": [], "orgs": [], "releases": ["comfyanonymous/ComfyUI"], "min_stars": 50, "per_topic": 10}
    repos, releases, errors = s.github_rows(cfg, "2026-12-09", set(), getter)
    assert repos == [] and errors == []
    assert [(r["repo"], r["tag"], r["published"]) for r in releases] == [
        ("comfyanonymous/ComfyUI", "v0.49.0", "2026-12-27")]


def test_the_watch_names_github_topics_orgs_and_the_runners_it_depends_on():
    gh = yaml.safe_load((Path(__file__).parents[1] / "ops" / "model-watch.yaml").read_text())["sweep"]["github"]
    assert {"text-to-video", "talking-head", "text-to-speech"} <= set(gh["topics"])
    assert {"Wan-Video", "meituan-longcat"} <= set(gh["orgs"])
    assert "comfyanonymous/ComfyUI" in gh["releases"]
