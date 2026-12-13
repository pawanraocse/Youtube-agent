"""Task 10: cutaways drawn in code — a page's render(t) captured by headless Chrome."""

from __future__ import annotations

import subprocess

import pytest

from studio.render import drawn

try:
    drawn.chrome_binary()
    HAVE_CHROME = True
except RuntimeError:
    HAVE_CHROME = False

needs_chrome = pytest.mark.skipif(not HAVE_CHROME, reason="no headless Chrome on this machine")

PAGE = """<!doctype html><html><body style="margin:0">
<canvas id="c" width="320" height="180"></canvas>
<script>
const ctx = document.getElementById('c').getContext('2d');
window.render = (t, p) => {
  ctx.fillStyle = t < p.split ? 'rgb(255,0,0)' : 'rgb(0,0,255)';
  ctx.fillRect(0, 0, 320, 180);
};
</script></body></html>"""


def _pixel(clip, at_s: float) -> tuple[int, int, int]:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{at_s}", "-i", str(clip), "-frames:v", "1",
                          "-vf", "crop=2:2:160:90", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return tuple(raw[:3])


def _frames(clip) -> int:
    out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
                          "-show_entries", "stream=nb_read_frames,width,height", "-of", "csv=p=0",
                          str(clip)], capture_output=True, check=True, text=True).stdout.strip()
    w, h, n = out.split(",")
    return int(w), int(h), int(n)


@needs_chrome
def test_a_page_is_captured_frame_by_frame_at_t(tmp_path):
    page = tmp_path / "page.html"
    page.write_text(PAGE)
    clip = drawn.render_drawn(page, tmp_path / "c.mp4", duration_ms=1000, params={"split": 0.5},
                              width=320, height=180)
    assert _frames(clip) == (320, 180, 30)
    r, g, b = _pixel(clip, 0.1)
    assert r > 200 and b < 60                           # before t = 0.5: red
    r, g, b = _pixel(clip, 0.9)
    assert b > 200 and r < 60                           # after: blue, so t really reached render()


@needs_chrome
def test_a_page_without_render_or_with_a_throwing_render_fails_loudly(tmp_path):
    bare = tmp_path / "bare.html"
    bare.write_text("<html><body>no render here</body></html>")
    with pytest.raises(RuntimeError, match="defines no window.render"):
        drawn.render_drawn(bare, tmp_path / "a.mp4", duration_ms=100, width=64, height=64)
    bad = tmp_path / "bad.html"
    bad.write_text("<script>window.render = t => { throw new Error('boom') }</script>")
    with pytest.raises(RuntimeError, match="boom"):
        drawn.render_drawn(bad, tmp_path / "b.mp4", duration_ms=100, width=64, height=64)


@needs_chrome
def test_the_page_has_no_network(tmp_path):
    page = tmp_path / "net.html"
    page.write_text("<script>window.render = () => fetch('https://example.com/')"
                    ".then(() => { throw new Error('network reached') }, () => true)</script>")
    drawn.render_drawn(page, tmp_path / "n.mp4", duration_ms=34, width=64, height=64)


def test_a_missing_page_is_named():
    with pytest.raises(RuntimeError, match="page not found"):
        drawn.render_drawn(drawn.Path("/nonexistent/page.html"), drawn.Path("/tmp/x.mp4"), duration_ms=100)


