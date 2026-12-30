"""R1 and LOCK 0 of the motion format (F3, P2): the reference measures, the director's style,
style_ref.json and STYLE.md, the lock that binds a person's decision to one exact style, and the
sample composition. Known-bad and known-good for each check. Hyperframes tests skip where the
pinned tool (data/tools/hyperframes, P0) is not installed."""

import json
import subprocess

import pytest
from pydantic import ValidationError

from studio import __main__ as cli
from studio import style
from studio.core.schemas import StyleRef

HF = (style.HF_DIR / "node_modules" / ".bin" / "hyperframes").exists()
needs_hf = pytest.mark.skipif(not HF, reason="Hyperframes is not installed in data/tools/hyperframes")


@pytest.fixture
def studio(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "DB", tmp_path / "studio.db")
    monkeypatch.setattr(cli, "ROOT", tmp_path)

    def call(*argv) -> tuple[int, dict]:
        code = cli.main(["--json", *argv])
        out = capsys.readouterr().out
        return code, json.loads(out) if out.strip().startswith("{") else {}

    return call


def _colours(path, *colours, each=2):
    """A clip of solid colours, `each` seconds apart: its cuts are known exactly."""
    inputs = [x for c in colours for x in ("-f", "lavfi", "-i", f"color=c={c}:s=320x180:r=25:d={each}")]
    joined = "".join(f"[{i}:v]" for i in range(len(colours))) + f"concat=n={len(colours)}:v=1:a=0[v]"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *inputs, "-filter_complex", joined,
                    "-map", "[v]", "-pix_fmt", "yuv420p", str(path)], capture_output=True, check=True)
    return path


def _style(**over):
    base = {"type_feel": "Heavy sans, two short centred lines", "caption_place": "lower_third",
            "caption_case": "upper", "words_per_cue": 3, "highlight_word": True, "background": "#101820",
            "text": "#f5f1e6", "accent": "#ffb703", "ease": "power3.out", "enter_ms": 450, "transition": "fade",
            "hook": "A question in big type in the first second", "ending": "A question to the viewer, then a cut",
            "cites": {k: ["R01"] for k in ("type", "caption", "colours", "motion", "hook", "ending")}}
    return {**base, **over}


# -- measures --------------------------------------------------------------------

def test_the_palette_finds_the_colours_a_video_is_made_of(tmp_path):
    rows = style.palette(_colours(tmp_path / "c.mp4", "red", "blue", each=3), k=3)
    rgb = [tuple(int(r["hex"][i:i + 2], 16) for i in (1, 3, 5)) for r in rows[:2]]
    assert any(r > 200 and b < 60 for r, g, b in rgb) and any(b > 200 and r < 60 for r, g, b in rgb), rows
    assert sum(r["share"] for r in rows) == pytest.approx(1.0, abs=0.01)
    assert rows[0]["share"] >= rows[-1]["share"]


def test_words_per_minute_counts_only_the_stretch_someone_speaks():
    words = [{"word": "w", "start": 10 + i * 0.5, "end": 10.4 + i * 0.5} for i in range(20)]
    assert style.words_per_min(words) == pytest.approx(20 / 9.9 * 60, rel=0.01)
    assert style.words_per_min(words[:3]) is None, "a few words are not a pace"


def test_measure_reads_every_hyperframes_measure(tmp_path, monkeypatch):
    clip = _colours(tmp_path / "c.mp4", "red", "blue")
    canned = {
        ("measure", "cuts"): {"start": 0, "end": 60, "cuts": [{"t": t} for t in range(5, 60, 5)],
                              "shots": [{"seconds": 5.0}] * 12},
        ("measure", "look"): {"luma": 120.0, "contrast": 40.0, "saturation": 0.3, "warmth": 2.0},
        ("measure", "events"): {"events": [{"type": "appear"}, {"type": "change"}, {"type": "hold"}]},
    }
    audio = {"items": [{"kind": {"value": "music"}, "loudness": {"lufsIntegrated": -14.0},
                        "onsets": {"events": [{"strength": 0.9}, {"strength": 0.2}, {"strength": 0.7}]}}]}
    monkeypatch.setattr(style, "_hf_json", lambda *a: audio if a[0] == "audio" else canned[a[:2]])
    words = [{"word": "w", "start": i * 0.4, "end": i * 0.4 + 0.3} for i in range(100)]
    m = style.measure_video(clip, transcribe=lambda v: words)
    assert m["cuts_per_min"] == 11.0 and m["shot_mean_s"] == 5.0 and m["screen_changes_per_min"] == 2.0
    assert m["onsets_per_min"] == 2.0, "only onsets at or over ONSET_STRENGTH count"
    assert m["loudness_lufs"] == -14.0 and m["sound"] == "music" and 140 < m["words_per_min"] < 160
    assert m["palette"]


