"""Task 9: the post camera (studio/render/presenter_post.camera_plan, camera_filter) and its face
locator (scripts/face_box.py, providers.presenter.FaceLocator); docs/archive/video-quality/10-LIVELY.md.

Every renderer here is a fake. The camera filter is checked on real FFmpeg output.
"""

import json
import math
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest

from studio.core.config import PresenterRender
from studio.providers import presenter as P
from studio.render.presenter_post import camera_filter, camera_plan, finish, post_filter

V23 = PresenterRender.load("presenter-v2.3")
# The camera-less chain: v2.3 without its post camera or start stills, so each test adds only what it checks.
CFG = replace(V23, stills={}, post={k: v for k, v in V23.post.items() if k != "camera"})
CAM = {"face_y": 0.40, "drift_px_s": 12, "sway_px": 3, "sway_hz": [0.23, 0.31], "upscale": 2,
       "locate": {"python": "x", "script": "x", "model": "x", "cooldown_s": 0},
       "framings": {"close": {"zoom": 1.40, "push": 0.04}, "medium": {"zoom": 1.08, "push": 0.02}},
       "default": {"zoom": 1.08, "push": 0.02}}
FACE = [0.308, 0.112, 0.107, 0.242]           # the canonical portrait's face in an 832x480 LongCat frame


def _ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True, capture_output=True)


def _probe(path: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
                          "stream=width,height,r_frame_rate,nb_read_frames", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)["streams"][0]


def _plan(framing="close", face=FACE, seed=7, duration_ms=4800):
    return camera_plan(CAM, framing=framing, face=face, native=(832, 480), seed=seed, duration_ms=duration_ms,
                       width=1920, height=1080)


def _window(plan, t, duration_s):
    """The window centre at time t, as camera_filter moves it (fractions of the frame)."""
    (cx, cy), (hx, hy), (px, py) = plan["centre"], plan["sway_hz"], plan["sway_phase"]
    x = cx + (plan["drift_px_s"] * (t - duration_s / 2) + plan["sway_px"] * math.sin(2 * math.pi * hx * t + px)) / 1920
    y = cy + 0.6 * plan["sway_px"] * math.sin(2 * math.pi * hy * t + py) / 1080
    return x, y


@pytest.mark.parametrize("framing", ["close", "medium", "wide"])
def test_the_whole_move_fits_inside_the_frame_so_the_camera_never_stops_at_an_edge(framing):
    plan = _plan(framing)
    half = 0.5 / plan["zoom"][0]
    for k in range(0, 145):
        x, y = _window(plan, k / 30, 4.8)
        assert half - 1e-9 <= x <= 1 - half + 1e-9 and half - 1e-9 <= y <= 1 - half + 1e-9


def test_a_close_shot_is_framed_on_the_face_and_tighter_than_a_medium_one():
    close, medium = _plan("close"), _plan("medium")
    assert close["zoom"] == [1.4, 1.44] and medium["zoom"] == [1.08, 1.1]
    fx, fy = close["face_centre"]
    assert abs(close["centre"][0] - fx) < 0.02                  # centred across the window
    top = close["centre"][1] - 0.5 / 1.4
    assert 0.25 < (fy - top) * 1.4 < 0.45                        # the face sits in the upper half, not cut off
    assert _plan("wide")["zoom"] == medium["zoom"]                # an unlisted framing takes the default


def test_without_a_face_the_window_is_centred():
    plan = _plan(face=None)
    assert plan["face_centre"] is None and abs(plan["centre"][0] - 0.5) < 1e-9 and abs(plan["centre"][1] - 0.5) < 1e-9


def test_the_move_is_fixed_per_shot_and_varies_between_shots():
    assert _plan(seed=11) == _plan(seed=11)
    plans = [_plan(seed=s) for s in range(12)]
    assert {p["drift_px_s"] for p in plans} == {12, -12}
    assert len({tuple(p["sway_phase"]) for p in plans}) > 6


