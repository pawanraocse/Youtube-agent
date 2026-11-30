"""Faceless shorts (ROADMAP F1 and F2): a 9:16 master that is itself the post, one-word
captions, one animated hook shot, and a series chosen once in channel.yaml."""

import json
import subprocess

import pytest

from studio import __main__ as cli
from studio.checks import check_captions, check_storyboard
from studio.core.config import ChannelPolicy, Format, PlatformSpec
from studio.render.captions import (CAPTION_STYLES, build_word_cues, burn_captions, write_ass)

WORDS = [{"word": "In", "start": 0.0, "end": 0.2}, {"word": "1816,", "start": 0.25, "end": 0.7},
         {"word": "summer", "start": 0.75, "end": 1.1}, {"word": "never", "start": 2.0, "end": 2.3},
         {"word": "came.", "start": 2.35, "end": 2.8}]


@pytest.fixture
def studio(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "DB", tmp_path / "studio.db")
    monkeypatch.setattr(cli, "ROOT", tmp_path)

    def call(*argv) -> tuple[int, dict]:
        code = cli.main(["--json", *argv])
        return code, json.loads(capsys.readouterr().out)

    return call


# -- the format ---------------------------------------------------------------------

def test_the_faceless_format_is_a_vertical_story_with_one_hook_clip():
    f = Format.load("faceless")
    assert (f.master, f.caption_style, f.opening_motion, f.hero_shot_budget) == ("vertical", "bold-stroke",
                                                                                 "aivideo", 1)
    assert not f.host_required and f.cast_required and "lipsync" not in f.providers
    assert f.notes and "150 words" in f.notes


def test_every_other_format_keeps_the_landscape_master_and_phrase_captions():
    for name in ("presenter", "data-explainer", "ai-film", "character-narrative", "product-story"):
        f = Format.load(name)
        assert (f.master, f.caption_style, f.opening_motion) == ("youtube-long", "phrase", None)


def test_the_storyboard_must_open_on_the_hook_motion():
    f = Format.load("faceless")
    script = [{"text": "a"}, {"text": "b"}]
    flat = {"shots": [{"chunk": 0, "motion": "kenburns", "prompt": "a ship"},
                      {"chunk": 1, "motion": "kenburns", "prompt": "a sea"}]}
    assert any(x.check == "opening" for x in check_storyboard(flat, script, set(), f))
    hooked = {"shots": [{**flat["shots"][0], "motion": "aivideo"}, flat["shots"][1]]}
    assert not check_storyboard(hooked, script, set(), f)
    two = {"shots": [{**s, "motion": "aivideo"} for s in flat["shots"]]}
    assert any(x.check == "budget" for x in check_storyboard(two, script, set(), f))


# -- one-word captions ----------------------------------------------------------------

def test_word_cues_are_one_uppercase_word_held_to_the_next_unless_a_pause_ends_it():
    spec = PlatformSpec.load("vertical")
    cues = build_word_cues(WORDS, spec, "bold-stroke")
    assert [c["lines"] for c in cues] == [["IN"], ["1816"], ["SUMMER"], ["NEVER"], ["CAME"]]
    assert cues[0]["end"] == 0.25            # held until "1816" starts
    assert cues[2]["end"] == 1.1             # the 0.9 s pause ends it
    assert all(c["y_frac"] == 0.5 for c in cues)
    assert check_captions(cues, spec) == []  # inside the safe area and over the size floor


def test_the_phrase_style_line_is_unchanged_and_word_styles_set_their_own(tmp_path):
    spec = PlatformSpec.load("youtube-long")
    phrase = write_ass([{"start": 0, "end": 1, "lines": ["hello"], "size_px": 56, "y_frac": 0.78,
                         "words": [{"word": "hello", "start": 0}]}], spec, tmp_path / "p.ass").read_text()
    assert "Style: Cap,DejaVu Sans,56,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,2,2," \
           in phrase
    v = PlatformSpec.load("vertical")
    red = write_ass(build_word_cues(WORDS, v, "red-highlight"), v, tmp_path / "r.ass",
                    style="red-highlight").read_text()
    assert ",&H002020E0,&H002020E0,-1,0,0,0,100,100,0,0,3,14,0,2," in red     # an opaque red box
    assert "\\c&H" not in red                                                 # no per-word highlight


def test_an_unknown_caption_style_is_refused(tmp_path):
    with pytest.raises(ValueError):
        burn_captions(tmp_path / "x.mp4", WORDS, tmp_path / "y.mp4", spec=PlatformSpec.load("vertical"),
                      style="comic-sans")
    assert set(CAPTION_STYLES) == {"phrase", "bold-stroke", "red-highlight", "sleek"}


