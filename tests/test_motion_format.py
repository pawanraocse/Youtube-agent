"""The motion format end to end (F3, P5): formats/motion.yaml, `make --kind motion --ref`, the
storyboard's graphic shots, B6 drawing them in the approved style (LOCK 0) and timing kinetic words to
the voice, the checks before LOCK 2, and Shorts that draw the graphics again at 9:16. Mock renders
only; the real renderer is tests/test_motion.py's."""

import json
import subprocess

import pytest
from pydantic import ValidationError

from studio import __main__ as cli
from studio.checks import check_storyboard
from studio.checks.motion import check_not_a_copy, check_style_match
from studio.core.config import Format
from studio.core.schemas import StoryboardShot
from studio.providers.hyperframes import MockMotion
from studio.render.shorts import portrait_picture
from studio.render.shotplan import plan_shots
from studio.stages.media import _resolve_graphic

FMT = Format.load("motion")
STYLE = {"font": "Noto Sans Devanagari", "weight": 800, "background": "#101820", "text": "#f5f1e6",
         "accent": "#ffb703", "ease": "power3.out", "enter_ms": 450, "transition": "fade",
         "caption_case": "upper", "highlight_word": True}


@pytest.fixture
def studio(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "DB", tmp_path / "studio.db")
    monkeypatch.setattr(cli, "ROOT", tmp_path)

    def call(*argv) -> tuple[int, dict]:
        code = cli.main(["--json", *argv])
        out = capsys.readouterr().out
        return code, json.loads(out) if out.strip().startswith("{") else {}

    return call


def _clip(path, source="testsrc2", seconds=4, size="320x180"):
    opts = f"{source}{':' if '=' in source else '='}s={size}:r=25"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", opts,
                    "-t", str(seconds), "-pix_fmt", "yuv420p", str(path)],
                   capture_output=True, check=True)
    return path


def _board(*shots):
    return {"style": "flat colour cards", "shots": [{"chunk": i, "prompt": "a quiet market street at dawn", **s}
                                                     for i, s in enumerate(shots)]}


TITLE = {"motion": "graphic", "graphic": {"type": "title", "title": "Save first"}}


# -- the format and the storyboard ---------------------------------------------------

def test_the_motion_format_draws_every_shot_with_hyperframes():
    assert cli.MAKE_KINDS["motion"] == ("motion", "general")
    assert FMT.providers["motion"] == "hyperframes" and FMT.still_budget == 12 and not FMT.host_required


def test_a_graphic_shot_carries_a_valid_spec_and_leaves_the_timing_to_b6():
    StoryboardShot(chunk=0, prompt="a quiet street", motion="graphic", graphic={"type": "title", "title": "x"})
    StoryboardShot(chunk=0, prompt="a quiet street", motion="graphic", graphic={"type": "still_overlay"})
    with pytest.raises(ValidationError, match="graphic spec"):
        StoryboardShot(chunk=0, prompt="a quiet street", motion="graphic")
    with pytest.raises(ValidationError, match="at least two"):
        StoryboardShot(chunk=0, prompt="a quiet street", motion="graphic",
                       graphic={"type": "list", "title": "x", "items": ["one"]})
    with pytest.raises(ValidationError, match="set by B6"):
        StoryboardShot(chunk=0, prompt="a quiet street", motion="graphic",
                       graphic={"type": "title", "title": "x", "duration_ms": 3000})


def test_the_storyboard_rules_of_the_motion_format(tmp_path):
    script = [{"text": "line"}] * 3
    assert check_storyboard(_board(TITLE, TITLE, TITLE), script, set(), FMT, root=tmp_path) == []
    found = check_storyboard(_board(TITLE, {"motion": "kenburns"}, TITLE), script, set(), FMT, root=tmp_path)
    assert [f.check for f in found] == ["motion"]
    ref = {"motion": "graphic", "graphic": {"type": "still_overlay", "image": "data/references/m/R01.mp4"}}
    assert [f.check for f in check_storyboard(_board(TITLE, ref, TITLE), script, set(), FMT, root=tmp_path)] == ["rights"]
    drawn = {"motion": "graphic", "graphic": {"type": "still_overlay"}, "prompt": "a sign reading OPEN SALE"}
    assert "lettering" in [f.check for f in check_storyboard(_board(TITLE, drawn, TITLE), script, set(), FMT)]
    typed = {"motion": "graphic", "graphic": {"type": "title", "title": "x"}, "prompt": "a sign reading OPEN"}
    assert check_storyboard(_board(TITLE, typed, TITLE), script, set(), FMT) == [], "typed text is the point"
    many = [{"motion": "graphic", "graphic": {"type": "still_overlay"}}] * 13
    found = check_storyboard(_board(*many), [{"text": "l"}] * 13, set(), FMT)
    assert [f.check for f in found] == ["budget"]