def test_a_drawn_shot_needs_an_existing_html_page_and_is_kept_whole(tmp_path):
    """The storyboard refuses a drawn shot without its page, the check names a missing page,
    text in a drawn shot's prompt is not a lettering finding (code draws text exactly), and a
    long drawn cutaway is one clip, as a chart is."""
    from pydantic import ValidationError

    from studio.checks import check_storyboard
    from studio.core.config import Format
    from studio.core.schemas import StoryboardShot
    from studio.render.shotplan import plan_shots

    with pytest.raises(ValidationError, match="must name its page"):
        StoryboardShot(chunk=0, prompt="the route on a map", motion="drawn")
    with pytest.raises(ValidationError, match=".html"):
        StoryboardShot(chunk=0, prompt="the route on a map", motion="drawn", drawn={"page": "page.js"})

    fmt = Format.load("presenter")
    (tmp_path / "pages").mkdir()
    (tmp_path / "pages" / "map.html").write_text(PAGE)
    script = [{"text": "One."}, {"text": "Two."}]
    board = {"style": "flat vector", "shots": [
        {"chunk": 0, "prompt": "a map with the words 1,200 km", "motion": "drawn",
         "drawn": {"page": "pages/map.html"}},
        {"chunk": 1, "prompt": "the same map, zoomed", "motion": "drawn",
         "drawn": {"page": "pages/gone.html"}}]}
    found = check_storyboard(board, script, set(), fmt, root=tmp_path)
    assert [(f.check, "gone.html" in str(f)) for f in found] == [("drawn", True)]

    timeline = [{"beat_id": "b0", "start_ms": 0, "end_ms": 14000, "text": "a"}]
    shots = plan_shots(fmt.mean_shot_seconds_max, timeline, {"shots": [board["shots"][0]]})
    assert len(shots) == 1 and shots[0]["drawn"] == {"page": "pages/map.html"}


def test_the_screens_a_page_loads_are_checked_and_keyed(tmp_path):
    """A drawn page that shows product screens names them as inputs: a missing screen is a
    storyboard finding, a re-captured screen changes the digest (so the clip is drawn again),
    and a page with no inputs keeps the digest empty (so existing clip keys are unchanged)."""
    from studio.checks import check_storyboard
    from studio.core.config import Format

    (tmp_path / "pages").mkdir()
    page = tmp_path / "pages" / "screen.html"
    page.write_text(PAGE)
    (tmp_path / "pages" / "report.png").write_bytes(b"first capture")
    board = {"style": "flat vector", "shots": [
        {"chunk": 0, "prompt": "the audit report, zoomed to the late fee", "motion": "drawn",
         "drawn": {"page": "pages/screen.html", "inputs": ["report.png", "upload.webm"]}}]}
    found = check_storyboard(board, [{"text": "One."}], set(), Format.load("presenter"), root=tmp_path)
    assert [(f.check, "upload.webm" in str(f)) for f in found] == [("drawn", True)]

    before = drawn.inputs_digest(page, ["report.png"])
    (tmp_path / "pages" / "report.png").write_bytes(b"second capture")
    assert drawn.inputs_digest(page, ["report.png"]) != before
    assert drawn.inputs_digest(page, []) == []


@needs_chrome
def test_the_product_screen_page_plays_a_screen_recording_at_the_frame_t_asks_for(tmp_path):
    # pages/screen.html: a screen {video, from, start, rate} shows second start + (t - from) * rate of
    # the recording, seeked exactly, so a live take is drawn the same way on every render.
    import shutil
    from pathlib import Path
    page = tmp_path / "screen.html"
    shutil.copy(Path("channels/ExampleCo-product/pages/screen.html"), page)
    rec = tmp_path / "rec.webm"                          # 1 s red, then 1 s blue, every frame a keyframe
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=320x180:r=30:d=1",
                    "-f", "lavfi", "-i", "color=blue:s=320x180:r=30:d=1", "-filter_complex", "[0][1]concat=n=2",
                    "-c:v", "libvpx-vp9", "-g", "1", "-pix_fmt", "yuv420p", str(rec)], check=True, capture_output=True)
    clip = drawn.render_drawn(page, tmp_path / "c.mp4", duration_ms=1000, width=320, height=180,
                              params={"screens": [{"video": "rec.webm", "from": 0, "start": 0.5, "rate": 1}]})
    r, g, b = _pixel(clip, 0.1)
    assert r > 200 and b < 60                           # t 0.1 -> second 0.6 of the take: red
    r, g, b = _pixel(clip, 0.9)
    assert b > 200 and r < 60                           # t 0.9 -> second 1.4: blue
    fast = drawn.render_drawn(page, tmp_path / "f.mp4", duration_ms=1000, width=320, height=180,
                              params={"screens": [{"video": "rec.webm", "from": 0, "start": 0, "rate": 2}]})
    r, g, b = _pixel(fast, 0.4)
    assert r > 200 and b < 60                           # rate 2: t 0.4 -> second 0.8, still red
    r, g, b = _pixel(fast, 0.7)
    assert b > 200 and r < 60                           # t 0.7 -> second 1.4: blue