@needs_hf
def test_hyperframes_finds_the_cuts_of_a_real_clip(tmp_path):
    clip = _colours(tmp_path / "c.mp4", "red", "blue", "green", each=2)
    cuts = style._hf_json("measure", "cuts", str(clip))
    assert [round(c["t"]) for c in cuts["cuts"]] == [2, 4]


def test_a_youtube_reference_is_measured_only_from_what_the_agent_gives(studio, tmp_path):
    studio("refs", "add", "--channel", "m", "--url", "https://www.youtube.com/shorts/abc")
    with pytest.raises(SystemExit, match="never downloaded"):
        studio("refs", "measure", "--channel", "m", "--id", "R01")
    (tmp_path / "t.txt").write_text(" ".join(["शब्द"] * 150))
    (tmp_path / "frames.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    code, out = studio("refs", "measure", "--channel", "m", "--id", "R01", "--transcript", str(tmp_path / "t.txt"),
                       "--seconds", "60", "--sheet", str(tmp_path / "frames.jpg"))
    ref = out["measured"][0]
    assert code == 0 and ref["measures"] == {"seconds": 60.0, "words_per_min": 150.0}
    assert ref["sheet"] == "data/references/m/R01.sheet.jpg" and (tmp_path / ref["sheet"]).exists()


def test_combine_averages_each_measure_and_names_its_sources():
    refs = [{"id": "R01", "measures": {"cuts_per_min": 20, "palette": [{"hex": "#000000", "share": 0.6}]}},
            {"id": "R02", "measures": {"cuts_per_min": 30, "words_per_min": 150}}]
    out = style.combine(refs)
    assert out["cuts_per_min"] == {"value": 25.0, "from": ["R01", "R02"]}
    assert out["words_per_min"] == {"value": 150.0, "from": ["R02"]}
    assert out["palette"][0]["ref"] == "R01"


# -- the style -------------------------------------------------------------------

def test_a_style_must_be_readable_cited_and_licensed():
    StyleRef.model_validate(_style())
    with pytest.raises(ValidationError, match="4.5:1"):
        StyleRef.model_validate(_style(text="#333333"))
    with pytest.raises(ValidationError, match="4.5:1"):
        StyleRef.model_validate(_style(accent="#203040"))
    with pytest.raises(ValidationError, match="hook"):
        StyleRef.model_validate(_style(cites={k: ["R01"] for k in ("type", "caption", "colours", "motion", "ending")}))
    with pytest.raises(ValidationError):
        StyleRef.model_validate(_style(font="Some Brand Font"))


def _registered(studio, tmp_path, clip_colours=("red", "blue")):
    clip = _colours(tmp_path / "ref.mp4", *clip_colours)
    studio("refs", "add", "--channel", "m", "--file", str(clip))
    refs = json.loads((tmp_path / "channels" / "m" / "references.json").read_text())
    refs[0]["measures"] = {"cuts_per_min": 24.0, "words_per_min": 160.0}
    (tmp_path / "channels" / "m" / "references.json").write_text(json.dumps(refs))


def _ingest(studio, tmp_path, **over):
    p = tmp_path / "style_in.json"
    p.write_text(json.dumps(_style(**over)))
    return studio("refs", "style", "--channel", "m", "--input", str(p))


def test_study_needs_every_reference_measured(studio, tmp_path):
    with pytest.raises(SystemExit, match="measure every reference"):
        studio("refs", "study", "--channel", "m")
    _registered(studio, tmp_path)
    code, out = studio("refs", "study", "--channel", "m")
    brief = out["brief"]
    assert code == 0 and brief["agent"] == "studio-director" and brief["stage"] == "R1"
    assert brief["measured"]["cuts_per_min"]["value"] == 24.0 and brief["then"][:3] == ["studio", "refs", "style"]


def test_style_writes_the_json_and_keeps_the_operators_style_md(studio, tmp_path):
    _registered(studio, tmp_path)
    (tmp_path / "channels" / "m" / "STYLE.md").write_text("# House rules\n\nNo prices on screen.\n")
    code, out = _ingest(studio, tmp_path)
    doc = json.loads((tmp_path / "channels" / "m" / "style_ref.json").read_text())
    assert code == 0 and doc["judged"]["accent"] == "#ffb703" and doc["measured"]["cuts_per_min"]["from"] == ["R01"]
    md = (tmp_path / "channels" / "m" / "STYLE.md").read_text()
    assert md.startswith("# House rules") and "No prices on screen." in md and "24.0 cuts/min (R01)" in md
    _ingest(studio, tmp_path, accent="#ff6b6b")
    md = (tmp_path / "channels" / "m" / "STYLE.md").read_text()
    assert md.count(style.MD_BEGIN) == 1 and "#ff6b6b" in md and "No prices on screen." in md


def test_style_refuses_a_citation_of_no_reference(studio, tmp_path):
    _registered(studio, tmp_path)
    with pytest.raises(SystemExit, match="R07"):
        _ingest(studio, tmp_path, cites={k: ["R07"] for k in ("type", "caption", "colours", "motion", "hook", "ending")})


