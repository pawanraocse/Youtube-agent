"""Cast, storyboard, shot planning, prompt composition and season expansion — the
deterministic half of Phase 2. Known-bad and known-good per check."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from studio.checks import check_cast, check_storyboard
from studio.core.config import ChannelPolicy, Format
from studio.core.schemas import SeriesMap, Storyboard, StoryboardShot

FMT = Format.load("character-narrative")
FILM = Format.load("ai-film")
CAST = [{"id": "host-01", "name": "Narrator", "role": "host", "canon": {"look": "elderly sage"},
         "voice_id": "am_michael"},
        {"id": "rama", "name": "Rama", "role": "cast", "canon": {"look": "young prince, blue skin"},
         "voice_id": "hm_omega"}]
SCRIPT = [{"text": "One."}, {"text": "Two."}, {"text": "Three."}]


def _board(**over):
    shots = [{"chunk": i, "prompt": "palace courtyard at dawn", "character_ids": []} for i in range(3)]
    return {"style": "miniature painting", "shots": shots, **over}


def test_cast_good_passes():
    assert check_cast(CAST, FMT, {"am_michael", "hm_omega"}) == []


def test_cast_catches_missing_look_unknown_voice_and_missing_host():
    bad = [dict(CAST[1], canon={}, voice_id="zz_nobody")]
    found = " ".join(str(f) for f in check_cast(bad, FMT, {"am_michael"}))
    assert "host" in found and "canon" in found and "zz_nobody" in found


def test_storyboard_good_passes():
    assert check_storyboard(_board(), SCRIPT, {"rama"}, FMT) == []


def test_storyboard_catches_an_uncovered_chunk_and_unregistered_face():
    board = _board(shots=[{"chunk": 0, "prompt": "x" * 9, "character_ids": ["ravana"]}])
    found = " ".join(str(f) for f in check_storyboard(board, SCRIPT, {"rama"}, FMT))
    assert "no shot" in found and "ravana" in found


def test_storyboard_refuses_a_still_prompt_that_names_lettering_even_negated():
    """Found by the first real run: 'unnumbered depth bands' drew fake numbers, a date drew a caption."""
    for prompt in ("unnumbered depth bands on a lock wall", "ships at anchor in September 2026",
                   "a world map, no labels"):
        board = _board(shots=[{"chunk": i, "prompt": prompt} for i in range(len(SCRIPT))])
        assert any(f.check == "lettering" for f in check_storyboard(board, SCRIPT, set(), FMT)), prompt
    chart = _board(shots=[{"chunk": i, "prompt": "transits fell 36 to 22", "motion": "chart"}
                          for i in range(len(SCRIPT))])
    assert not any(f.check == "lettering" for f in check_storyboard(chart, SCRIPT, set(), FMT))


def test_storyboard_catches_hero_budget_overrun():
    board = _board(shots=[{"chunk": i % 3, "prompt": "battle on the shore", "motion": "aivideo"}
                          for i in range(FMT.hero_shot_budget + 1)])
    board["shots"].sort(key=lambda s: s["chunk"])
    assert any(f.check == "budget" for f in check_storyboard(board, SCRIPT, set(), FMT))
    assert not any(f.check == "budget" for f in check_storyboard(board, SCRIPT, set(), FILM))


def test_asset_shot_must_name_its_file():
    with pytest.raises(ValidationError):
        StoryboardShot(chunk=0, prompt="the app's invoice screen", motion="asset")
    Storyboard(style="clean product look", shots=[{"chunk": 0, "prompt": "the invoice screen",
                                                    "motion": "asset", "asset": "x.png"}])


def test_seasons_restart_numbering_and_must_be_contiguous():
    ep = lambda s, n: {"season": s, "number": n, "title": f"S{s}E{n}", "promise": f"promise {s} {n}",
                       "arc_position": "rise", "cliffhanger": "next"}
    SeriesMap(topic="Ramayana", episodes=[ep(1, 1), ep(1, 2), ep(2, 1)])
    with pytest.raises(ValidationError):
        SeriesMap(topic="Ramayana", episodes=[ep(1, 1), ep(3, 1)])
    with pytest.raises(ValidationError):
        SeriesMap(topic="Ramayana", episodes=[ep(1, 1), ep(1, 3)])


def test_plan_shots_covers_the_timeline_without_gaps_and_caps_shot_length():
    from studio.render.shotplan import plan_shots
    timeline = [{"beat_id": "b0", "start_ms": 0, "end_ms": 9000, "text": "a"},
                {"beat_id": "b1", "start_ms": 9500, "end_ms": 12000, "text": "b"}]
    board = {"shots": [{"chunk": 0, "prompt": "p0", "camera": "pan_left"},
                       {"chunk": 0, "prompt": "p0b", "motion": "aivideo"},
                       {"chunk": 1, "prompt": "p1"}]}
    shots = plan_shots(FMT.mean_shot_seconds_max, timeline, board)
    assert shots[0]["start_ms"] == 0 and shots[-1]["end_ms"] == 12000
    assert all(a["end_ms"] == b["start_ms"] for a, b in zip(shots, shots[1:]))
    assert all(s["end_ms"] - s["start_ms"] <= (5000 if s["motion"] == "aivideo" else 4000) for s in shots)
    assert sum(1 for s in shots if s["motion"] == "aivideo") == 1      # a hero clip is never split
    assert shots[0]["camera"] == "pan_left"


def test_prompt_takes_appearance_from_the_registry_only():
    from studio.render.shotplan import compose
    cast = {c["id"]: c for c in CAST}
    p = compose("miniature painting", {"prompt": "kneels by the river", "framing": "close",
                                        "character_ids": ["rama"]}, cast)
    assert "blue skin" in p and "kneels by the river" in p and p.startswith("miniature painting")
    assert "on the face" in p and "No person's face" not in p


def test_a_shot_that_casts_no_one_asks_for_no_face():
    """Found by the first real run: an uncast 'close' shot of an empty lock drew a stranger's face."""
    from studio.render.shotplan import compose
    p = compose("painted", {"prompt": "An empty lock chamber at night", "framing": "close",
                            "character_ids": []}, {})
    assert "on the face" not in p and "No person's face in frame" in p
    assert "waist up" not in compose("painted", {"prompt": "the Red Sea", "framing": "medium"}, {})


