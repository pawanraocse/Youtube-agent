"""The motion format's shots (F3, P4): the MotionShot contract, the page each template makes, the cache
key, and the Hyperframes provider with its drawn.py fallback. Known-bad and known-good for each check.
The two real renders skip where Hyperframes or a headless Chrome is not installed."""

import json
import subprocess

import pytest
from pydantic import ValidationError

from studio import style as hf
from studio.core.schemas import MOTION_TYPES, MotionShot
from studio.providers import _motion
from studio.providers.hyperframes import HyperframesMotion, MockMotion
from studio.render import drawn
from studio.render.motion import compose

STYLE = {"font": "Noto Sans Devanagari", "weight": 800, "background": "#dbe7fc", "text": "#1d2b5c",
         "accent": "#8a4f00", "ease": "power3.out", "enter_ms": 450, "transition": "fade",
         "caption_case": "upper", "highlight_word": True}
HF = (hf.HF_DIR / "node_modules" / ".bin" / "hyperframes").exists() and hf.GSAP.exists()


def _chrome() -> bool:
    try:
        drawn.chrome_binary()
        return True
    except RuntimeError:
        return False


def _still(path, colour="red"):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    f"color=c={colour}:s=64x36", "-frames:v", "1", str(path)], capture_output=True, check=True)
    return path


def _clip(path, seconds, size="1920x1080"):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    f"color=c=black:s={size}:r=30:d={seconds}", "-pix_fmt", "yuv420p", str(path)],
                   capture_output=True, check=True)


def _ok(kind, tmp_path):
    img = str(_still(tmp_path / "s.png"))
    return {"title": dict(title="पैसा बचाने के तीन तरीके"), "kinetic_text": dict(text="पहले बचत फिर ख़र्च"),
            "number": dict(title="Saved", value=60000, prefix="₹"), "list": dict(title="Start", items=["a", "b"]),
            "chart": dict(title="Spend", items=["Rent", "Food"], values=[1, 2], source="Example"),
            "compare": dict(left_title="A", left=["x"], right_title="B", right=["y"]),
            "quote": dict(text="Whoever saves moves ahead", source="A saying"),
            "still_overlay": dict(image=img), "map": dict(image=img, pins=[{"x": 0.5, "y": 0.5, "label": "Delhi"}])}[kind]


# -- the contract ----------------------------------------------------------------

@pytest.mark.parametrize("kind", MOTION_TYPES)
def test_every_type_takes_its_own_fields_and_refuses_without_them(kind, tmp_path):
    MotionShot(type=kind, duration_ms=3000, **_ok(kind, tmp_path))
    with pytest.raises(ValidationError, match=f"a {kind} shot needs"):
        MotionShot(type=kind, duration_ms=3000)


def test_bad_shots_are_refused():
    with pytest.raises(ValidationError, match="one value per label"):
        MotionShot(type="chart", duration_ms=3000, title="t", items=["a", "b"], values=[1], source="s")
    with pytest.raises(ValidationError, match="at least two"):
        MotionShot(type="list", duration_ms=3000, title="t", items=["a"])
    with pytest.raises(ValidationError, match="word_times"):
        MotionShot(type="kinetic_text", duration_ms=2000, text="one two", word_times=[0.5, 0.2])
    with pytest.raises(ValidationError, match="word_times"):
        MotionShot(type="kinetic_text", duration_ms=2000, text="one two", word_times=[0.5, 2.5])
    with pytest.raises(ValidationError):
        MotionShot(type="title", duration_ms=300, title="too short a shot")


# -- the page --------------------------------------------------------------------

@pytest.mark.parametrize("kind", MOTION_TYPES)
def test_every_template_fills_the_page(kind, tmp_path):
    shot = MotionShot(type=kind, duration_ms=3000, aspect="9:16", **_ok(kind, tmp_path))
    html = compose.page(shot, STYLE, "still.png")
    assert "{{" not in html and 'data-width="1080"' in html and 'data-height="1920"' in html
    assert '"#8a4f00"' in html and 'window.__timelines["main"] = tl' in html and "window.render" in html
    assert (compose.SHOTS / f"{kind}.js").read_text().splitlines()[0] in html


def test_shot_text_cannot_close_the_script_or_inject_markup():
    shot = MotionShot(type="title", duration_ms=3000, title='</script><img src=x onerror=alert(1)>')
    html = compose.page(shot, STYLE)
    assert "</script><img" not in html and "\\u003c/script\\u003e" in html


def test_a_page_that_loads_anything_remote_is_refused(monkeypatch, tmp_path):
    bad = tmp_path / "base.html"
    bad.write_text(compose.BASE.read_text().replace("assets/gsap.min.js", "https://cdn.example/gsap.js"))
    monkeypatch.setattr(compose, "BASE", bad)
    with pytest.raises(ValueError, match="remote"):
        compose.page(MotionShot(type="title", duration_ms=3000, title="x"), STYLE)


