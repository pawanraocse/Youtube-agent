"""The post chain that finishes a talking-head model's raw frames into a master clip.

In this order, each step an FFmpeg filter named in `renderers/<name>.yaml` (`post`):

1. Lip-sync correction. LongCat's mouth leads its audio by 2 frames at 25 fps (05-SELECTION §3),
   so the video is delayed: its first frame is held and the
   tail drops off at the trim. Trimming frames from the head would make the lead worse, and
   the audio is the episode's master track, which is never moved.
2. Optional temporal denoise (`post.denoise`, an FFmpeg filter).
3. Frame-rate conversion to the master's 30 fps: RIFE 4.25 (`scripts/rife_run.py`), or an
   FFmpeg filter such as `minterpolate` when the config names one.
4. Scale to the master frame, filling it and cropping the overhang, or upscale with `post.sr`.
5. Exactly the shot's length in whole 1/30 s frames, H.264 yuv420p, no audio.
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

from studio.core.config import FFMPEG


def hold_frames(delay_ms: float, fps: float) -> int:
    """The lip-sync delay in whole frames at the clip's own rate: the first frame is held this
    many extra times."""
    return max(0, round(delay_ms * fps / 1000))


def native_frames(duration_ms: int, fps: float) -> int:
    """Frames a renderer must make so its clip covers the shot."""
    return math.ceil(duration_ms * fps / 1000)


def out_frames(duration_ms: int, fps: float) -> int:
    return round(duration_ms * fps / 1000)


def _head(fps: float, delay_ms: float, post: dict) -> tuple[list[str], list[dict]]:
    """Steps 1 and 2, at the renderer's own rate."""
    chain, steps = [], []
    n = hold_frames(delay_ms, fps)
    if n:
        chain.append(f"tpad=start={n}:start_mode=clone")
        steps.append({"step": "lipsync_delay", "delay_ms": delay_ms, "hold_frames": n,
                      "effective_ms": round(n * 1000 / fps, 1)})
    if post.get("denoise"):
        chain.append(post["denoise"])
        steps.append({"step": "denoise", "filter": post["denoise"]})
    return chain, steps


def _tail(duration_ms: int, post: dict) -> tuple[list[str], list[dict]]:
    """Steps 4 and 5, at the master's rate."""
    chain, steps = [], []
    if post.get("upscale"):
        chain.append(post["upscale"])
        steps.append({"step": "upscale", "filter": post["upscale"]})
    frames = out_frames(duration_ms, post["fps"])
    # fps= makes the rate exact whatever came before; the clone pad covers a renderer that
    # stopped a frame short, and the trim makes the length exact.
    chain.append(f"fps={post['fps']},scale={post['width']}:{post['height']},setsar=1,"
                 f"tpad=stop=-1:stop_mode=clone,trim=end_frame={frames},setpts=PTS-STARTPTS,format=yuv420p")
    steps.append({"step": "conform", "width": post["width"], "height": post["height"], "fps": post["fps"],
                  "frames": frames, "codec": "h264", "pix_fmt": "yuv420p", "audio": None})
    return chain, steps


def post_filter(*, fps: float, delay_ms: float, duration_ms: int, post: dict) -> tuple[str, list[dict]]:
    """(the FFmpeg filter chain, the steps it applies) for a clip rendered at `fps`, when the
    frame-rate conversion is an FFmpeg filter (or not needed)."""
    head, steps = _head(fps, delay_ms, post)
    if fps != post["fps"] and post.get("interpolate"):
        head.append(post["interpolate"])
        steps.append({"step": "interpolate", "from_fps": fps, "filter": post["interpolate"]})
    tail, tail_steps = _tail(duration_ms, post)
    return ",".join(head + tail), steps + tail_steps


