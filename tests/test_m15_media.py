"""Real-file tests for the M1.5 media units: captions (LLD §2.6), music and mix
(§2.7) and chunk level matching (§2.4). Each builds actual audio or video with
FFmpeg and runs the existing check against the output as the independent oracle."""

import subprocess
from pathlib import Path

from studio.checks import _loudness, check_captions, check_master
from studio.core.config import PlatformSpec
from studio.providers.music import LibraryMusic, ProceduralMusic, _freq, LOOP_S
from studio.render.assemble import _mix_chain, match_levels, mix_audio
from studio.render.captions import build_cues, burn_captions

FF = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
YT = PlatformSpec.load("youtube-long")
VERT = PlatformSpec.load("vertical")


def _words(n: int, step: float = 0.35) -> list[dict]:
    return [{"word": f"word{i}" + ("." if i % 9 == 8 else ""), "start": i * step,
             "end": i * step + step * 0.9} for i in range(n)]


def test_cues_pass_check_captions_on_both_geometries():
    for spec in (YT, VERT):
        cues = build_cues(_words(60), spec)
        assert cues and check_captions(cues, spec) == []
        assert all(len(c["lines"]) <= 2 for c in cues)


def test_a_long_pause_ends_a_cue():
    words = [{"word": "before", "start": 0.0, "end": 0.3}, {"word": "after", "start": 2.0, "end": 2.3}]
    assert len(build_cues(words, YT)) == 2


def _dialogues(ass: Path) -> list[list[str]]:
    rows = [ln for ln in ass.read_text(encoding="utf-8").splitlines() if ln.startswith("Dialogue:")]
    return [ln.split(",", 9) for ln in rows]


def _plain(text: str) -> str:
    import re
    return re.sub(r"\{[^}]*\}", "", text)


def test_the_spoken_word_is_highlighted_one_event_per_word(tmp_path: Path):
    from studio.render.captions import HIGHLIGHT, _ts, write_ass
    words = _words(4)
    cues = build_cues(words, YT)
    assert len(cues) == 1
    rows = _dialogues(write_ass(cues, YT, tmp_path / "c.ass"))
    assert len(rows) == 4
    for k, row in enumerate(rows):
        text = row[9]
        assert row[1] == _ts(words[k]["start"])
        assert text.count(HIGHLIGHT) == 1
        assert f"{HIGHLIGHT}}}word{k}{{" in text
        assert _plain(text) == r"\N".join(cues[0]["lines"])
    assert rows[-1][2] == _ts(cues[0]["end"])
    assert all(a[2] == b[1] for a, b in zip(rows, rows[1:]))   # no flicker between words


def test_a_two_line_cue_keeps_its_line_break_when_highlighted(tmp_path: Path):
    from studio.render.captions import write_ass
    words = [{"word": w, "start": i * 0.3, "end": i * 0.3 + 0.25}
             for i, w in enumerate("the canal runs on its lakes and its lakes run on rain".split())]
    cues = build_cues(words, VERT)
    two = [c for c in cues if len(c["lines"]) == 2]
    assert two, "fixture must produce a two-line cue"
    rows = _dialogues(write_ass(two, VERT, tmp_path / "c.ass"))
    assert {_plain(r[9]) for r in rows} == {r"\N".join(c["lines"]) for c in two}


def test_no_highlight_keeps_one_static_event_per_cue(tmp_path: Path):
    from studio.render.captions import write_ass
    cues = build_cues(_words(20), YT)
    rows = _dialogues(write_ass(cues, YT, tmp_path / "c.ass", highlight=None))
    assert len(rows) == len(cues) and not any("{" in r[9] for r in rows)


def test_burn_captions_renders_a_file(tmp_path: Path):
    src = tmp_path / "in.mp4"
    subprocess.run(FF + ["-f", "lavfi", "-i", "color=c=navy:s=640x360:d=3", "-r", "30",
                         "-pix_fmt", "yuv420p", str(src)], check=True, capture_output=True)
    out, cues = burn_captions(src, _words(8), tmp_path / "out.mp4", spec=YT)
    assert out.stat().st_size > 0 and cues
    assert check_captions(cues, YT) == []


def test_procedural_music_is_cleared_everywhere_and_the_right_length(tmp_path: Path):
    man = ProceduralMusic().score("devotional", 12000, tmp_path / "bed.wav")
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                "-of", "csv=p=0", man["file"]], capture_output=True, text=True,
                               check=True).stdout)
    assert abs(dur - 12.0) < 0.1
    assert "youtube-long" in man["cleared_for"] and man["licence"]


def test_loop_frequencies_are_periodic_in_the_loop():
    assert all(abs(_freq(n) * LOOP_S - round(_freq(n) * LOOP_S)) < 1e-9 for n in range(30, 80))


def test_empty_library_returns_none(tmp_path: Path):
    (tmp_path / "manifest.json").write_text('{"tracks": []}')
    assert LibraryMusic(tmp_path / "manifest.json").score("calm", 5000, tmp_path / "x.wav") is None


def test_mix_highpasses_the_music_at_200hz():
    chain, beds = _mix_chain(music=True, duck_db=12, hp_hz=200, room_tone_db=-58)
    assert "highpass=f=200" in chain and beds == 2


def test_uncleared_track_blocks_lock3(tmp_path: Path):
    master = tmp_path / "m.mp4"
    subprocess.run(FF + ["-f", "lavfi", "-i", "testsrc2=s=320x180:d=3:r=30", "-f", "lavfi",
                         "-i", "sine=f=220:d=3", "-shortest", "-pix_fmt", "yuv420p", str(master)],
                   check=True, capture_output=True)
    track = {"id": "t1", "cleared_for": ["youtube-long"]}
    found = [f.check for f in check_master(master, ["youtube-long", "tiktok"], track)]
    assert "music_clearance" in found