def test_lock0_opens_for_one_exact_style_and_only_by_a_person(studio, tmp_path):
    _registered(studio, tmp_path)
    _, out = _ingest(studio, tmp_path)
    assert out["status"]["approved"] is False and "studio approve m LOCK0_STYLE" in out["status"]["why"]
    assert studio("approve", "m", "LOCK0_STYLE", "--as", "Pawan")[0] == 0
    assert style.style_status("m")["approved"] is True
    _ingest(studio, tmp_path)
    assert style.style_status("m")["approved"] is True, "the same style again keeps its decision"
    _ingest(studio, tmp_path, transition="slide")
    assert style.style_status("m")["approved"] is False, "a new style needs a new decision"
    studio("approve", "m", "LOCK0_STYLE", "--as", "Pawan")
    p = tmp_path / "channels" / "m" / "style_ref.json"
    doc = json.loads(p.read_text())
    doc["judged"]["accent"] = "#00ff00"
    p.write_text(json.dumps(doc))
    status = style.style_status("m")
    assert status["approved"] is False and "changed since" in status["why"], "a hand edit is not what was approved"


def test_list_reports_the_style(studio):
    _, out = studio("refs", "list", "--channel", "m")
    assert out["style"]["approved"] is False and out["style"]["style"] is None


# -- the sample ------------------------------------------------------------------

def _doc(**over):
    return {"judged": {**StyleRef.model_validate(_style(**over)).model_dump()}}


def test_the_sample_carries_the_style_and_loads_nothing_remote(monkeypatch, tmp_path):
    html = style.sample_html(_doc(), "एक अंदाज़, हर वीडियो में", "one style, every video")
    assert "#101820" in html and "#ffb703" in html and "power3.out" in html and "ONE STYLE, EVERY VIDEO" in html
    assert 'CUE_N = 3' in html and "{{" not in html
    bad = tmp_path / "bad.html"
    bad.write_text(style.SAMPLE_TEMPLATE.read_text().replace("assets/gsap.min.js", "https://cdn.example/gsap.js"))
    monkeypatch.setattr(style, "SAMPLE_TEMPLATE", bad)
    with pytest.raises(ValueError, match="remote"):
        style.sample_html(_doc(), "एक", "one")


def test_sample_needs_a_style(studio):
    with pytest.raises(SystemExit, match="no style"):
        studio("refs", "sample", "--channel", "m")


@needs_hf
def test_the_sample_composition_passes_hyperframes_lint(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text(style.sample_html(_doc(), "एक अंदाज़", "one style"))
    (tmp_path / "assets" / "gsap.min.js").write_bytes(style.GSAP.read_bytes())
    (tmp_path / "assets" / "font.ttf").write_bytes(style.FONT_FILES["Noto Sans Devanagari"].read_bytes())
    out = json.loads(style.hyperframes("lint", str(tmp_path), "--json"))
    assert out["ok"] and out["errorCount"] == 0, out["findings"]


def test_hyperframes_never_reaches_the_windows_gpu(monkeypatch, tmp_path):
    """Known-bad: a render with /dev/dxg in reach hung the Windows display twice (2026-12-30)."""
    seen = {}

    def run(cmd, **kw):
        seen.update(cmd=cmd, env=kw["env"])
        return subprocess.CompletedProcess(cmd, 0, "{}", "")

    dxg = tmp_path / "dxg"
    dxg.write_text("")
    monkeypatch.setattr(style, "DXG", dxg)
    monkeypatch.setattr(style, "NO_GPU", ["unshare", "-rm", "sh", "-c", "mask", str(dxg)])
    monkeypatch.setattr(style, "_chrome", lambda: "/x/chrome")
    monkeypatch.setattr(style, "_node", lambda: "/x/node")
    monkeypatch.setattr(style.subprocess, "run", run)
    if not HF:
        pytest.skip("Hyperframes is not installed")
    style.hyperframes("render", "p", "-o", "o.mp4")
    assert seen["cmd"][:2] == ["unshare", "-rm"] and seen["cmd"].index("render") > seen["cmd"].index(str(dxg))
    assert seen["env"]["HYPERFRAMES_BROWSER_PATH"] == "/x/chrome" and "/x/node" in seen["cmd"]


def test_the_windows_node_is_never_used(monkeypatch):
    monkeypatch.setattr(style.shutil, "which", lambda name: "/mnt/c/nvm4w/nodejs/node")
    node = style._node() if list((style.Path.home() / ".nvm" / "versions" / "node").glob("v*/bin/node")) else None
    assert node is None or not node.startswith("/mnt/")


def test_the_gpu_mask_really_hides_the_device():
    if not style.DXG.exists():
        pytest.skip("no /dev/dxg on this machine")
    out = subprocess.run([*style.NO_GPU, "stat", "-c", "%t:%T", str(style.DXG)], capture_output=True, text=True,
                         check=True).stdout.strip()
    assert out == "1:3", "inside the namespace /dev/dxg must be /dev/null"