def test_expand_creates_every_season_with_series_steps_recorded(tmp_path, monkeypatch):
    import studio.__main__ as cli
    monkeypatch.setattr(cli, "DB", tmp_path / "s.db")
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    eid, _, root = cli.episode_paths("epic", 1, 1)
    from studio.core.state import Store
    st = Store(tmp_path / "s.db")
    st.upsert_channel(id="epic", name="epic", pack="mythology", format="character-narrative", status="live")
    st.upsert_series(id="epic-s1", channel_id="epic", topic="Ramayana")
    st.create_episode(eid, "epic-s1", 1, "Ramayana")
    st.close()
    root.mkdir(parents=True)
    ep = lambda s, n: {"season": s, "number": n, "title": f"S{s}E{n}", "promise": f"promise {s} {n}",
                       "arc_position": "rise", "cliffhanger": "next"}
    (root / "series.json").write_text(json.dumps({"topic": "Ramayana", "episodes": [ep(1, 1), ep(1, 2), ep(2, 1)]}))
    for name in ("demand.json", "sources.json", "cast.json"):
        (root / name).write_text("[]")
    assert cli.main(["--json", "expand", "--episode", eid]) == 0
    s2 = tmp_path / "channels" / "epic" / "episodes" / "S02EP01"
    assert json.loads((s2 / "episode.json").read_text())["season"] == 2
    assert (s2 / "cast.json").exists()
    st = Store(tmp_path / "s.db")
    assert {r["stage"] for r in st.episode_steps("epic-S02EP01")} >= {"A1", "A2", "A3", "A4"}
    st.close()