def test_the_camera_step_replaces_the_upscale_and_keeps_the_clip_spec(tmp_path):
    post = {**CFG.post, "width": 192, "height": 108, "preset": "ultrafast", "denoise": None, "interpolate": None}
    plan = camera_plan(CAM, framing="close", face=FACE, native=(208, 120), seed=3, duration_ms=1000,
                       width=192, height=108)
    vf, steps = post_filter(fps=30, delay_ms=0, duration_ms=1000, post=post, camera=plan)
    assert [s["step"] for s in steps] == ["camera", "conform"] and "zoompan" in vf and "lanczos" in vf
    raw = tmp_path / "raw.mp4"
    _ff("-f", "lavfi", "-i", "testsrc2=s=208x120:r=30", "-frames:v", "32", "-c:v", "libx264", "-qp", "0", str(raw))
    out = tmp_path / "out.mp4"
    finish(raw, out, fps=30, delay_ms=0, duration_ms=1000, post=post, camera=plan)
    v = _probe(out)
    assert (v["width"], v["height"], v["r_frame_rate"], int(v["nb_read_frames"])) == (192, 108, "30/1", 30)


def test_the_camera_moves_the_picture_of_a_still_scene(tmp_path):
    """A frozen source comes out moving: the first and last frames differ, by a shift, not by noise."""
    still = tmp_path / "s.png"
    _ff("-f", "lavfi", "-i", "testsrc2=s=416x240", "-frames:v", "1", str(still))
    raw = tmp_path / "raw.mp4"
    _ff("-loop", "1", "-i", str(still), "-frames:v", "60", "-r", "30", "-c:v", "libx264", "-qp", "0", str(raw))
    cam = {**CAM, "drift_px_s": 40, "sway_px": 0}
    plan = camera_plan(cam, framing="medium", face=None, native=(416, 240), seed=1, duration_ms=2000,
                       width=384, height=216)
    vf = camera_filter(plan, width=384, height=216, fps=30, frames=60)
    frames = subprocess.run(["ffmpeg", "-v", "error", "-i", str(raw), "-vf", vf + ",format=gray", "-f", "rawvideo",
                             "-"], capture_output=True, check=True).stdout
    size = 384 * 216
    first, last = frames[:size], frames[59 * size:60 * size]
    assert len(frames) == 60 * size
    assert sum(abs(a - b) for a, b in zip(first, last)) / size > 5


def test_the_presenter_finds_the_face_and_records_the_camera(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "CACHE", tmp_path / "cache")

    class Fake:
        def render(self, still, audio, work, *, frames, seed, prompt):
            work.mkdir(parents=True, exist_ok=True)
            _ff("-f", "lavfi", "-i", "testsrc2=s=208x120:r=25", "-frames:v", str(frames), str(work / "frames.mp4"))
            return work / "frames.mp4", {"wall_s": 1.0, "peaks": {}}

    seen = []

    def locate(clip, work):
        seen.append(clip.name)
        return {"size": [208, 120], "box": FACE, "score": 0.9}

    post = {**CFG.post, "width": 192, "height": 108, "preset": "ultrafast", "interpolate": None, "camera": CAM}
    pres = P.Presenter(replace(CFG, post=post), renderers={"longcat": Fake(), "s2v": Fake()}, scorer=False,
                       locate=locate)
    rec = pres.render(still=tmp_path / "s.png", audio=tmp_path / "a.wav", out=tmp_path / "c.mp4",
                      duration_ms=1000, framing="close", camera="push_in", seed=9, prompt="x")
    assert seen == ["frames.mp4"]
    cam = next(s for s in rec["post"] if s["step"] == "camera")
    assert cam["zoom"] == [1.4, 1.44] and cam["framing"] == "close"
    assert "upscale" not in [s["step"] for s in rec["post"]]
    assert int(_probe(tmp_path / "c.mp4")["nb_read_frames"]) == 30


def test_without_post_camera_nothing_is_located_and_the_old_chain_runs():
    assert P.Presenter(CFG).locate is None
    vf, steps = post_filter(fps=25, delay_ms=80, duration_ms=1000, post=CFG.post)
    assert "zoompan" not in vf and "upscale" in [s["step"] for s in steps]


def test_the_face_locator_runs_under_the_guard_and_reads_its_last_line(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "ROOT", tmp_path)
    (tmp_path / "x").write_text("")
    seen = {}

    def run(argv, *, cwd, log_dir, name, guard, cooldown_s):
        seen.update(name=name, cooldown=cooldown_s, image=argv[argv.index("--image") + 1])
        (log_dir / f"{name}.log").write_text('noise\n{"size": [832, 480], "box": [0.3, 0.1, 0.1, 0.2], "score": 0.9}\n')
        return {}

    face = P.FaceLocator(CAM["locate"], CFG.guard, run=run)(tmp_path / "frames.mp4", tmp_path)
    assert face["box"] == [0.3, 0.1, 0.1, 0.2]
    assert seen == {"name": "face", "cooldown": 0, "image": str(tmp_path / "frames.mp4")}