def test_mix_with_music_and_room_tone_meets_loudness(tmp_path: Path):
    vo = tmp_path / "vo.wav"
    subprocess.run(FF + ["-f", "lavfi", "-i", "sine=f=180:d=8", "-af", "volume=-12dB",
                         "-ar", "48000", "-ac", "1", str(vo)], check=True, capture_output=True)
    bed = ProceduralMusic().score("calm", 8000, tmp_path / "bed.wav")
    out = mix_audio(vo, Path(bed["file"]), tmp_path / "mix.wav", room_tone_db=-58)
    lvl = _loudness(out)
    assert -16 <= lvl["input_i"] <= -12 and lvl["input_tp"] <= -1.0


def test_level_matching_brings_chunks_within_2_lu(tmp_path: Path):
    wavs = []
    for i, gain in enumerate((-4, -22)):
        w = tmp_path / f"c{i}.wav"
        subprocess.run(FF + ["-f", "lavfi", "-i", "sine=f=200:d=3", "-af", f"volume={gain}dB",
                             "-ar", "48000", "-ac", "1", str(w)], check=True, capture_output=True)
        wavs.append(w)
    before = [_loudness(w)["input_i"] for w in wavs]
    assert abs(before[0] - before[1]) > 2
    after = [_loudness(w)["input_i"] for w in match_levels(wavs, target_lufs=-20)]
    assert abs(after[0] - after[1]) <= 2


def test_level_matching_leaves_the_take_alone_and_repeats_exactly(tmp_path: Path):
    """A levelled take measured -19 LUFS, outside the tolerance, so every B5 run gained the cached
    take again in place and alimiter shifted it 5 ms. vo_en.wav changed, and with it every presenter
    clip key: E02 re-rendered nine LongCat shots after a storyboard-only edit (2026-12-09)."""
    import hashlib
    w = tmp_path / "take.wav"
    subprocess.run(FF + ["-f", "lavfi", "-i", "sine=f=200:d=3", "-af", "volume=-4dB",
                         "-ar", "48000", "-ac", "1", str(w)], check=True, capture_output=True)
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    source = sha(w)
    first = [sha(p) for p in match_levels([w], target_lufs=-20)]
    second = [sha(p) for p in match_levels([w], target_lufs=-20)]
    assert sha(w) == source and first == second and first != [source]


def test_no_orphan_word_and_no_line_ends_on_a_weak_word():
    """From the first real film: 'came.' alone on screen, and '...one warns the'."""
    from studio.render.captions import WEAK
    text = ("The Mouse, recognizing his roar, came. One praises the small; one warns the "
            "strong, and the oldest versions never agree on which lesson the story keeps.")
    words = [{"word": t, "start": i * 0.3, "end": i * 0.3 + 0.25} for i, t in enumerate(text.split())]
    cues = build_cues(words, YT)
    assert all(len(c["lines"]) <= 2 for c in cues)
    assert all(len(" ".join(c["lines"]).split()) > 1 for c in cues)
    assert not any(ln.split()[-1].lower().strip(",;:") in WEAK for c in cues for ln in c["lines"])
    assert [w for c in cues for ln in c["lines"] for w in ln.split()] == text.split()


def test_ambience_follows_the_shots_and_sits_far_under_the_voice(tmp_path: Path):
    """REQ-027: a bed per place, held across shots that share it, silent where none."""
    from studio.checks import _loudness
    from studio.render.ambience import runs, scene_track
    shots = [{"start_ms": 0, "end_ms": 2000, "ambience": "wind"},
             {"start_ms": 2000, "end_ms": 3500, "ambience": "wind"},
             {"start_ms": 3500, "end_ms": 5000, "ambience": "none"},
             {"start_ms": 5000, "end_ms": 7000, "ambience": "fire"}]
    assert runs(shots) == [("wind", 0, 3500), ("none", 3500, 5000), ("fire", 5000, 7000)]
    out = scene_track(shots, tmp_path / "amb.wav")
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(out)], capture_output=True, text=True, check=True).stdout)
    assert abs(dur - 7.0) < 0.05
    assert _loudness(out)["input_i"] < -28
    assert scene_track([{"start_ms": 0, "end_ms": 1000, "ambience": "none"}], tmp_path / "x.wav") is None


def test_every_ambience_kind_renders(tmp_path: Path):
    from studio.render.ambience import BEDS, bed
    for kind in BEDS:
        assert bed(kind, 1500, tmp_path / f"{kind}.wav").stat().st_size > 100_000


def test_mix_carries_the_ambience_bed(tmp_path: Path):
    from studio.render.assemble import mix_audio
    from studio.render.ambience import bed
    vo = tmp_path / "vo.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:d=3:r=48000",
                    str(vo)], check=True, capture_output=True)
    out = mix_audio(vo, None, tmp_path / "m.wav", room_tone_db=-60.0, ambience=bed("rain", 3000, tmp_path / "r.wav"))
    assert out.exists()


def test_room_tone_without_music_mixes(tmp_path: Path):
    """An empty music library returns no track; the real run still adds room tone.
    The unused sidechain key used to leave the graph unconnected."""
    from studio.render.assemble import mix_audio
    vo = tmp_path / "vo.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:d=2:r=48000",
                    str(vo)], check=True, capture_output=True)
    assert mix_audio(vo, None, tmp_path / "m.wav", room_tone_db=-60.0).exists()