def test_prompt_never_carries_a_name_and_always_forbids_lettering():
    """A distilled model draws a name it is given as text on the picture."""
    from studio.render.shotplan import CLEAN_FRAME, compose
    cast = {c["id"]: c for c in CAST}
    p = compose("miniature painting", {"prompt": "kneels by the river", "character_ids": ["rama"]}, cast)
    assert "Rama" not in p and CLEAN_FRAME in p and "watermark" not in p
    assert "insert" not in compose("x", {"prompt": "a culvert", "framing": "insert"}, {})


CHART = {"kind": "bar", "source_ids": ["s1"], "source_label": "Source: s1", "labels": ["A", "B"],
         "values": [3.0, 5.0], "title": "Two numbers"}


def test_a_chart_shot_must_carry_a_spec_citing_known_sources():
    """REQ-023: a chart is drawn from cited numbers, so it must bring them."""
    with pytest.raises(ValidationError):
        StoryboardShot(chunk=0, prompt="the numbers rise", motion="chart")
    board = _board()
    board["shots"][1].update(motion="chart", chart=dict(CHART, source_ids=["s9"]))
    assert any(f.check == "chart" for f in check_storyboard(board, SCRIPT, set(), FMT, sources={"s1"}))
    board["shots"][1]["chart"] = CHART
    assert check_storyboard(board, SCRIPT, set(), FMT, sources={"s1"}) == []


def test_a_chart_is_never_split_and_ambience_is_inherited():
    from studio.render.shotplan import plan_shots
    timeline = [{"beat_id": "b0", "start_ms": 0, "end_ms": 9000, "text": "a"}]
    board = {"ambience": "wind", "shots": [{"chunk": 0, "prompt": "bars", "motion": "chart", "chart": CHART}]}
    shots = plan_shots(FMT.mean_shot_seconds_max, timeline, board)
    assert len(shots) == 1 and shots[0]["chart"] == CHART and shots[0]["ambience"] == "wind"


def test_b5_speaks_each_chunk_in_its_speakers_voice(tmp_path):
    """REQ-021: dialogue in the character's registered voice, narration in the host's,
    and the format's narrator voice when there is no host."""
    from studio.core.config import Pack
    from studio.core.state import Store
    from studio.pipeline import Context, b5_voice
    from studio.providers import mock

    class Recording(mock.MockTTS):
        voices: list[str] = []

        def speak(self, text, out, *, voice, lang="en"):
            self.voices.append(voice)
            return super().speak(text, out, voice=voice, lang=lang)

    tts = Recording()
    st = Store(tmp_path / "s.db")
    (tmp_path / "cast.json").write_text(json.dumps(CAST))
    (tmp_path / "script.json").write_text(json.dumps([
        {"beat_id": "b0", "text": "The prince left at dawn.", "pause_ms": 300},
        {"beat_id": "b0", "text": "I will return.", "pause_ms": 300, "speaker": "rama"},
        {"beat_id": "b1", "text": "He did not.", "pause_ms": 300, "speaker": None}]))
    ctx = Context(episode_id="e", topic="t", root=tmp_path, store=st, cas=None, fmt=FMT,
                  pack=Pack.load("mythology"), providers={"tts": tts, "align": mock.MockAlign()})
    b5_voice(ctx)
    assert tts.voices == ["am_michael", "hm_omega", "am_michael"]
    assert json.loads((tmp_path / "voice_report.json").read_text())["voices"] == ["am_michael", "hm_omega"]
    # REQ-017: a second pass synthesises nothing; an edited line is the only new one.
    tts.voices.clear()
    b5_voice(ctx)
    assert tts.voices == []
    script = json.loads((tmp_path / "script.json").read_text())
    script[1]["text"] = "I will come back."
    (tmp_path / "script.json").write_text(json.dumps(script))
    b5_voice(ctx)
    assert tts.voices == ["hm_omega"]
    st.close()


