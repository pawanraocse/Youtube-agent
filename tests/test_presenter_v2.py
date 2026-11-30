"""Task 9: renderers/presenter-v2.1.yaml, adopted as the baseline in Task 9.5 (docs/video-quality/10-LIVELY.md §10,
11-STILLS-SEEDS-RESTORE.md). Each test checks v2.1 against presenter-v1 directly, so it needs no other config."""

from dataclasses import replace

from studio.core.config import PresenterRender
from studio.providers import presenter as P
from tests.test_presenter_lively import CFG, FACE, _ff


class _Fake:
    def render(self, still, audio, work, *, frames, seed, prompt):
        self.prompt, self.seed = prompt, seed
        work.mkdir(parents=True, exist_ok=True)
        _ff("-f", "lavfi", "-i", "testsrc2=s=208x120:r=25", "-frames:v", str(frames), str(work / "frames.mp4"))
        return work / "frames.mp4", {"wall_s": 1.0, "peaks": {}}


def _render_one(cfg, tmp_path, monkeypatch, framing="medium"):
    monkeypatch.setattr(P, "CACHE", tmp_path / "cache")
    fake = _Fake()
    post = {**cfg.post, "width": 192, "height": 108, "preset": "ultrafast", "interpolate": None}
    pres = P.Presenter(replace(cfg, post=post), renderers={"longcat": fake}, scorer=False,
                       locate=lambda clip, work: {"size": [208, 120], "box": FACE, "score": 0.9})
    shot = "The host alone. Sequence of events: from 0 to 1 second she nods."
    rec = pres.render(still=tmp_path / "s.png", audio=tmp_path / "a.wav", out=tmp_path / "c.mp4", duration_ms=1000,
                      framing=framing, camera="push_in", seed=4, prompt=shot)
    return fake, rec


def test_v2_1_routes_three_framing_sizes_to_longcat_with_v1s_seeds_and_weights():
    """presenter-v2.1: wide, medium and close all go to LongCat; LongCat's prompt carries the shot's acting
    direction; the camera frames three sizes, none past the 1.15 sharpness limit (E32, E36); seeds, guard,
    scorer, S2V and every generation setting but the prompt stay v1's."""
    v21 = PresenterRender.load("presenter-v2.1")
    assert {v21.renderer_for(f) for f in ("wide", "medium", "close")} == {"longcat"}
    assert {v21.renderer_for(f) for f in ("establishing", "insert", "new")} == {"s2v"}
    assert v21.seed_salt == CFG.seed_salt and v21.guard == CFG.guard and v21.score == CFG.score
    assert v21.fallback == CFG.fallback
    lc = v21.renderers["longcat"]
    assert lc["prompt"].startswith("{shot}. Character acting:") and "Static camera" not in lc["prompt"]
    assert {k: v for k, v in lc.items() if k != "prompt"} == {k: v for k, v in CFG.renderers["longcat"].items()
                                                               if k != "prompt"}
    assert v21.renderers["s2v"] == CFG.renderers["s2v"]
    assert {k: v for k, v in v21.post.items() if k != "camera"} == CFG.post
    fr = v21.post["camera"]["framings"]
    assert 1 < fr["wide"]["zoom"] < fr["medium"]["zoom"] < fr["close"]["zoom"] <= 1.15
    assert fr["medium"]["face_x"] < fr["close"]["face_x"]               # the face sits elsewhere in each size
    assert P.Presenter(v21).VERSION != P.Presenter(CFG).VERSION
    assert P.Presenter(v21).licences() == P.Presenter(CFG).licences()


def test_v2_1_writes_the_shots_direction_into_longcats_prompt_once_and_frames_a_wide_shot(tmp_path, monkeypatch):
    v21 = PresenterRender.load("presenter-v2.1")
    fake, rec = _render_one(v21, tmp_path, monkeypatch, framing="wide")
    assert rec["renderer"] == "longcat" and rec["seed"] == fake.seed == 4
    assert fake.prompt.startswith("The host alone. Sequence of events: from 0 to 1 second she nods. Character acting:")
    assert fake.prompt.count("Sequence of events") == 1 and '"' not in fake.prompt


# presenter-v2 (Task 9, not adopted): kept in the working tree beside its uncommitted config.

def test_v2_is_v1_with_the_longcat_route_the_acting_prompt_and_a_camera():
    """presenter-v2 (10-LIVELY.md): medium and close go to LongCat; LongCat's prompt carries the shot's
    acting direction and no longer asks for a static camera; the post chain has a camera; seeds stay v1's."""
    v2 = PresenterRender.load("presenter-v2")
    assert v2.renderer_for("medium") == v2.renderer_for("close") == "longcat"
    assert {v2.renderer_for(f) for f in ("wide", "establishing", "insert")} == {"s2v"}
    assert v2.seed_salt == CFG.seed_salt and v2.guard == CFG.guard and v2.score == CFG.score
    lc = v2.renderers["longcat"]
    assert lc["prompt"].startswith("{shot}. Character acting:") and "Static camera" not in lc["prompt"]
    assert {k: v for k, v in lc.items() if k != "prompt"} == {k: v for k, v in CFG.renderers["longcat"].items()
                                                               if k != "prompt"}
    assert v2.renderers["s2v"] == CFG.renderers["s2v"]
    assert {k: v for k, v in v2.post.items() if k != "camera"} == CFG.post
    cam = v2.post["camera"]
    assert cam["framings"]["close"]["zoom"] > cam["framings"]["medium"]["zoom"] > 1
    assert P.Presenter(v2).VERSION != P.Presenter(CFG).VERSION
    assert P.Presenter(v2).licences() == P.Presenter(CFG).licences()


def test_v2_writes_the_shots_direction_into_longcats_prompt_once(tmp_path, monkeypatch):
    fake, _ = _render_one(PresenterRender.load("presenter-v2"), tmp_path, monkeypatch)
    assert fake.prompt.startswith("The host alone. Sequence of events: from 0 to 1 second she nods. Character acting:")
    assert fake.prompt.count("Sequence of events") == 1 and '"' not in fake.prompt
