"""A 9:16 short cut from a finished 16:9 long cut, with no new GPU render.

Centre-cropping the long master (B10's verticals) works for a character framed in the middle
of the frame and fails for a product screen: the crop cuts every line of the UI. So the short
is built from the long cut's own shots: a `drawn` shot is drawn again at the portrait size from
the same params (its camera frames the same element across the phone's width), and every other
shot is centre-cropped from the uncaptioned picture. The operator names the sentences of the
voice-over that make the short; their spans are cut from that portrait picture and the voice,
over the long cut's music bed, with captions in vertical geometry and the channel's end card.
"""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

from studio.core.cas import hash_inputs, sha256_file
from studio.core.config import FFMPEG

FPS = 30
#: Held after the last sentence of each run, so a cut never clips a word's tail.
TAIL_MS = 400
#: A short's phrase captions against the platform size (56 px at 1080 wide, 3% of a 1920-tall
#: frame, read as small on a phone in E01's shorts): 84 px, 118 px in Devanagari.
SHORT_CAPTION_SCALE = 1.5


def frame_ms(start_ms: int, end_ms: int) -> int:
    """Whole frames between a shot's absolute edges, as B6 counts them."""
    return round((round(end_ms * FPS / 1000) - round(start_ms * FPS / 1000)) * 1000 / FPS)


def spans(timeline: list[dict], chunks: list[int]) -> list[tuple[int, int]]:
    """(start_ms, end_ms) per run of consecutive chunks. A run ends at the next chunk's start
    when that chunk is also chosen, else after a short tail that never reaches the next line."""
    if not chunks:
        raise ValueError("a short needs at least one sentence")
    if sorted(set(chunks)) != chunks:
        raise ValueError(f"chunks must be ascending and distinct, got {chunks}")
    bad = [c for c in chunks if not 0 <= c < len(timeline)]
    if bad:
        raise ValueError(f"no such sentence {bad}; the voice-over has {len(timeline)} (0-{len(timeline) - 1})")
    runs, start = [], chunks[0]
    for prev, cur in zip(chunks, chunks[1:] + [None]):
        if cur == prev + 1:
            continue
        nxt = timeline[prev + 1]["start_ms"] if prev + 1 < len(timeline) else None
        end = timeline[prev]["end_ms"] + TAIL_MS
        runs.append((timeline[start]["start_ms"], min(end, nxt) if nxt is not None else end))
        start = cur
    return runs


def crop_filter(width: int, height: int, centre: float = 0.5) -> str:
    """A full-height `width:height` window of a wider frame, centred at `centre` of its width
    (0 to 1) and kept inside it."""
    w = f"min(iw,ih*{width}/{height})"
    return f"crop='{w}':'min(ih,iw*{height}/{width})':'max(0,min(iw-ow,iw*{centre}-ow/2))':'(ih-oh)/2'"