def test_the_cache_key_follows_the_content(tmp_path):
    font, gsap = tmp_path / "f.ttf", tmp_path / "g.js"
    font.write_bytes(b"font")
    gsap.write_text("//")
    one = MotionShot(type="still_overlay", duration_ms=3000, image=str(_still(tmp_path / "a.png")))
    _, k1 = compose.project(one, STYLE, tmp_path / "c", gsap, font)
    _, again = compose.project(one, STYLE, tmp_path / "c", gsap, font)
    _still(tmp_path / "a.png", "blue")
    _, k2 = compose.project(one, STYLE, tmp_path / "c", gsap, font)
    _, k3 = compose.project(one, {**STYLE, "accent": "#004466"}, tmp_path / "c", gsap, font)
    assert k1 == again and len({k1, k2, k3}) == 3, "a new still or a new style is a new clip"
    with pytest.raises(ValueError, match="not a still"):
        compose.project(MotionShot(type="still_overlay", duration_ms=3000, image=str(font)), STYLE,
                        tmp_path / "c", gsap, font)


# -- the provider ----------------------------------------------------------------

@pytest.fixture
def fake_tools(monkeypatch, tmp_path):
    font, gsap = tmp_path / "f.ttf", tmp_path / "g.js"
    font.write_bytes(b"font")
    gsap.write_text("//")
    monkeypatch.setattr(hf, "GSAP", gsap)
    monkeypatch.setattr(hf, "FONT_FILES", {"Noto Sans Devanagari": font})
    calls = []

    def render(*args, timeout=900):
        calls.append(args)
        _clip(args[args.index("-o") + 1], 3.0)
        return ""

    monkeypatch.setattr(hf, "hyperframes", render)
    return calls


def test_a_shot_renders_once_and_then_comes_from_the_cache(fake_tools, tmp_path):
    mo = HyperframesMotion(tmp_path / "cache")
    shot = {"type": "title", "duration_ms": 3000, "title": "x"}
    mo.render(shot, STYLE, tmp_path / "a.mp4")
    assert mo.last["renderer"] == "hyperframes" and len(fake_tools) == 1
    mo.render(shot, STYLE, tmp_path / "b.mp4")
    assert mo.last["renderer"] == "cache" and len(fake_tools) == 1 and (tmp_path / "b.mp4").exists()


def test_hyperframes_failing_falls_back_to_drawn_and_says_why(fake_tools, monkeypatch, tmp_path):
    def broken(*args, timeout=900):
        raise subprocess.CalledProcessError(1, "hyperframes", stderr="lint error: no timeline")

    monkeypatch.setattr(hf, "hyperframes", broken)
    drew = []
    monkeypatch.setattr(drawn, "render_drawn", lambda page, out, **kw: drew.append(kw) or _clip(out, 3.0))
    mo = HyperframesMotion(tmp_path / "cache")
    mo.render({"type": "title", "duration_ms": 3000, "title": "x", "aspect": "9:16"}, STYLE, tmp_path / "a.mp4")
    assert mo.last["renderer"] == "drawn" and "no timeline" in mo.last["why"]
    assert drew == [{"duration_ms": 3000, "width": 1080, "height": 1920}]
    with pytest.raises(subprocess.CalledProcessError):
        HyperframesMotion(tmp_path / "c2", fallback=False).render(
            {"type": "title", "duration_ms": 3000, "title": "y"}, STYLE, tmp_path / "b.mp4")


def test_a_clip_of_the_wrong_length_is_refused_and_not_cached(fake_tools, tmp_path):
    mo = HyperframesMotion(tmp_path / "cache")
    with pytest.raises(RuntimeError, match="not 5.00 s"):
        mo.render({"type": "title", "duration_ms": 5000, "title": "x"}, STYLE, tmp_path / "a.mp4")
    assert not list((tmp_path / "cache").glob("*.mp4"))


def test_the_mock_gives_the_right_frame_and_length(tmp_path):
    out = MockMotion().render({"type": "title", "duration_ms": 1500, "title": "x", "aspect": "9:16"}, STYLE,
                              tmp_path / "m.mp4")
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height:format=duration",
                                       "-of", "json", str(out)], capture_output=True, text=True, check=True).stdout)
    assert probe["streams"][0]["width"] == 1080 and probe["streams"][0]["height"] == 1920
    assert abs(float(probe["format"]["duration"]) - 1.5) < 0.1


def test_the_registry_wires_only_named_motion_renderers():
    assert _motion(None) is None
    assert isinstance(_motion("hyperframes"), HyperframesMotion)
    with pytest.raises(SystemExit):
        _motion("after-effects")


# -- real renders ----------------------------------------------------------------

@pytest.mark.skipif(not HF, reason="Hyperframes is not installed in data/tools/hyperframes")
def test_hyperframes_really_renders_a_hindi_title(tmp_path):
    mo = HyperframesMotion(tmp_path / "cache", fallback=False)
    mo.render({"type": "title", "duration_ms": 2000, "title": "पैसा बचाओ"}, STYLE, tmp_path / "t.mp4")
    assert mo.last["renderer"] == "hyperframes"


@pytest.mark.skipif(not (HF and _chrome()), reason="needs Hyperframes' assets and a headless Chrome")
def test_the_drawn_fallback_draws_the_same_page(tmp_path):
    shot = MotionShot(type="number", duration_ms=1500, title="Saved", value=5000, prefix="₹")
    folder, _ = compose.project(shot, STYLE, tmp_path, hf.GSAP, hf.FONT_FILES["Noto Sans Devanagari"])
    out = drawn.render_drawn(folder / "index.html", tmp_path / "d.mp4", duration_ms=1500)
    assert out.exists() and out.stat().st_size > 1000