def test_cuts_inside_a_chunk_land_in_the_pause_after_a_clause():
    """REQ-025: a 9 s chunk cut in three lands its cuts in the pauses after the two
    commas (2.70 s and 6.55 s), not at the even split (3.0 s and 6.0 s) — and never
    takes a clause that would push a piece past its cap."""
    from studio.render.shotplan import plan_shots
    tokens = [f"w{i}," if i in (4, 11) else f"w{i}" for i in range(17)]
    words = [{"word": w, "start": i * 0.55, "end": i * 0.55 + 0.45} for i, w in enumerate(tokens)]
    timeline = [{"beat_id": "b0", "start_ms": 0, "end_ms": 9000, "text": " ".join(tokens)}]
    board = {"shots": [{"chunk": 0, "prompt": "hunters at dusk"}]}
    shots = plan_shots(FMT.mean_shot_seconds_max, timeline, board, words)
    assert [(s["start_ms"], s["end_ms"]) for s in shots] == [(0, 2700), (2700, 6550), (6550, 9000)]
    assert plan_shots(FMT.mean_shot_seconds_max, timeline, board)[0]["end_ms"] == 3000   # no words: even split


def test_a_clause_far_from_the_even_split_does_not_make_a_flash_cut():
    """EP02 shot 44: a comma 0.66 s into a 4.4 s chunk split in two was taken over the
    plain gap near the middle. A clause wins only within half a piece of the target."""
    from studio.render.shotplan import plan_shots
    tokens = ["In", "March,", "tensions", "in", "the", "Middle", "East", "pushed", "one", "grade"]
    words = [{"word": w, "start": i * 0.44, "end": i * 0.44 + 0.4} for i, w in enumerate(tokens)]
    timeline = [{"beat_id": "b0", "start_ms": 0, "end_ms": 4400, "text": " ".join(tokens)}]
    board = {"shots": [{"chunk": 0, "prompt": "tanker"}, {"chunk": 0, "prompt": "manifold"}]}
    first = plan_shots(FMT.mean_shot_seconds_max, timeline, board, words)[0]
    assert first["end_ms"] == 2180          # the gap after "Middle", not the comma at 860


def test_a_storyboard_take_reaches_the_shot_and_only_when_set():
    """A presenter shot that came out with text burned in is re-rendered on a new seed by
    giving it `take: 1` in the storyboard; shots without one are unchanged."""
    from studio.core.schemas import StoryboardShot
    from studio.render.shotplan import plan_shots
    timeline = [{"beat_id": "b0", "start_ms": 0, "end_ms": 2000, "text": "a"},
                {"beat_id": "b0", "start_ms": 2000, "end_ms": 4000, "text": "b"}]
    board = {"shots": [StoryboardShot(chunk=0, prompt="host at the map", motion="presenter", take=1).model_dump(),
                       StoryboardShot(chunk=1, prompt="a ship at sea").model_dump()]}
    shots = plan_shots(FMT.mean_shot_seconds_max, timeline, board)
    assert shots[0]["take"] == 1 and "take" not in shots[1]


def test_clause_snap_never_breaks_a_cap_when_no_gap_fits():
    """Review MINOR: one held word across a boundary used to leave a 4.9 s piece."""
    from studio.render.shotplan import plan_shots
    words = [{"word": "a,", "start": 0.0, "end": 1.0}, {"word": "b", "start": 1.1, "end": 1.9},
             {"word": "c", "start": 2.0, "end": 9.0}]                       # one long held word
    timeline = [{"beat_id": "b0", "start_ms": 0, "end_ms": 9000, "text": "a, b c"}]
    shots = plan_shots(FMT.mean_shot_seconds_max, timeline, {"shots": [{"chunk": 0, "prompt": "held note"}]}, words)
    assert all(s["end_ms"] - s["start_ms"] <= 4000 for s in shots)
    assert shots[0]["start_ms"] == 0 and shots[-1]["end_ms"] == 9000