def portrait_picture(shots: list[dict], picture: Path, out: Path, *, root_dir: Path,
                     width: int = 1080, height: int = 1920, crop_x: dict[int, float] | None = None,
                     graphic_style: dict | None = None, motion=None) -> Path:
    """The whole long cut in portrait, shot by shot, the same length as `picture`. Clips are
    content-addressed in `out.parent / "clips"`, so a second short of the episode reuses them.
    `crop_x` moves a cropped shot's window to its subject: {shot idx: centre, 0 to 1}.
    A graphic (the motion format) is drawn again at 9:16 in `graphic_style`, the style B6 drew the
    long cut in, by `motion` (Hyperframes unless given)."""
    from studio.render.drawn import VERSION as drawn_version
    from studio.render.drawn import inputs_digest, render_drawn
    work = out.parent / "clips"
    work.mkdir(parents=True, exist_ok=True)
    pic_sha = sha256_file(picture)
    clips = []
    for s in shots:
        ms = frame_ms(s["start_ms"], s["end_ms"])
        if s.get("motion") == "graphic" and s.get("graphic"):
            if graphic_style is None:
                raise ValueError(f"shot {s['idx']} is a graphic, but the episode has no graphic_style.json")
            if motion is None:
                from studio.providers.hyperframes import HyperframesMotion
                motion = HyperframesMotion(root_dir / "data" / "cache" / "motion")
            from studio.render.motion.compose import VERSION as graphic_version
            g = s["graphic"]
            image = {"image": str(root_dir / g["image"])} if g.get("image") else {}
            clip = work / f"{hash_inputs(json.dumps(g, sort_keys=True), json.dumps(graphic_style, sort_keys=True), 'graphic', graphic_version, type(motion).__name__, ms, width, height, *([sha256_file(Path(image['image']))] if image else []))[:16]}.mp4"
            if not clip.exists():
                motion.render({**g, **image, "duration_ms": ms, "aspect": "9:16"}, graphic_style, clip)
        elif s.get("motion") == "drawn" and s.get("drawn"):
            page = root_dir / s["drawn"]["page"]
            params = s["drawn"].get("params") or {}
            loads = inputs_digest(page, s["drawn"].get("inputs") or [])
            clip = work / f"{hash_inputs(sha256_file(page), json.dumps(params, sort_keys=True), 'drawn', drawn_version, ms, width, height, *loads)[:16]}.mp4"
            if not clip.exists():
                render_drawn(page, clip, duration_ms=ms, params=params, width=width, height=height)
        else:
            centre = (crop_x or {}).get(s["idx"], 0.5)
            if not 0 <= centre <= 1:
                raise ValueError(f"shot {s['idx']}: crop centre {centre} is not between 0 and 1")
            key = (pic_sha, "crop", s["start_ms"], ms, width, height) + ((centre,) if centre != 0.5 else ())
            clip = work / f"{hash_inputs(*key)[:16]}.mp4"
            if not clip.exists():
                frames = round(ms * FPS / 1000)
                subprocess.run(FFMPEG + [
                    "-ss", f"{round(s['start_ms'] * FPS / 1000) / FPS:.4f}", "-i", str(picture),
                    "-frames:v", str(frames), "-an",
                    "-vf", f"{crop_filter(width, height, centre)},scale={width}:{height},setsar=1,fps={FPS}",
                    "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p", str(clip)],
                    check=True, capture_output=True)
        clips.append(clip)
    listing = out.with_suffix(".txt")
    listing.write_text("".join(f"file '{c.resolve()}'\n" for c in clips))
    subprocess.run(FFMPEG + ["-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(out)],
                   check=True, capture_output=True)
    listing.unlink(missing_ok=True)
    return out


def cut(video: Path, audio: Path, runs: list[tuple[int, int]], out_video: Path, out_audio: Path) -> None:
    """The chosen runs of `video` and `audio`, joined in order, frame-exact."""
    v = ";".join(f"[0:v]trim=start={a / 1000:.3f}:end={b / 1000:.3f},setpts=PTS-STARTPTS[v{i}]"
                 for i, (a, b) in enumerate(runs))
    a_ = ";".join(f"[0:a]atrim=start={a / 1000:.3f}:end={b / 1000:.3f},asetpts=PTS-STARTPTS[a{i}]"
                  for i, (a, b) in enumerate(runs))
    n = len(runs)
    subprocess.run(FFMPEG + ["-i", str(video), "-filter_complex",
                             v + ";" + "".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[v]",
                             "-map", "[v]", "-r", str(FPS), "-c:v", "libx264", "-preset", "fast", "-crf", "17",
                             "-pix_fmt", "yuv420p", str(out_video)], check=True, capture_output=True)
    subprocess.run(FFMPEG + ["-i", str(audio), "-filter_complex",
                             a_ + ";" + "".join(f"[a{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1[a]",
                             "-map", "[a]", "-ar", "48000", "-ac", "1", str(out_audio)],
                   check=True, capture_output=True)


def rebase_words(words: list[dict], runs: list[tuple[int, int]]) -> list[dict]:
    """The aligned words that fall in the runs, on the short's own clock."""
    out, offset = [], 0.0
    for a, b in runs:
        t0, t1 = a / 1000, b / 1000
        out += [{**w, "start": round(w["start"] - t0 + offset, 3), "end": round(min(w["end"], t1) - t0 + offset, 3)}
                for w in words if t0 <= w["start"] < t1]
        offset += t1 - t0
    return out


def make_short(root: Path, chunks: list[int], *, root_dir: Path, end_card: dict | None = None,
               note: str | None = None, style: str = "phrase", crop_x: dict[int, float] | None = None) -> dict:
    """`root/short/short.mp4` from an episode whose B8 has run. Returns what it made."""
    from studio.core.config import PlatformSpec
    from studio.render.assemble import concat_with_silence, concat_with_transitions, mix_audio, mux
    from studio.render.captions import burn_captions
    spec = PlatformSpec.load("vertical")
    from studio.render.assemble import probe
    timeline = json.loads((root / "vo_timeline.json").read_text())
    runs = spans(timeline, chunks)
    if (root / "vo_en.wav").exists():       # the last line's tail never runs past the voice itself
        voice_ms = round(float(probe(root / "vo_en.wav")["format"]["duration"]) * 1000)
        runs = [(a, min(b, voice_ms)) for a, b in runs]
    seconds = sum(b - a for a, b in runs) / 1000
    if seconds > spec.max_seconds:
        raise ValueError(f"the short runs {seconds:.1f} s; vertical platforms take at most {spec.max_seconds} s")
    d = root / "short"
    d.mkdir(exist_ok=True)
    shots = json.loads((root / "shots.json").read_text())
    shots = shots["shots"] if isinstance(shots, dict) else shots
    look = json.loads((root / "graphic_style.json").read_text()) if (root / "graphic_style.json").exists() else None
    portrait = portrait_picture(shots, root / "picture.mp4", d / "portrait.mp4", root_dir=root_dir,
                                width=spec.width, height=spec.height, crop_x=crop_x, graphic_style=look)
    cut(portrait, root / "vo_en.wav", runs, d / "picture.mp4", d / "vo.wav")
    words = json.loads((root / "alignment.json").read_text())
    if look is not None:        # F3: no caption over words a kinetic graphic already shows
        from studio.render.captions import off_screen_words
        words = off_screen_words(words, shots)
    words = rebase_words(words, runs)
    from studio.render.captions import _script_scale, caption_font_px
    font_px = math.ceil(caption_font_px(spec.width) * SHORT_CAPTION_SCALE * _script_scale(words)) \
        if style == "phrase" else None
    captioned, cues = burn_captions(d / "picture.mp4", words, d / "picture_captioned.mp4", spec=spec, style=style,
                                    font_px=font_px, look=look)
    vo, length_ms = d / "vo.wav", round(seconds * 1000)
    if end_card:
        from studio.render.endcard import render_end_card
        tail = render_end_card(d / "picture.mp4", d / "end_card.mp4", title=end_card["title"],
                               url=end_card.get("url"), note=note, seconds=end_card["seconds"])
        captioned = concat_with_transitions([captioned, tail], ["cut", "dip_black"], d / "picture_card.mp4")
        vo = concat_with_silence([(vo, round(end_card["seconds"] * 1000))], d / "vo_card.wav")
        length_ms += round(end_card["seconds"] * 1000)
    bed = root / "music_bed.wav"
    music = None
    if bed.exists():
        music = d / "music.wav"
        subprocess.run(FFMPEG + ["-i", str(bed), "-t", f"{length_ms / 1000:.3f}", "-af",
                                 f"afade=t=out:st={max(0.0, length_ms / 1000 - 1.5):.3f}:d=1.5",
                                 str(music)], check=True, capture_output=True)
    mixed = mix_audio(vo, music, d / "mix.wav")
    master = mux(captioned, mixed, d / "short.mp4")
    (d / "short.json").write_text(json.dumps({"chunks": chunks, "runs_ms": runs, "seconds": round(length_ms / 1000, 3),
                                              "lines": [timeline[c]["text"] for c in chunks]},
                                             ensure_ascii=False, indent=2))
    return {"file": str(master), "seconds": round(length_ms / 1000, 3), "runs_ms": runs, "cues": len(cues)}