# -- the series, chosen once -----------------------------------------------------------

def test_a_series_channel_sets_voice_art_and_captions_once(tmp_path):
    (tmp_path / "channel.yaml").write_text(json.dumps(
        {"voice": "am_onyx", "art_style": "anime", "caption_style": "sleek", "niche": "odd history",
         "kind": "faceless"}))
    p = ChannelPolicy.load(tmp_path)
    assert p.host_style == p.cutaway_style and "animation" in p.host_style
    f = p.apply(Format.load("faceless"))
    assert f.providers["narrator_voice"] == "am_onyx" and f.caption_style == "sleek"
    assert (p.niche, p.kind) == ("odd history", "faceless")


def test_a_series_channel_rejects_an_unknown_preset(tmp_path):
    for bad in ({"art_style": "pixar"}, {"caption_style": "comic-sans"}):
        (tmp_path / "channel.yaml").write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            ChannelPolicy.load(tmp_path)


def test_a_portrait_master_renders_the_hero_turned_and_the_camera_at_its_size():
    from studio.providers import _hero, _video
    wan = _hero("wan-2.2-5b-ti2v", (1080, 1920))
    assert (wan.width, wan.height, wan.out_width, wan.out_height) == (704, 1280, 1080, 1920)
    land = _hero("wan-2.2-5b-ti2v")
    assert (land.width, land.height, land.out_width, land.out_height) == (1280, 704, 1920, 1080)
    v = _video("kenburns", None, (1080, 1920))
    assert (v.camera.width, v.camera.height) == (1080, 1920)
    with pytest.raises(SystemExit):
        _video("parallax", None, (1080, 1920))


def test_an_empty_series_backlog_asks_the_producer_for_topics(studio, tmp_path):
    d = tmp_path / "channels" / "fs"
    d.mkdir(parents=True)
    (d / "channel.yaml").write_text(json.dumps({"lock_policy": "auto", "niche": "odd history",
                                                "kind": "faceless", "platforms": ["tiktok"]}))
    code, out = studio("backlog", "next", "--channel", "fs")
    assert code == 0 and out["item"] is None
    r = out["refill"]
    assert (r["agent"], r["niche"], r["kind"]) == ("studio-producer", "odd history", "faceless")
    assert r["add"][:3] == ["studio", "backlog", "add"]
    code, out = studio("backlog", "add", "The year without a summer", "--channel", "fs")
    assert out["item"]["kind"] == "faceless"             # the channel's kind, unasked
    _, out = studio("backlog", "list", "--channel", "fs")
    assert out["niche"] == "odd history"
    _, out = studio("backlog", "next", "--channel", "fs")
    assert out["item"]["topic"] == "The year without a summer" and "--kind" in out["make"]
    assert out["make"][out["make"].index("--kind") + 1] == "faceless"


def test_a_channel_without_a_niche_gets_no_refill(studio):
    _, out = studio("backlog", "next", "--channel", "plain")
    assert out["item"] is None and "refill" not in out


# -- end to end -------------------------------------------------------------------------

def _dims(path):
    st = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                    "stream=width,height", "-of", "json", str(path)],
                                   check=True, capture_output=True, text=True).stdout)["streams"][0]
    return st["width"], st["height"]


@pytest.mark.slow
def test_a_mock_faceless_walk_posts_the_vertical_master_whole(studio, tmp_path):
    code, out = studio("run", "--topic", "The year without a summer", "--channel", "fm", "--format", "faceless",
                       "--pack", "general", "--providers", "mock", "--auto-approve", "test")
    assert code == 0 and out["ran"][-1] == "B11", out
    root = tmp_path / "channels" / "fm" / "episodes" / "EP01"
    w, h = _dims(root / "master.mp4")
    assert h > w                                        # portrait
    shots = json.loads((root / "shots.json").read_text())
    assert shots[0]["motion"] == "aivideo" and sum(s["motion"] == "aivideo" for s in shots) == 1
    cues = json.loads((root / "captions.json").read_text())
    assert cues and all(len(c["lines"]) == 1 and " " not in c["lines"][0] for c in cues)
    verts = json.loads((root / "verticals.json").read_text())
    assert len(verts) == 1 and verts[0]["file"].endswith("master.mp4")
    posted = json.loads((root / "posted.json").read_text())
    assert posted and all(p["platform"] != "youtube-long" for p in posted)