def _encode(src: Path, out: Path, vf: str, *, fps: float, frames: int | None, preset: str, crf: int) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp.mp4")       # written aside: a killed encode is never taken for a clip
    subprocess.run(FFMPEG + ["-i", str(src), "-vf", vf, *(["-frames:v", str(frames)] if frames else []), "-an",
                             "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-r", str(fps), str(tmp)],
                   check=True, capture_output=True)
    tmp.replace(out)


#: A presenter clip the model wrote subtitles into (always a band along the bottom; the LongCat
#: avatar does it under Hindi speech, and a new seed did not help in 0 of 6 takes, E01-hi) is cut
#: from the top to REFRAME_MARGIN of the frame above the highest box, and scaled back up. Never
#: when less than REFRAME_MIN_KEEP of the height would be left: that is no longer the same shot.
REFRAME_MARGIN = 0.04
REFRAME_MIN_KEEP = 0.72


def reframe_above(src: Path, out: Path, *, text_top: int, fps: float = 30, preset: str = "medium",
                  crf: int = 18) -> bool:
    """`src` cropped, centred and from its top edge, to end above `text_top` (pixels), at its own
    size. False, and nothing written, when that would keep less than REFRAME_MIN_KEEP."""
    from studio.render.assemble import probe
    v = next(s for s in probe(src)["streams"] if s.get("codec_type") == "video")
    keep = text_top / v["height"] - REFRAME_MARGIN
    if keep < REFRAME_MIN_KEEP:
        return False
    _encode(src, out, f"crop=iw*{keep:.4f}:ih*{keep:.4f}:(iw-ow)/2:0,scale={v['width']}:{v['height']}:flags=lanczos,"
                      f"setsar=1", fps=fps, frames=None, preset=preset, crf=crf)
    return True


def finish(raw: Path, out: Path, *, fps: float, delay_ms: float, duration_ms: int, post: dict,
           retime=None, work: Path | None = None, upscale=None) -> list[dict]:
    """Run the chain on `raw` (a clip at the renderer's `fps`) into `out`; return the steps.

    With `interpolate: rife` the frame-rate step is a model, not a filter: steps 1-2 are encoded
    into `work`, `retime(src, dst, fps)` makes the 30 fps clip (and returns what it measured),
    and steps 4-5 finish it. With `post.sr`
    the upscale is a model too: `upscale(src, dst, width, height)` brings the 30 fps clip to the
    master size in place of the `post.upscale` filter (cartoon-v2, E56)."""
    preset, crf = post.get("preset", "medium"), post.get("crf", 18)
    if post.get("sr") and (upscale is None or work is None):
        raise ValueError("post.sr needs an upscaler and a work folder")
    if post.get("interpolate") != "rife" or fps == post["fps"]:
        if post.get("sr"):
            raise ValueError("post.sr upscales the retimed clip: it needs post.interpolate: rife")
        vf, steps = post_filter(fps=fps, delay_ms=delay_ms, duration_ms=duration_ms, post=post)
        _encode(raw, out, vf, fps=post["fps"], frames=steps[-1]["frames"], preset=preset, crf=crf)
        return steps
    if retime is None or work is None:
        raise ValueError("post.interpolate: rife needs a retimer and a work folder")
    head, steps = _head(fps, delay_ms, post)
    native, retimed = work / "native.mp4", work / "retimed.mp4"
    _encode(raw, native, ",".join(head) or "null", fps=fps, frames=None, preset="veryfast", crf=10)
    steps.append({"step": "interpolate", "from_fps": fps, "with": "rife", **retime(native, retimed, post["fps"])})
    if post.get("sr"):
        sharp = work / "upscaled.mp4"
        steps.append({"step": "upscale", **upscale(retimed, sharp, post["width"], post["height"])})
        retimed, post = sharp, {**post, "upscale": None}
    tail, tail_steps = _tail(duration_ms, post)
    _encode(retimed, out, ",".join(tail), fps=post["fps"], frames=tail_steps[-1]["frames"], preset=preset, crf=crf)
    return steps + tail_steps