def test_a_graphic_is_one_clip_however_long_its_line(tmp_path):
    timeline = [{"beat_id": "b0", "start_ms": 0, "end_ms": 14000, "text": "a long line"}]
    shots = plan_shots(FMT.mean_shot_seconds_max, timeline, _board(TITLE))
    assert len(shots) == 1 and shots[0]["graphic"] == TITLE["graphic"]


# -- B6 --------------------------------------------------------------------------------

def test_kinetic_words_land_when_they_are_spoken_and_stills_are_filled_in(tmp_path):
    shot = {"idx": 3, "start_ms": 2000, "end_ms": 5000, "still_key": "1.0", "motion": "graphic",
            "graphic": {"type": "kinetic_text", "text": "save before you spend"}}
    words = [{"word": w, "start": t, "end": t + 0.3} for w, t in
             (("earlier", 1.2), ("save", 2.1), ("before", 2.6), ("you", 3.0), ("spend", 3.5), ("later", 5.2))]
    g = _resolve_graphic(shot, {}, words, 3000, "16:9")
    assert g["word_times"] == [0.1, 0.6, 1.0, 1.5]
    heard = _resolve_graphic(shot, {}, words[:3], 3000, "16:9")
    assert "word_times" not in heard, "words the alignment did not hear as written are spaced evenly"
    still = {**shot, "graphic": {"type": "still_overlay", "title": "x"}}
    assert _resolve_graphic(still, {"1.0": tmp_path / "s.png"}, None, 3000, "16:9")["image"] == str(tmp_path / "s.png")
    with pytest.raises(ValueError, match="never shown"):
        _resolve_graphic({**shot, "graphic": {"type": "still_overlay", "image": "data/references/m/R01.png"}},
                         {}, None, 3000, "16:9")


# -- the checks before LOCK 2 -------------------------------------------------------------

def test_the_cut_keeps_the_references_pace():
    shots = [{"start_ms": i * 3000, "end_ms": (i + 1) * 3000} for i in range(10)]    # 3 s shots, 18 cuts a minute
    near = {"shot_mean_s": {"value": 3.3, "from": ["R01"]}, "cuts_per_min": {"value": 20.0, "from": ["R01"]}}
    assert check_style_match(shots, near) == []
    far = {"shot_mean_s": {"value": 1.5, "from": ["R01", "R02"]}}
    found = check_style_match(shots, far)
    assert [f.check for f in found] == ["style"] and "R01, R02" in found[0].detail
    assert check_style_match(shots, {}) == [], "a measure the references did not give is not checked"


def test_a_frame_of_a_reference_in_the_cut_is_caught(tmp_path):
    ref = _clip(tmp_path / "ref.mp4", "testsrc2")
    ours = tmp_path / "ours.mp4"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(ref), "-vf", "scale=1280:720",
                    "-crf", "30", str(ours)], capture_output=True, check=True)
    assert [f.check for f in check_not_a_copy(ours, [("R01", ref)])] == ["copy"], "a re-encode is still a copy"
    other = _clip(tmp_path / "other.mp4", "mandelbrot")
    assert check_not_a_copy(other, [("R01", ref)]) == []
    flat = _clip(tmp_path / "flat.mp4", "color=c=navy", size="320x180")
    assert check_not_a_copy(flat, [("R01", _clip(tmp_path / "flat2.mp4", "color=c=navy"))]) == [], \
        "two plain backgrounds are not a copy"
    assert check_not_a_copy(other, [("R02", tmp_path / "youtube-never-downloaded.mp4")]) == []


# -- Shorts ----------------------------------------------------------------------------------

def test_a_short_draws_its_graphics_again_upright(tmp_path):
    picture = _clip(tmp_path / "picture.mp4", "testsrc2", seconds=2, size="1920x1080")
    shots = [{"idx": 0, "start_ms": 0, "end_ms": 2000, "motion": "graphic",
              "graphic": {"type": "title", "title": "Save first"}}]
    asked = []

    class Spy(MockMotion):
        def render(self, shot, style, out):
            asked.append(shot)
            return super().render(shot, style, out)

    out = portrait_picture(shots, picture, tmp_path / "short" / "portrait.mp4", root_dir=tmp_path,
                           graphic_style=STYLE, motion=Spy())
    assert asked == [{"type": "title", "title": "Save first", "duration_ms": 2000, "aspect": "9:16"}]
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "json",
                                       str(out)], capture_output=True, text=True, check=True).stdout)["streams"][0]
    assert (probe["width"], probe["height"]) == (1080, 1920)
    with pytest.raises(ValueError, match="graphic_style"):
        portrait_picture(shots, picture, tmp_path / "s2" / "portrait.mp4", root_dir=tmp_path)


