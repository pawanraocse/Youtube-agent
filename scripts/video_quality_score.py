"""Score one presenter clip on the picture and lip-sync metrics of `docs/archive/video-quality/01-REFERENCE.md`.

Every candidate model's output, and each shot of the reference reel, goes through this same
script, so their numbers can be compared. Each metric is reported on its own; nothing is
averaged into one score, because a clip can be sharp and still be dead, or lively and soft.

Runs in MuseTalk's venv, like `syncnet_score.py`, and reuses it: the clip is first made the
way the 2026-11-21 bake-off scored S2V and EchoMimicV3 (muxed, then re-encoded at 25 fps with
libx264 crf 16), then MuseTalk's face boxes and LatentSync's SyncNet score it. The landmarks
behind those boxes (DWPose, 68 face points) also give head pose, mouth opening and blinks.

Picture metrics are measured at a fixed scale so clips of different sizes compare:

- `face_sharpness`: variance of the Laplacian of the face box resized to 256x256.
- `frame_sharpness`, `noise_sigma`, luma and saturation: on the frame with its short side at 480.
- Motion comes from Farneback optical flow at a short side of 240, reported in pixels per
  second at the 480 scale. The median flow vector of a frame pair is the camera; what is left
  outside the face box is the body and hands (`body_motion`).
- `flicker`: mean absolute luma change, in 8-bit levels, of pixels whose flow is near zero.
- `mouth_detail`: on open-mouth frames, the horizontal second difference inside the inner lips
  over the skin's luma, with the face box at 256 px: separate teeth and a tongue score, a flat
  white, grey or cyan blob does not (`mouth_interior`; calibration in 08-MOUTH.md). `rel_mean`
  divides by the skin's own fine structure instead, to tell a fuller mouth from a sharper picture.

Identity: OpenCV's YuNet finds the face and SFace embeds it, for the reference portrait and
every 5th frame; the report gives the cosine of each frame to the portrait. SFace's own
same-person threshold is 0.363 (opencv_zoo), so its cosines run lower than ArcFace's.

Usage:
    python scripts/video_quality_score.py --src data/models/musetalk/src --video clip.mp4 \\
        [--audio line.wav] [--ref-image portrait.png] [--crop w:h:x:y] [--out score.json]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

SCALE = 480                 # short side, in pixels, that frame metrics are measured at
FLOW_SCALE = 240            # short side that optical flow runs at
FACE = 256                  # side the face box is resized to before its sharpness is taken
STATIC_FLOW = 0.15          # px per frame at FLOW_SCALE under which a pixel counts as still
FACE_ID = Path(__file__).resolve().parents[1] / "data/models/face-id"
YUNET, SFACE = "face_detection_yunet_2023mar.onnx", "face_recognition_sface_2021dec.onnx"
IDENTITY_EVERY = 5          # embed every 5th frame; identity drifts over seconds, not frames
# mouth_detail is scored on frames whose inner-lip gap is at least this many face heights: about
# 13 px at the FACE scale, 6 px on a 480 copy, where DWPose's landmark error (~2 px) still leaves
# an interior to measure (docs/archive/video-quality/08-MOUTH.md §2)
MOUTH_OPEN = 0.05
SKIN_TEXTURE_MIN = 0.25    # 8-bit levels: the skin measure's floor, so a textureless face cannot divide by ~0
# 68-point indices (DWPose face keypoints 23..90, iBUG 300-W order)
NOSE, CHIN, EYE_L, EYE_R, MOUTH_L, MOUTH_R = 30, 8, 36, 45, 48, 54
# a generic head in millimetres, for those six points
HEAD_3D = np.array([(0, 0, 0), (0, -330, -65), (-225, 170, -135), (225, 170, -135),
                    (-150, -150, -125), (150, -150, -125)], np.float64)


def laplacian_var(gray: np.ndarray) -> float:
    """Variance of the 4-neighbour Laplacian (OpenCV's ksize=1 kernel), borders dropped."""
    g = gray.astype(np.float64)
    lap = g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:] - 4 * g[1:-1, 1:-1]
    return float(lap.var())