def test_the_product_screen_page_draws_its_badge_fixed_in_the_top_right_corner(tmp_path):
    # A demo-data screen carries "Sample data" on every frame, outside the camera's zoom.
    import shutil
    from pathlib import Path
    page = tmp_path / "screen.html"
    shutil.copy(Path("channels/ExampleCo-product/pages/screen.html"), page)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=white:s=640x360", "-frames:v", "1",
                    str(tmp_path / "s.png")], check=True, capture_output=True)

    def corner(clip, at_s):                             # 6 px in from the pill's right end, mid-height
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{at_s}", "-i", str(clip), "-frames:v", "1",
                              "-vf", "crop=2:2:1252:40", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             capture_output=True, check=True).stdout
        return tuple(raw[:3])

    params = {"screens": [{"src": "s.png", "from": 0}],
              "camera": [{"t": 0, "rect": [0, 0, 640, 360]}, {"t": 1, "rect": [100, 100, 160, 90]}]}
    plain = drawn.render_drawn(page, tmp_path / "p.mp4", duration_ms=1000, width=1280, height=720, params=params)
    badged = drawn.render_drawn(page, tmp_path / "b.mp4", duration_ms=1000, width=1280, height=720,
                                params={**params, "badge": "Sample data"})
    for t in (0.1, 0.9):                                # before and deep into the zoom
        r, g, b = corner(badged, t)
        assert b > 100 and r < 70, (t, r, g, b)         # navy
        r, g, b = corner(plain, t)
        assert r > 180, (t, r, g, b)                    # the light background, no badge


@needs_chrome
def test_the_product_screen_page_in_portrait_narrows_its_camera_onto_the_spot(tmp_path):
    # A desktop screen across a phone's width is unreadable; in portrait the camera keeps
    # PORTRAIT_SPAN screen px around the first spot, so the spotted element is mid-frame.
    import shutil
    from pathlib import Path
    page = tmp_path / "screen.html"
    shutil.copy(Path("channels/ExampleCo-product/pages/screen.html"), page)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=white:s=1600x360", "-vf",
                    "drawbox=x=1000:y=0:w=100:h=360:color=black:t=fill", "-frames:v", "1",
                    str(tmp_path / "s.png")], check=True, capture_output=True)
    params = {"screens": [{"src": "s.png", "from": 0}], "camera": [{"t": 0, "rect": [0, 0, 1600, 360]}],
              "spot": [{"t0": 0, "t1": 1, "rect": [1000, 100, 100, 160]}]}
    clip = drawn.render_drawn(page, tmp_path / "c.mp4", duration_ms=500, width=360, height=640, params=params)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "0.2", "-i", str(clip), "-frames:v", "1",
                          "-vf", "crop=4:4:178:318", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    assert sum(raw) / len(raw) < 60                     # the black stripe at the spot, not the page around it


@needs_chrome
def test_a_portrait_screen_with_no_spot_starts_at_its_camera_rects_left_edge(tmp_path):
    # A form reads from the left: with nothing spotted, the narrowed camera keeps the rect's start.
    import shutil
    from pathlib import Path
    page = tmp_path / "screen.html"
    shutil.copy(Path("channels/ExampleCo-product/pages/screen.html"), page)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=white:s=1600x360", "-vf",
                    "drawbox=x=400:y=0:w=60:h=360:color=black:t=fill", "-frames:v", "1",
                    str(tmp_path / "s.png")], check=True, capture_output=True)
    params = {"screens": [{"src": "s.png", "from": 0}], "camera": [{"t": 0, "rect": [400, 0, 1000, 360]}]}
    clip = drawn.render_drawn(page, tmp_path / "c.mp4", duration_ms=500, width=360, height=640, params=params)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "0.2", "-i", str(clip), "-frames:v", "1",
                          "-vf", "crop=360:2:0:320", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    dark = [i for i, v in enumerate(raw[:360]) if v < 60]
    assert dark and max(dark) < 120                     # the rect's first column sits in the left third