# -- make and the mock walk ----------------------------------------------------------------

def test_make_registers_each_reference_once(studio, tmp_path):
    ref = _clip(tmp_path / "liked.mp4")
    for _ in range(2):
        studio("make", "Saving money", "--kind", "motion", "--channel", "m", "--ref", str(ref), "--providers", "mock")
    refs = json.loads((tmp_path / "channels" / "m" / "references.json").read_text())
    assert len(refs) == 1 and refs[0]["file"].startswith("data/references/m/")
    code, out = studio("make", "Saving money", "--kind", "faceless", "--channel", "f", "--ref", str(ref))
    assert code == 2 and "--kind motion" in out["error"]


def test_a_mock_motion_walk_waits_for_lock0_then_draws_every_shot(studio, tmp_path):
    studio("refs", "add", "--channel", "mw", "--file", str(_clip(tmp_path / "liked.mp4", "mandelbrot")))
    reg = tmp_path / "channels" / "mw" / "references.json"
    refs = json.loads(reg.read_text())
    refs[0]["measures"] = {"words_per_min": 150.0}
    reg.write_text(json.dumps(refs))
    judged = {**{k: v for k, v in STYLE.items() if k != "font"}, "type_feel": "Heavy sans, centred",
              "caption_place": "lower_third", "words_per_cue": 3, "hook": "A big number first",
              "ending": "A question, then a cut",
              "cites": {k: ["R01"] for k in ("type", "caption", "colours", "motion", "hook", "ending")}}
    (tmp_path / "style_in.json").write_text(json.dumps(judged))
    assert studio("refs", "style", "--channel", "mw", "--input", str(tmp_path / "style_in.json"))[0] == 0

    run = ("run", "--topic", "Saving money", "--channel", "mw", "--format", "motion", "--pack", "general",
           "--providers", "mock", "--auto-approve", "test")
    code, out = studio(*run)
    assert code == 2 and "LOCK0_STYLE" in out["blocked"] and "studio approve mw LOCK0_STYLE" in out["blocked"]
    assert not list((tmp_path / "channels" / "mw" / "episodes" / "EP01").glob("stills/*.png")), \
        "no still is drawn before the style is approved"
    assert studio("approve", "mw", "LOCK0_STYLE", "--as", "Pawan")[0] == 0
    code, out = studio(*run)
    assert code == 0 and out["ran"][-1] == "B11", out
    root = tmp_path / "channels" / "mw" / "episodes" / "EP01"
    shots = json.loads((root / "shots.json").read_text())
    assert shots and all(s["motion"] == "graphic" for s in shots)
    assert all(s["graphic"]["image"].endswith(".png") for s in shots if s["graphic"]["type"] == "still_overlay")
    assert json.loads((root / "graphic_style.json").read_text())["accent"] == "#ffb703"


# -- captions in the learned style, and the narrator's language --------------------------------

def test_captions_take_the_styles_words_per_cue_case_place_and_colours(tmp_path):
    from studio.core.config import PlatformSpec
    from studio.render.captions import PLACE_Y, build_style_cues, off_screen_words, write_ass
    spec = PlatformSpec.load("youtube-long")
    look = {**STYLE, "words_per_cue": 2, "caption_place": "lower_third"}
    words = [{"word": w, "start": i * 0.4, "end": i * 0.4 + 0.3} for i, w in enumerate("save it. then spend".split())]
    cues = build_style_cues(words, spec, look)
    assert [c["lines"] for c in cues] == [["SAVE IT."], ["THEN SPEND"]]
    assert all(c["y_frac"] == PLACE_Y["lower_third"] for c in cues)
    ass = write_ass(cues, spec, tmp_path / "c.ass", look=look).read_text()
    assert "&H00F1F5F6" in ass.upper() or "&H00E6F1F5" in ass, "the style's text colour"
    assert r"\c&H0003B7FF&" in ass, "the spoken word in the style's accent"
    hindi = build_style_cues([{"word": "पहले", "start": 0, "end": 0.3}], spec, look)
    assert hindi[0]["lines"] == ["पहले"], "Devanagari has no case"
    shots = [{"start_ms": 0, "end_ms": 800, "motion": "graphic", "graphic": {"type": "kinetic_text", "text": "save it."}},
             {"start_ms": 800, "end_ms": 2000, "motion": "graphic", "graphic": {"type": "title", "title": "x"}}]
    assert [w["word"] for w in off_screen_words(words, shots)] == ["then", "spend"], \
        "no caption over words a kinetic graphic already shows"