def noise_sigma(gray: np.ndarray) -> float:
    """Immerkær's estimate of additive noise, in 8-bit levels: a 3x3 kernel that cancels
    flat areas and straight edges, so what it still sees is mostly grain."""
    g = gray.astype(np.float64)
    h, w = g.shape
    resp = (g[:-2, :-2] - 2 * g[:-2, 1:-1] + g[:-2, 2:]
            - 2 * g[1:-1, :-2] + 4 * g[1:-1, 1:-1] - 2 * g[1:-1, 2:]
            + g[2:, :-2] - 2 * g[2:, 1:-1] + g[2:, 2:])
    return float(np.sqrt(np.pi / 2) * np.abs(resp).sum() / (6 * (w - 2) * (h - 2)))


def flicker(prev: np.ndarray, cur: np.ndarray, still: np.ndarray) -> float | None:
    """Mean absolute luma change over the pixels that did not move; None if under 5% stayed still."""
    if still.mean() < 0.05:
        return None
    return float(np.abs(cur.astype(np.float64) - prev.astype(np.float64))[still].mean())


def spread(values) -> float | None:
    """The 5th-to-95th percentile range, which one bad landmark frame cannot stretch."""
    v = np.asarray([x for x in values if x is not None], np.float64)
    return round(float(np.percentile(v, 95) - np.percentile(v, 5)), 2) if len(v) else None


def camera_kind(moves: np.ndarray, still_below: float = 4.0) -> str:
    """`moves` is the camera's flow per frame pair, (n, 2) in px/s. A camera that drifts one
    way is a pan or push; one that wanders with no direction is handheld."""
    if not len(moves):
        return "unknown"
    speed = np.linalg.norm(moves, axis=1)
    if np.median(speed) < still_below:
        return "static"
    return "pan" if np.linalg.norm(moves.mean(0)) >= 0.6 * speed.mean() else "handheld"


def framing(face_height_ratio: float | None) -> str:
    """Shot size from the face box's height over the frame's short side. The short side, not the
    height, so a 9:16 reel and a 16:9 clip of the same shot size land in the same class. The
    bounds were set on the S2V clip (waist-up, 0.25) and MuseTalk's (head and shoulders, 0.51)."""
    if face_height_ratio is None:
        return "no face"
    for floor, name in ((0.45, "close-up"), (0.28, "medium close-up"), (0.12, "medium")):
        if face_height_ratio >= floor:
            return name
    return "wide"


def eye_openness(lm: np.ndarray) -> float:
    """Eye aspect ratio of both eyes (eyelid gap over eye width), averaged."""
    def ear(p):
        return (np.linalg.norm(p[1] - p[5]) + np.linalg.norm(p[2] - p[4])) / (2 * np.linalg.norm(p[0] - p[3]) + 1e-6)
    return float((ear(lm[36:42]) + ear(lm[42:48])) / 2)


def mouth_opening(lm: np.ndarray, face_height: float) -> float:
    """Gap between the inner lips, in face heights."""
    gap = np.mean([np.linalg.norm(lm[a] - lm[b]) for a, b in ((61, 67), (62, 66), (63, 65))])
    return float(gap / max(face_height, 1.0))