def test_pace_counts_the_words_the_voice_says_not_the_digits_written():
    from studio.checks import check_durations
    line = [{"text": "In January 2024, the canal handled 702 ocean-going transits.", "start_ms": 0, "end_ms": 5400}]
    assert check_durations([], line) == []          # 14 spoken words in 5.4 s is 156 wpm, not 100


def test_a_format_sets_the_voice_speed():
    from studio.core.config import Format
    from studio.providers import _tts
    assert _tts("kokoro-82m", float(Format.load("data-explainer").providers["tts_speed"])).speed == 0.9
    assert _tts("kokoro-82m").speed == 1.0


def test_the_long_form_description_lists_its_sources_and_keeps_the_ai_notice():
    from types import SimpleNamespace
    from studio.stages.publish import _meta
    src = [{"publisher": "Panama Canal Authority", "title": "Advisory A-04-2024", "year": 2024,
            "url": "https://pancanal.com/a.pdf"}, {"title": "no link"}]
    ctx = SimpleNamespace(read_json=lambda name, default=None: src if name == "sources.json" else default,
                          policy=ChannelPolicy(slug="c", visibility="public"))
    long = _meta(ctx, "youtube-long", "T", "Caption.", ["#Shipping"], "Made with AI.")["description"]
    assert "Sources:\n- Panama Canal Authority, Advisory A-04-2024 (2024): https://pancanal.com/a.pdf" in long
    assert "no link" not in long and long.endswith("Made with AI.")
    short = _meta(ctx, "tiktok", "T", "Caption.", [], "Made with AI.")["description"]
    assert "Sources:" not in short


def test_the_long_form_description_never_lists_a_private_or_local_source():
    from types import SimpleNamespace
    from studio.stages.publish import _meta
    src = [{"publisher": "Ministry", "title": "Notification 07/2023", "year": 2023, "tier": "official_regulation",
            "url": "https://www.example.gov/n.pdf"},
           {"publisher": "Repo", "title": "Rule.java", "tier": "product_source", "url": "file:///home/x/Rule.java"},
           {"publisher": "Repo", "title": "TODO.md", "tier": "product_docs", "url": "file:///home/x/TODO.md"},
           {"publisher": "Product (operator's run)", "title": "Live run", "tier": "product_source",
            "url": "https://product.example/"},
           {"publisher": "Local", "title": "Capture", "tier": "popular", "url": "/home/x/capture.png"}]
    ctx = SimpleNamespace(read_json=lambda name, default=None: src if name == "sources.json" else default,
                          policy=ChannelPolicy(slug="c", visibility="unlisted"))
    long = _meta(ctx, "youtube-long", "T", "Caption.", [], "Made with AI.")["description"]
    assert "https://www.example.gov/n.pdf" in long
    assert "file://" not in long and "/home/" not in long and "TODO" not in long and "operator" not in long


def test_a_channel_link_sits_right_under_the_caption_on_every_youtube_post():
    # The first lines of a description show above "Show more": a channel's link goes there.
    from types import SimpleNamespace
    from studio.stages.publish import _meta
    link = {"url": "https://product.example/", "text": "Try it:"}
    ctx = SimpleNamespace(read_json=lambda name, default=None: default,
                          policy=ChannelPolicy(slug="c", visibility="unlisted", link=link))
    for platform in ("youtube-long", "youtube_shorts"):
        text = _meta(ctx, platform, "T", "Caption.", ["#a"], "Made with AI.")["description"]
        assert text.startswith("Caption.\n\nTry it: https://product.example/\n\n#a"), (platform, text)
    plain = SimpleNamespace(read_json=ctx.read_json, policy=ChannelPolicy(slug="c", visibility="unlisted"))
    assert _meta(plain, "youtube-long", "T", "Caption.", ["#a"], "Made with AI.")["description"] == \
        "Caption.\n\n#a\n\nMade with AI."                # no link: the description is as before