def test_a_hindi_channel_never_gets_the_formats_english_narrator(studio, tmp_path):
    (tmp_path / "channels" / "hm").mkdir(parents=True)
    (tmp_path / "channels" / "hm" / "channel.yaml").write_text("language: hi\n")
    with pytest.raises(ValueError, match="set `voice:` in its channel.yaml"):
        studio("run", "--topic", "Saving money", "--channel", "hm", "--format", "motion", "--pack", "general",
               "--providers", "mock", "--auto-approve", "test")
    (tmp_path / "channels" / "hm" / "channel.yaml").write_text("language: hi\nvoice: hf_alpha\n")
    code, out = studio("run", "--topic", "Saving money", "--channel", "hm", "--format", "motion", "--pack", "general",
                       "--providers", "mock", "--auto-approve", "test")
    assert code == 2 and "LOCK0_STYLE" in out["blocked"], "past the voice, it waits for the style"


# -- review fixes -------------------------------------------------------------------------------

def test_a_word_in_the_last_frame_stays_inside_the_rounded_clip():
    shot = {"idx": 0, "start_ms": 0, "end_ms": 2010, "still_key": "0.0", "motion": "graphic",
            "graphic": {"type": "kinetic_text", "text": "save now"}}
    words = [{"word": "save", "start": 0.2, "end": 0.5}, {"word": "now", "start": 2.005, "end": 2.009}]
    assert _resolve_graphic(shot, {}, words, 2000, "16:9")["word_times"] == [0.2, 1.999]


def test_graphics_the_renderer_cannot_draw_are_refused_before_any_still():
    from types import SimpleNamespace

    from studio.stages.media import _graphic_ready
    ctx = SimpleNamespace(providers={"motion": MockMotion()}, fmt=FMT)
    long_line = [{"idx": 4, "start_ms": 0, "end_ms": 24000}, {"idx": 5, "start_ms": 24000, "end_ms": 24500}]
    with pytest.raises(ValueError, match=r"shot 4 runs 24.00 s, shot 5 runs 0.50 s"):
        _graphic_ready(ctx, long_line)
    with pytest.raises(ValueError, match="no motion renderer"):
        _graphic_ready(SimpleNamespace(providers={}, fmt=FMT), long_line)


def test_a_short_never_reuses_a_graphic_drawn_by_another_renderer(tmp_path):
    picture = _clip(tmp_path / "picture.mp4", "testsrc2", seconds=2, size="1920x1080")
    shots = [{"idx": 0, "start_ms": 0, "end_ms": 2000, "motion": "graphic", "graphic": {"type": "title", "title": "x"}}]

    class Other(MockMotion):
        pass

    out = tmp_path / "short" / "portrait.mp4"
    portrait_picture(shots, picture, out, root_dir=tmp_path, graphic_style=STYLE, motion=MockMotion())
    portrait_picture(shots, picture, out, root_dir=tmp_path, graphic_style=STYLE, motion=Other())
    assert len(list((tmp_path / "short" / "clips").glob("*.mp4"))) == 2


def test_the_narrator_check_skips_other_tts_unset_languages_and_fully_voiced_scripts():
    from studio.stages.media import narrator_mismatch
    lines, cast = [{"text": "a"}], {}
    assert narrator_mismatch("am_michael", lines, cast, "kokoro", "hi") == "en"
    assert narrator_mismatch("hf_alpha", lines, cast, "kokoro", "hi") is None          # a Hindi voice
    assert narrator_mismatch("am_michael", lines, cast, "chatterbox", "hi") is None    # not Kokoro
    assert narrator_mismatch("am_michael", lines, cast, "kokoro", None) is None        # no language set
    voiced = [{"text": "a", "speaker": "raj"}]
    assert narrator_mismatch("am_michael", voiced, {"raj": {"voice_id": "hm_omega"}}, "kokoro", "hi") is None
    assert narrator_mismatch("am_michael", voiced, {"raj": {}}, "kokoro", "hi") == "en"  # a speaker with no voice