def polygon_mask(shape: tuple[int, int], pts: np.ndarray) -> np.ndarray:
    """Pixels whose centre lies inside the polygon `pts` ((n, 2) x, y), by the even-odd rule."""
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]] + 0.5
    inside = np.zeros(shape, bool)
    for (x1, y1), (x2, y2) in zip(pts, np.roll(pts, -1, axis=0)):
        if y1 != y2:
            crosses = (y1 <= yy) != (y2 <= yy)
            inside ^= crosses & (xx < x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
    return inside


def mouth_interior(gray: np.ndarray, lm: np.ndarray) -> dict | None:
    """Detail inside the inner lips of one frame. `gray` is luma resized so the face box is
    FACE px tall and `lm` the 68 points in the same pixels.

    The measure is the mean absolute horizontal second difference at a 2 px step: separate
    teeth, the gaps between them and a tongue edge are vertical structure, while a flat white
    or grey blob, and the lips' own mostly horizontal edges, give little.
    - `detail`: that measure inside the inner-lip polygon (points 60-67), x100 over the median
      luma of the lower-face skin (jaw, nose base, outer lips excluded), so exposure cancels.
    - `rel`: the interior measure over the same measure on that skin: whether the mouth holds
      as much structure as the face around it. Sharpening or blurring the whole picture barely
      moves it (an unsharp mask raised `detail` by a third and `rel` by 6%, 08-MOUTH.md §2), so a
      gain in `detail` that `rel` does not share is a sharper picture, not a fuller mouth. It
      misses the flat cyan blob that `detail` catches, which is why it is the check, not the metric.
    - `dark`: the share of the interior under 0.45 x the skin's median luma (an open oral gap).
    None when the polygon or the skin patch is too small to measure."""
    g = gray.astype(np.float64)
    inner = polygon_mask(g.shape, lm[60:68])
    skin = polygon_mask(g.shape, np.vstack([lm[3:14], lm[[35, 33, 31]]])) & ~polygon_mask(g.shape, lm[48:60])
    if inner.sum() < 10 or skin.sum() < 50:
        return None
    s = max(float(np.median(g[skin])), 1.0)
    d2x = np.zeros_like(g)
    d2x[:, 2:-2] = np.abs(g[:, :-4] - 2 * g[:, 2:-2] + g[:, 4:])
    mouth = float(d2x[inner].mean())
    return {"detail": 100 * mouth / s, "rel": mouth / max(float(d2x[skin].mean()), SKIN_TEXTURE_MIN),
            "dark": float((g[inner] < 0.45 * s).mean())}


def mouth_detail_summary(rows: list[dict | None], openings: list[float | None], *,
                         open_from: float = MOUTH_OPEN, dark_gap: float = 0.5) -> dict:
    """Mouth-interior detail over the open-mouth frames (inner-lip gap >= `open_from` face
    heights). A frame whose interior is mostly dark (> `dark_gap`) is an open oral gap with
    nothing in it to resolve: it is counted, not scored."""
    opened = [r for r, o in zip(rows, openings) if o is not None and o >= open_from and r is not None]
    lit = [r for r in opened if r["dark"] <= dark_gap]

    def stat(key, fn):
        return round(float(fn([r[key] for r in lit])), 2) if lit else None
    return {"open_from": open_from, "open_frames": len(opened), "dark_gap_frames": len(opened) - len(lit),
            "frames": len(lit), "mean": stat("detail", np.mean), "p10": stat("detail", lambda v: np.percentile(v, 10)),
            "rel_mean": stat("rel", np.mean)}


def blinks_per_minute(openness: list[float | None], fps: float, *, drop: float = 0.7,
                      longest: int = 10) -> float | None:
    """Count dips of the eye aspect ratio below `drop` x its median that last 1 to `longest`
    frames; a longer closure is a look down, not a blink. None without two seconds of eyes."""
    seen = [x for x in openness if x is not None]
    if len(seen) < 2 * fps:
        return None
    shut = [x is not None and x < drop * np.median(seen) for x in openness]
    runs, n = [], 0
    for s in shut + [False]:
        if s:
            n += 1
        elif n:
            runs.append(n)
            n = 0
    return round(sum(1 for r in runs if r <= longest) * 60 * fps / len(seen), 1)


def head_angles(lm: np.ndarray, width: int, height: int) -> tuple[float, float]:
    """(yaw, pitch) in degrees from six landmarks and a generic head, focal length = width."""
    import cv2
    cam = np.array([[width, 0, width / 2], [0, width, height / 2], [0, 0, 1]], np.float64)
    pts = lm[[NOSE, CHIN, EYE_L, EYE_R, MOUTH_L, MOUTH_R]].astype(np.float64)
    ok, rvec, _ = cv2.solvePnP(HEAD_3D, pts, cam, None, flags=cv2.SOLVEPNP_ITERATIVE)
    pitch, yaw, _ = cv2.RQDecomp3x3(cv2.Rodrigues(rvec)[0])[0]
    pitch = pitch - 180 if pitch > 90 else pitch + 180 if pitch < -90 else pitch
    return float(yaw), float(pitch)


def identity_summary(cosines: list[float | None]) -> dict:
    """Mean and worst cosine to the portrait, over the sampled frames where a face was found."""
    found = [c for c in cosines if c is not None]
    return {"cosine_mean": round(float(np.mean(found)), 3) if found else None,
            "cosine_min": round(float(min(found)), 3) if found else None,
            "frames_sampled": len(cosines), "frames_without_face": len(cosines) - len(found)}


def identity_cosines(frames: list[np.ndarray], ref: np.ndarray, models: Path) -> list[float | None]:
    """SFace cosine of each sampled frame's largest face to the portrait's largest face."""
    import cv2
    det = cv2.FaceDetectorYN.create(str(models / YUNET), "", (320, 320))
    rec = cv2.FaceRecognizerSF.create(str(models / SFACE), "")

    def embed(img):
        det.setInputSize((img.shape[1], img.shape[0]))
        _, faces = det.detect(img)
        if faces is None:
            return None
        face = max(faces, key=lambda f: f[2] * f[3])
        v = rec.feature(rec.alignCrop(img, face)).ravel()
        return v / np.linalg.norm(v)

    anchor = embed(ref)
    if anchor is None:
        raise ValueError("no face found in the reference portrait")
    out = []
    for f in frames[::IDENTITY_EVERY]:
        v = embed(f)
        out.append(None if v is None else float(anchor @ v))
    return out


def _resize_short(img: np.ndarray, short: int) -> np.ndarray:
    import cv2
    h, w = img.shape[:2]
    k = short / min(h, w)
    return cv2.resize(img, (round(w * k), round(h * k)), interpolation=cv2.INTER_AREA)


def mouth_crop_interior(frame: np.ndarray, lm: np.ndarray, face_height: float) -> dict | None:
    """`mouth_interior` of one BGR frame: the lower face (jaw, nose base and lips) is cut out and
    resized so the face box is FACE px tall, the scale face_sharpness is measured at."""
    import cv2
    pts = lm[np.r_[3:14, 31:36, 48:68]]
    x1, y1 = np.maximum(np.floor(pts.min(0)) - 2, 0).astype(int)
    x2, y2 = np.minimum(np.ceil(pts.max(0)) + 3, [frame.shape[1], frame.shape[0]]).astype(int)
    if x2 - x1 < 4 or y2 - y1 < 4:
        return None
    k = FACE / max(face_height, 1.0)
    crop = cv2.resize(frame[y1:y2, x1:x2], None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    return mouth_interior(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), (lm - [x1, y1]) * k)


def picture_metrics(frames: list[np.ndarray], boxes: list[tuple], marks: list, fps: float) -> dict:
    """Everything but lip-sync and identity, from BGR frames, MuseTalk boxes and 68 landmarks."""
    import cv2
    from syncnet_score import NO_FACE
    h, w = frames[0].shape[:2]
    has_face = [tuple(map(float, b)) != NO_FACE for b in boxes]
    face_h = [b[3] - b[1] for b, f in zip(boxes, has_face) if f]
    face_sharp, frame_sharp, noise, luma, contrast, sat = [], [], [], [], [], []
    yaw, pitch, mouth, eyes = [], [], [], []
    openings, interiors = [], []
    for frame, box, lm, f in zip(frames, boxes, marks, has_face):
        small = _resize_short(frame, SCALE)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        frame_sharp.append(laplacian_var(gray))
        noise.append(noise_sigma(gray))
        luma.append(gray.mean())
        contrast.append(gray.std())
        sat.append(cv2.cvtColor(small, cv2.COLOR_BGR2HSV)[:, :, 1].mean() / 255)
        if not f:
            eyes.append(None)
            continue
        x1, y1, x2, y2 = (int(v) for v in box)
        crop = cv2.cvtColor(frame[y1:y2, x1:x2], cv2.COLOR_BGR2GRAY)
        face_sharp.append(laplacian_var(cv2.resize(crop, (FACE, FACE), interpolation=cv2.INTER_AREA)))
        a, b = head_angles(lm, w, h)
        yaw.append(a)
        pitch.append(b)
        mouth.append(mouth_opening(lm, y2 - y1))
        eyes.append(eye_openness(lm))
        openings.append(mouth[-1])
        interiors.append(mouth_crop_interior(frame, lm, y2 - y1) if mouth[-1] >= MOUTH_OPEN else None)

    k = FLOW_SCALE / min(h, w)
    to_px_s = SCALE / FLOW_SCALE * fps                 # flow px/frame at FLOW_SCALE -> px/s at SCALE
    grays = [cv2.cvtColor(_resize_short(f, FLOW_SCALE), cv2.COLOR_BGR2GRAY) for f in frames]
    camera, body, flick = [], [], []
    for i in range(1, len(grays)):
        flow = cv2.calcOpticalFlowFarneback(grays[i - 1], grays[i], None, 0.5, 3, 15, 3, 5, 1.2, 0)
        move = np.median(flow.reshape(-1, 2), axis=0)
        camera.append(move * to_px_s)
        outside = np.ones(flow.shape[:2], bool)
        if has_face[i]:
            x1, y1, x2, y2 = (int(v * k) for v in boxes[i])
            outside[max(y1, 0):y2, max(x1, 0):x2] = False
        body.append(float(np.linalg.norm(flow - move, axis=2)[outside].mean()) * to_px_s)
        flick.append(flicker(grays[i - 1], grays[i], np.linalg.norm(flow, axis=2) < STATIC_FLOW))
    camera = np.array(camera).reshape(-1, 2)

    def med(v):
        v = [x for x in v if x is not None]
        return round(float(np.median(v)), 3) if v else None

    ratio = med([x / min(h, w) for x in face_h])
    return {
        "face_frames": round(sum(has_face) / len(frames), 3),
        "face_height_px": med(face_h),
        "face_height_ratio": ratio,
        "framing": framing(ratio),
        "face_sharpness": med(face_sharp),
        "frame_sharpness": med(frame_sharp),
        "noise_sigma": med(noise),
        "luma_mean": med(luma),
        "contrast": med(contrast),
        "saturation": med(sat),
        "flicker": med(flick),
        "camera_motion": {"speed_px_s": med(np.linalg.norm(camera, axis=1)), "kind": camera_kind(camera)},
        "body_motion": {"mean_px_s": round(float(np.mean(body)), 2) if body else None,
                        "p95_px_s": round(float(np.percentile(body, 95)), 2) if body else None},
        "head_motion": {"yaw_range_deg": spread(yaw), "pitch_range_deg": spread(pitch)},
        "mouth_activity": round(float(np.std(mouth)), 4) if mouth else None,
        "mouth_detail": mouth_detail_summary(interiors, openings),
        "blinks_per_min": blinks_per_minute(eyes, fps),
    }


def probe(path: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
                          "stream=codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,"
                          "nb_read_frames,sample_rate,channels:format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    rate = [float(x) for x in v["r_frame_rate"].split("/")]
    avg = [float(x) for x in v["avg_frame_rate"].split("/")]
    return {"resolution": [v["width"], v["height"]], "codec": v["codec_name"],
            "fps": round(rate[0] / rate[1], 3), "avg_fps": round(avg[0] / avg[1], 3) if avg[1] else None,
            "duration_s": round(float(d["format"]["duration"]), 3), "frames": int(v["nb_read_frames"]),
            "audio": {"codec": a["codec_name"], "sample_rate": int(a["sample_rate"]),
                      "channels": a["channels"]} if a else None}


def normalise(video: Path, audio: Path | None, crop: str | None, tmp: Path) -> Path:
    """The bake-off's scoring path: mux (and crop) with libx264 crf 16, then `fps=25` at crf 16."""
    first = video
    if audio or crop:
        first = tmp / "clip.mp4"
        inputs = ["-i", str(video)] + (["-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:a", "aac",
                                        "-shortest"] if audio else ["-c:a", "copy"])
        vf = ["-vf", f"crop={crop}"] if crop else []
        subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, *vf, "-c:v", "libx264", "-crf", "16",
                        "-pix_fmt", "yuv420p", str(first)], capture_output=True, check=True)
    clip = tmp / "clip25.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(first), "-vf", "fps=25", "-c:v", "libx264",
                    "-crf", "16", "-c:a", "copy", str(clip)], capture_output=True, check=True)
    return clip


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, type=Path, help="MuseTalk clone (models/syncnet, dwpose, s3fd)")
    ap.add_argument("--video", required=True, type=Path)
    ap.add_argument("--audio", type=Path, help="defaults to the video's own audio track")
    ap.add_argument("--ref-image", type=Path, help="reference portrait for identity")
    ap.add_argument("--crop", help="w:h:x:y of the picture to score, e.g. to drop a screen recording's UI")
    ap.add_argument("--out", type=Path, help="also write the JSON here")
    a = ap.parse_args()
    video, out = a.video.resolve(), a.out.resolve() if a.out else None
    audio = a.audio.resolve() if a.audio else None
    ref_image = a.ref_image.resolve() if a.ref_image else None     # before prepare() changes directory

    report = {"video": str(video), "audio_file": str(audio) if audio else None, "crop": a.crop, **probe(video)}
    sys.path.insert(0, str(Path(__file__).parent))
    import cv2
    from musetalk_run import prepare
    from syncnet_score import SyncScorer, read_video, read_wav16k
    with tempfile.TemporaryDirectory(prefix="vqs-") as tmp:
        clip = normalise(video, audio, a.crop, Path(tmp))
        frames, fps = read_video(clip)
        wav = read_wav16k(clip) if (audio or report["audio"]) else None
        src = prepare(a.src.resolve())
        import musetalk.utils.preprocessing as pre
        marks: list = []
        topdown = pre.inference_topdown

        def record(model, img):                    # keep the 68 points behind each box
            res = topdown(model, img)
            marks.append(np.asarray(res[0].pred_instances.keypoints[0][23:91], np.float64))
            return res
        pre.inference_topdown = record
        paths = []
        for i, f in enumerate(frames):
            paths.append(f"{tmp}/{i:08d}.png")
            cv2.imwrite(paths[-1], f)
        boxes, _ = pre.get_landmark_and_bbox(paths, 0)

    report["analysed"] = {"resolution": [frames[0].shape[1], frames[0].shape[0]], "fps": fps,
                          "frames": len(frames)}
    if wav is None:
        report["lipsync"] = {"confidence": None, "offset_ms": None, "reason": "no audio track"}
    elif np.sqrt(np.mean(wav ** 2)) < 1e-4:
        report["lipsync"] = {"confidence": None, "offset_ms": None, "reason": "the audio track is silent"}
    else:
        report["lipsync"] = SyncScorer(src).score(frames, boxes, wav, fps=fps)
    report |= picture_metrics(frames, boxes, marks, fps)
    if ref_image is None:
        report["identity"] = {"ref_image": None, "cosine_mean": None, "cosine_min": None,
                              "reason": "no --ref-image given"}
    else:
        cos = identity_cosines(frames, cv2.imread(str(ref_image)), FACE_ID)
        report["identity"] = {"ref_image": str(ref_image), **identity_summary(cos)}
    text = json.dumps(report, indent=2)
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text)
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