@pytest.mark.parametrize("link", [{"url": "http://product.example/"}, {"text": "Try it"}, {"url": "https://x.example",
                                                                                           "colour": "red"}])
def test_a_channel_link_must_be_https_and_nothing_else(tmp_path, link):
    (tmp_path / "channel.yaml").write_text(json.dumps({"link": link}))
    with pytest.raises(ValueError, match="link"):
        ChannelPolicy.load(tmp_path)


def test_a_channel_link_loads_with_its_text_optional(tmp_path):
    (tmp_path / "channel.yaml").write_text(json.dumps({"link": {"url": "https://product.example/"}}))
    assert ChannelPolicy.load(tmp_path).link == {"url": "https://product.example/", "text": None}


def test_a_line_spoken_too_fast_is_voiced_again_slower(tmp_path):
    from types import SimpleNamespace
    import numpy as np
    import soundfile as sf
    from studio.stages.media import _paced

    class Tts:                                  # 4 words a second at speed 1.0 = 240 wpm
        speed = 1.0
        calls = []

        def speak(self, text, out, *, voice, lang="en", speed=None):
            self.calls.append(speed)
            sf.write(str(out), np.zeros(int(16000 * len(text.split()) / (4 * (speed or 1.0)))), 16000)
            return out

    ctx = SimpleNamespace(path=lambda *p: tmp_path.joinpath(*p), fmt=SimpleNamespace(providers={"tts": "k"}))
    (tmp_path / "vo").mkdir()
    tts, line = Tts(), "the oceans were never what ran short"
    fast = tts.speak(line, tmp_path / "vo" / "a.wav", voice="v")
    slow, speed = _paced(ctx, tts, line, "v", "en", fast)
    assert slow != fast and tts.calls[-1] == speed == round(170 / 240, 3)
    assert _paced(ctx, tts, line, "v", "en", slow)[0] == slow       # in the band now: kept
    assert _paced(ctx, SimpleNamespace(), line, "v", "en", fast) == (fast, None)   # no speed control


def test_the_pace_band_scales_with_the_chosen_speed(tmp_path):
    """The operator chose speed 1.1 (2026-11-28). A band fixed at 185 wpm would slow those lines
    straight back down, so the band is scaled by the base speed: 185 x 1.1 = 203.5 wpm."""
    from types import SimpleNamespace
    import numpy as np
    import soundfile as sf
    from studio.stages.media import _paced

    class Tts:                                  # 3.25 words a second at speed 1.0 = 195 wpm
        speed = 1.1
        calls = []

        def speak(self, text, out, *, voice, lang="en", speed=None):
            self.calls.append(speed)
            sf.write(str(out), np.zeros(int(16000 * len(text.split()) / 3.25)), 16000)
            return out

    ctx = SimpleNamespace(path=lambda *p: tmp_path.joinpath(*p), fmt=SimpleNamespace(providers={"tts": "k"}))
    (tmp_path / "vo").mkdir()
    tts, line = Tts(), "the oceans were never what ran short"
    wav = tts.speak(line, tmp_path / "vo" / "a.wav", voice="v")
    assert _paced(ctx, tts, line, "v", "en", wav) == (wav, 1.1)      # 195 wpm is inside 203.5


def test_stills_take_the_channel_host_and_cutaway_styles_else_the_episode_style():
    """EP02's painted episode style made the host look painted, and then the painted cutaways beside
    her photographed shots did the same (operator and B7E, 2026-11-28)."""
    from studio.stages.media import _still_style
    board = {"style": "editorial illustration, painted finish"}
    host, cutaway = {"character_ids": ["host-01"]}, {"character_ids": []}
    assert _still_style("a 35mm portrait", "a 35mm landscape", board, host) == "a 35mm portrait"
    assert _still_style("a 35mm portrait", "a 35mm landscape", board, cutaway) == "a 35mm landscape"
    assert _still_style("a 35mm portrait", None, board, cutaway) == board["style"]   # no cutaway_style
    assert _still_style(None, None, board, host) == board["style"]                   # neither: as before