def test_face_box_takes_the_largest_face():
    import importlib.util
    spec = importlib.util.spec_from_file_location("face_box", Path(__file__).parents[1] / "scripts" / "face_box.py")
    fb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fb)
    rows = [[10, 10, 20, 20] + [0] * 10 + [0.7], [50, 40, 60, 80] + [0] * 10 + [0.95]]
    assert fb.largest(rows) == ([50.0, 40.0, 60.0, 80.0], 0.95)
    assert fb.largest(None) is None and fb.largest([]) is None


def test_the_validation_driver_takes_one_prompt_per_shot_or_the_default(tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("pv", Path(__file__).parents[1] / "scripts" / "presenter_validate.py")
    pv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pv)
    assert pv.shot_prompts(None, 2) == [pv.PROMPT, pv.PROMPT]
    f = tmp_path / "p.json"
    f.write_text(json.dumps(["a. Sequence of events: …", "b"]))
    assert pv.shot_prompts(f, 2) == ["a. Sequence of events: …", "b"]
    with pytest.raises(SystemExit, match="3 non-empty prompts"):
        pv.shot_prompts(f, 3)



def test_a_framing_can_put_the_face_off_centre_and_set_its_own_drift():
    cam = {**CAM, "framings": {**CAM["framings"], "close": {"zoom": 1.3, "push": 0.0, "face_x": 0.38, "drift_px_s": 6,
                                                         "sway_px": 5}}}
    plan = camera_plan(cam, framing="close", face=FACE, native=(832, 480), seed=7, duration_ms=3000,
                       width=1920, height=1080)
    left = plan["centre"][0] - 0.5 / 1.3
    assert abs((plan["face_centre"][0] - left) * 1.3 - 0.38) < 0.01       # the face sits 38% across the window
    assert abs(plan["drift_px_s"]) == 6 and plan["sway_px"] == 5
    assert _plan("close") == camera_plan(CAM, framing="close", face=FACE, native=(832, 480), seed=7,
                                         duration_ms=4800, width=1920, height=1080)   # unchanged without the keys


def test_v2_3_frames_three_sizes_inside_the_sharpness_limit():
    """The post camera frames wide, medium and close at rising zooms, none past 1.15 (E32, E36), with the face
    placed differently in each size."""
    fr = V23.post["camera"]["framings"]
    assert 1 < fr["wide"]["zoom"] < fr["medium"]["zoom"] < fr["close"]["zoom"] <= 1.15
    assert fr["medium"]["face_x"] < fr["close"]["face_x"]


class _Prompted:
    def render(self, still, audio, work, *, frames, seed, prompt):
        self.prompt, self.seed = prompt, seed
        work.mkdir(parents=True, exist_ok=True)
        _ff("-f", "lavfi", "-i", "testsrc2=s=208x120:r=25", "-frames:v", str(frames), str(work / "frames.mp4"))
        return work / "frames.mp4", {"wall_s": 1.0, "peaks": {}}


def test_the_shots_direction_is_written_into_longcats_prompt_once_and_a_wide_shot_goes_to_longcat(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "CACHE", tmp_path / "cache")
    fake = _Prompted()
    post = {**V23.post, "width": 192, "height": 108, "preset": "ultrafast", "interpolate": None}
    pres = P.Presenter(replace(V23, stills={}, post=post), renderers={"longcat": fake}, scorer=False,
                       locate=lambda clip, work: {"size": [208, 120], "box": FACE, "score": 0.9})
    shot = "The host alone. Sequence of events: from 0 to 1 second she nods."
    rec = pres.render(still=tmp_path / "s.png", audio=tmp_path / "a.wav", out=tmp_path / "c.mp4", duration_ms=1000,
                      framing="wide", camera="push_in", seed=4, prompt=shot)
    assert rec["renderer"] == "longcat" and rec["seed"] == fake.seed == 4
    assert fake.prompt.startswith("The host alone. Sequence of events: from 0 to 1 second she nods. Character acting:")
    assert fake.prompt.count("Sequence of events") == 1 and '"' not in fake.prompt
