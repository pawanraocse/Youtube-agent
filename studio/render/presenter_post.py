"""The post chain that finishes a talking-head model's raw frames into a master clip.

In this order, each step an FFmpeg filter named in `renderers/<name>.yaml` (`post`):

1. Lip-sync correction. Both models' mouths lead their audio (LongCat by 2 frames at 25 fps,
   S2V by about 1; 05-SELECTION §3), so the video is delayed: its first frame is held and the
   tail drops off at the trim. Trimming frames from the head would make the lead worse, and
   the audio is the episode's master track, which is never moved.
2. Light temporal denoise (both models leave grain: noise sigma 1.0-1.1 against 0.6).
3. Frame-rate conversion to the master's 30 fps: RIFE 4.25 (`scripts/rife_run.py`), or an
   FFmpeg filter such as `minterpolate` when the config names one.
4. Scale to the master frame, filling it and cropping the overhang (832x480 is 1.733:1). With
   `post.camera` (presenter-v2, 10-LIVELY.md) this step instead frames the shot by its storyboard
   framing around the face and moves the camera slowly: a push, a sideways drift and a small sway
   (`camera_plan`, `camera_filter`), so consecutive shots are not jump cuts and no shot is locked off.
5. Exactly the shot's length in whole 1/30 s frames, H.264 yuv420p, no audio.
"""

from __future__ import annotations

import hashlib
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


def camera_plan(cam: dict, *, framing: str, face: list[float] | None, native: tuple[int, int],
                seed: int, duration_ms: int, width: int, height: int) -> dict:
    """Where the window sits and how it moves, in fractions of the master frame (after the fill-crop
    of the native picture). `face` is the face box (x, y, w, h) as fractions of the native frame, or
    None (the window is then centred). The window is placed so the face centre is `face_y` of the way
    down it and centred across it, then pulled inside the frame far enough that the whole drift and
    sway fit at the starting zoom (the narrowest slack), so the move never stops against an edge.
    A framing may also set `face_x` (where across the window the face sits) and its own `drift_px_s`
    and `sway_px`.
    The drift's direction and the sway's phase come from the shot's seed: fixed per shot, varied
    between shots."""
    f = {**cam["framings"].get(framing, cam["default"])}
    z0, z1 = float(f["zoom"]), float(f["zoom"]) + float(f.get("push", 0.0))
    nw, nh = native
    s = max(width / nw, height / nh)                      # the fill-crop that step 4 always did
    ox, oy = (nw * s - width) / 2, (nh * s - height) / 2
    if face is None:
        fx, fy = 0.5, 0.5
    else:
        fx = ((face[0] + face[2] / 2) * nw * s - ox) / width
        fy = ((face[1] + face[3] / 2) * nh * s - oy) / height
    t = duration_ms / 1000
    drift_px_s = f.get("drift_px_s", cam["drift_px_s"])
    travel = drift_px_s * t / width                       # the whole drift, as a fraction of the width
    sway_px = f.get("sway_px", cam["sway_px"])
    sx, sy = sway_px / width, sway_px / height
    digest = hashlib.sha256(f"camera:{seed}".encode()).digest()
    direction = 1 if digest[0] & 1 else -1
    phase = [round(2 * math.pi * b / 256, 4) for b in digest[1:3]]

    def place(centre: float, half: float, margin: float) -> float:
        lo, hi = half + margin, 1 - half - margin
        return (lo + hi) / 2 if lo > hi else min(max(centre, lo), hi)

    # face_x: how far across the window the face centre sits (0.5 centred; a framing may set it off-centre)
    cx = place(fx + (0.5 - f.get("face_x", 0.5)) / z0 if face is not None else 0.5, 0.5 / z0, travel / 2 + sx)
    cy = place(fy + (0.5 - cam["face_y"]) / z0 if face is not None else 0.5, 0.5 / z0, sy)
    return {"framing": framing, "zoom": [round(z0, 4), round(z1, 4)], "centre": [round(cx, 4), round(cy, 4)],
            "face_centre": [round(fx, 4), round(fy, 4)] if face is not None else None,
            "drift_px_s": drift_px_s * direction, "sway_px": sway_px, "sway_hz": list(cam["sway_hz"]),
            "sway_phase": phase, "upscale": cam.get("upscale", 2)}