def test_pauses_are_capped_by_the_format():
    from studio.stages.media import _pauses
    chunks = [{"beat_id": "b1", "pause_ms": 1000}, {"beat_id": "b1", "pause_ms": 200},
              {"beat_id": "b1", "pause_ms": 800}, {"beat_id": "b2", "pause_ms": 1200}]
    assert _pauses(chunks, {"pause_cap_ms": 300, "beat_pause_cap_ms": 500}) == [300, 200, 500, 500]
    assert _pauses(chunks, {}) == [1000, 200, 800, 1200]                 # no caps: as written


def test_a_channel_sets_its_own_pace_and_the_format_default_stays(tmp_path):
    """P-004 (2026-12-05): cartoon dialogue sounded rushed at the faceless format's speed 1.1 and
    250/400 ms pause caps, which were tuned for a narrator. A channel may set its own."""
    from studio.core.config import ChannelPolicy
    fmt = Format.load("faceless")
    assert ChannelPolicy.load(tmp_path).apply(fmt) is fmt
    (tmp_path / "channel.yaml").write_text("tts_speed: 1.0\npause_cap_ms: 700\nbeat_pause_cap_ms: 1000\n")
    paced = ChannelPolicy.load(tmp_path).apply(fmt).providers
    assert (paced["tts_speed"], paced["pause_cap_ms"], paced["beat_pause_cap_ms"]) == (1.0, 700, 1000)
    assert fmt.providers["tts_speed"] == 1.1 and fmt.providers["pause_cap_ms"] == 250
    (tmp_path / "channel.yaml").write_text("tts_speed: 2.5\n")
    with pytest.raises(ValueError, match="tts_speed"):
        ChannelPolicy.load(tmp_path)


def test_a_line_heard_wrong_is_voiced_again_and_the_closest_take_kept(tmp_path):
    """Task 10 (09-LANDSCAPE item 14): a line over WER_LIMIT is retaken slower, retakes stop
    at the first pass, a worse retake never replaces a better take, and an aligner that does
    not transcribe triggers nothing."""
    from types import SimpleNamespace
    import numpy as np
    import soundfile as sf
    from studio.stages.media import _retaken

    class Tts:
        speed = 1.0

        def __init__(self):
            self.calls = []

        def speak(self, text, out, *, voice, lang="en", speed=None):
            self.calls.append(speed)
            sf.write(str(out), np.zeros(1600), 16000)
            out.with_suffix(".speed").write_text(str(speed))
            return out

    class Align:                                # WER by the speed the take was spoken at
        def __init__(self, wer_at):
            self.wer_at, self.last_wer = wer_at, None

        def align(self, audio, text):
            sp = audio.with_suffix(".speed")
            self.last_wer = self.wer_at.get(float(sp.read_text()) if sp.exists() else 1.0)
            return [{"word": text, "start": 0.0, "end": 0.1}]

    ctx = SimpleNamespace(path=lambda *p: tmp_path.joinpath(*p), fmt=SimpleNamespace(providers={"tts": "k"}))
    (tmp_path / "vo").mkdir()
    base = tmp_path / "base.wav"
    sf.write(str(base), np.zeros(1600), 16000)
    args = ("spoken", "written", "v", "en", base, 1.0)

    tts = Tts()                                 # first retake passes: no second one
    wav, _, wer, tried = _retaken(ctx, tts, Align({1.0: 0.4, 0.94: 0.1}), *args)
    assert (wer, tried, tts.calls) == (0.1, [0.4, 0.1], [0.94]) and wav != base

    tts = Tts()                                 # both fail: the closer one is kept
    wav, _, wer, tried = _retaken(ctx, tts, Align({1.0: 0.4, 0.94: 0.2, 0.88: 0.3}), *args)
    assert (wer, tried) == (0.2, [0.4, 0.2, 0.3]) and wav.with_suffix(".speed").read_text() == "0.94"

    tts = Tts()                                 # passes first time, or no transcript: untouched
    for wer_at in ({1.0: 0.1}, {}):
        assert _retaken(ctx, tts, Align(wer_at), *args)[0] == base and tts.calls == []


