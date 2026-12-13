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