def camera_filter(plan: dict, *, width: int, height: int, fps: float, frames: int) -> str:
    """Step 4 with a camera: fill the frame at `upscale` x the master size (lanczos), then a zoompan
    window that pushes from zoom[0] to zoom[1], drifts sideways at drift_px_s (master pixels per
    second) and sways by sway_px, output at the master size. zoompan crops on whole pixels, so at
    2x a step is half an output pixel (the Ken Burns stills' anti-judder rule, providers/kenburns.py)."""
    k = plan["upscale"]
    big_w, big_h = width * k, height * k
    (z0, z1), (cx, cy) = plan["zoom"], plan["centre"]
    t, p = f"(on/{fps})", f"(on/{max(frames - 1, 1)})"
    (hx, hy), (px_, py_) = plan["sway_hz"], plan["sway_phase"]
    drift = f"{plan['drift_px_s'] * k}*({t}-{frames / fps / 2:.4f})"
    sway_x = f"{plan['sway_px'] * k}*sin(2*PI*{hx}*{t}+{px_})"
    sway_y = f"{plan['sway_px'] * k * 0.6:.3f}*sin(2*PI*{hy}*{t}+{py_})"
    z = f"{z0}+{z1 - z0:.4f}*{p}"
    x = f"clip({cx}*iw+{drift}+{sway_x}-iw/zoom/2,0,iw-iw/zoom)"
    y = f"clip({cy}*ih+{sway_y}-ih/zoom/2,0,ih-ih/zoom)"
    return (f"scale={big_w}:{big_h}:flags=lanczos:force_original_aspect_ratio=increase,crop={big_w}:{big_h},"
            f"zoompan=z='{z}':x='{x}':y='{y}':d=1:s={width}x{height}:fps={fps}")


def _tail(duration_ms: int, post: dict, camera: dict | None = None) -> tuple[list[str], list[dict]]:
    """Steps 4 and 5, at the master's rate."""
    chain, steps = [], []
    if camera is not None:
        chain.append(camera_filter(camera, width=post["width"], height=post["height"], fps=post["fps"],
                                   frames=out_frames(duration_ms, post["fps"])))
        steps.append({"step": "camera", **camera})
    elif post.get("upscale"):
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


def post_filter(*, fps: float, delay_ms: float, duration_ms: int, post: dict, camera: dict | None = None
                ) -> tuple[str, list[dict]]:
    """(the FFmpeg filter chain, the steps it applies) for a clip rendered at `fps`, when the
    frame-rate conversion is an FFmpeg filter (or not needed). `camera` is a `camera_plan`."""
    head, steps = _head(fps, delay_ms, post)
    if fps != post["fps"] and post.get("interpolate"):
        head.append(post["interpolate"])
        steps.append({"step": "interpolate", "from_fps": fps, "filter": post["interpolate"]})
    tail, tail_steps = _tail(duration_ms, post, camera)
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
           retime=None, work: Path | None = None, camera: dict | None = None, upscale=None) -> list[dict]:
    """Run the chain on `raw` (a clip at the renderer's `fps`) into `out`; return the steps.

    With `interpolate: rife` the frame-rate step is a model, not a filter: steps 1-2 are encoded
    into `work`, `retime(src, dst, fps)` makes the 30 fps clip (and returns what it measured),
    and steps 4-5 finish it. `camera` (a `camera_plan`) frames and moves step 4. With `post.sr`
    the upscale is a model too: `upscale(src, dst, width, height)` brings the 30 fps clip to the
    master size in place of the `post.upscale` filter (cartoon-v2, E56)."""
    preset, crf = post.get("preset", "medium"), post.get("crf", 18)
    if post.get("sr") and (upscale is None or work is None):
        raise ValueError("post.sr needs an upscaler and a work folder")
    if post.get("interpolate") != "rife" or fps == post["fps"]:
        if post.get("sr"):
            raise ValueError("post.sr upscales the retimed clip: it needs post.interpolate: rife")
        vf, steps = post_filter(fps=fps, delay_ms=delay_ms, duration_ms=duration_ms, post=post, camera=camera)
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
    tail, tail_steps = _tail(duration_ms, post, camera)
    _encode(retimed, out, ",".join(tail), fps=post["fps"], frames=tail_steps[-1]["frames"], preset=preset, crf=crf)
    return steps + tail_steps