def test_storyboard_refuses_a_still_that_asks_for_the_shape_of_the_world():
    from studio.checks import GEOGRAPHY
    assert GEOGRAPHY.search("The Earth seen from space, a route to Japan")
    assert GEOGRAPHY.search("a glowing globe") and GEOGRAPHY.search("an old world map on the wall")
    assert not GEOGRAPHY.search("a container ship on a vast open ocean, seen from the lock wall")


def test_a_remix_with_room_tone_writes_the_same_bytes(tmp_path):
    import subprocess
    from studio.render.assemble import mix_audio
    vo = tmp_path / "vo.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=220:d=1.5", "-ar", "48000", str(vo)],
                   check=True)
    a = mix_audio(vo, None, tmp_path / "a.wav", room_tone_db=-60)
    b = mix_audio(vo, None, tmp_path / "b.wav", room_tone_db=-60)
    assert a.read_bytes() == b.read_bytes()


def test_a_vertical_hook_is_its_own_line_cut_at_a_word_never_a_stub():
    from studio.stages.media import _hook
    line = "By August 2023, more than 160 ships were waiting at both ends of the canal for a slot to cross, some for three weeks"
    hook = _hook(line)
    assert "Hook for" not in hook and len(hook) <= 100
    assert hook.endswith("…") and line.startswith(hook[:-1])
    assert line.split()[len(hook[:-1].split()) - 1].rstrip(",") == hook[:-1].split()[-1]   # whole words only
    assert _hook("  Short   line.  ") == "Short line."


def test_a_vertical_spans_its_whole_clippable_beat_not_one_chunk():
    """EP02 posted 1-second verticals: each clippable voice-over chunk was cut on its own."""
    from studio.stages.media import _clip_spans
    beats = {"hook": {"clippable": True}, "setup": {"clippable": False}, "payoff": {"clippable": True}}
    timeline = [{"beat_id": "hook", "start_ms": 0, "end_ms": 4000, "text": "Ships slowed."},
                {"beat_id": "hook", "start_ms": 4200, "end_ms": 9000, "text": "On every route."},
                {"beat_id": "setup", "start_ms": 9200, "end_ms": 20000, "text": "Not clipped."},
                {"beat_id": "payoff", "start_ms": 20000, "end_ms": 60000, "text": "First half."},
                {"beat_id": "payoff", "start_ms": 60000, "end_ms": 115000, "text": "Second half."},
                {"beat_id": "hook", "start_ms": 115000, "end_ms": 118000, "text": "A later run."}]
    spans = _clip_spans(timeline, beats, max_ms=90_000)
    assert [(s["beat_id"], s["start_ms"], s["end_ms"], s["text"]) for s in spans] == [
        ("hook", 0, 9000, "Ships slowed."),            # both chunks, one vertical
        ("payoff", 20000, 60000, "First half."),       # ends on the last sentence that fits 90 s
        ("hook", 115000, 118000, "A later run.")]      # a beat that recurs later is its own moment


def test_a_single_chunk_longer_than_the_cap_is_cut_at_the_cap():
    from studio.stages.media import _clip_spans
    spans = _clip_spans([{"beat_id": "b", "start_ms": 1000, "end_ms": 200_000, "text": "Long."}],
                        {"b": {"clippable": True}}, max_ms=90_000)
    assert [(s["start_ms"], s["end_ms"]) for s in spans] == [(1000, 91_000)]
