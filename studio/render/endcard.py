"""A product channel's end card: its name, its address and the pack's disclaimer over the
story's last frame, blurred and slowly pushing in. Drawn by FFmpeg, never by an image model,
because a model cannot be trusted to spell an address and the pack bans lettering in prompts.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from studio.core.config import FFMPEG
from studio.render.assemble import _filter_path, probe

#: Each line as (font size, top edge), both as fractions of the picture width and height.
#: The disclaimer sits above the bottom fifth, which the platforms' own buttons cover.
LAYOUT = {"title": (0.12, 0.38), "url": (0.065, 0.48), "note": (0.032, 0.74)}


def _font() -> str:
    """The caption font's bold face, as a file: drawtext takes a path, libass takes a name."""
    return subprocess.run(["fc-match", "-f", "%{file}", "DejaVu Sans:bold"],
                          check=True, capture_output=True, text=True).stdout.strip()


def render_end_card(picture: Path, out: Path, *, title: str, url: str | None, note: str | None,
                    seconds: float, fps: int = 30) -> Path:
    """`seconds` of card at the picture's size. The background keeps moving (a 12% push-in)
    so the master's static-frame check never reads the card as a held still."""
    video = next(s for s in probe(picture)["streams"] if s.get("codec_type") == "video")
    w, h = video["width"], video["height"]
    out.parent.mkdir(parents=True, exist_ok=True)
    last = out.with_suffix(".last.png")
    subprocess.run(FFMPEG + ["-sseof", "-0.2", "-i", str(picture), "-frames:v", "1", "-update", "1",
                             str(last)], check=True, capture_output=True)
    frames = round(seconds * fps)
    chain = [f"scale={w * 2}:{h * 2}", "boxblur=24:2", "eq=brightness=-0.22:saturation=0.8",
             f"zoompan=z='1+0.12*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
             f":d={frames}:s={w}x{h}:fps={fps}"]
    font = _filter_path(Path(_font()))
    texts = []
    for key, text in (("title", title), ("url", url), ("note", note)):
        if not text:
            continue
        size, top = LAYOUT[key]
        # Read from a file with expansion off, so ':', quotes and '%' in the text are literal.
        path = out.with_suffix(f".{key}.txt")
        path.write_text(text, encoding="utf-8")
        texts.append(path)
        chain.append(f"drawtext=fontfile={font}:textfile={_filter_path(path)}:expansion=none"
                     f":fontsize={round(w * size)}:fontcolor=white:borderw={max(2, round(w * size / 14))}"
                     f":bordercolor=black@0.7:x=(w-text_w)/2:y={round(h * top)}")
    chain.append("format=yuv420p")
    try:
        subprocess.run(FFMPEG + ["-i", str(last), "-vf", ",".join(chain), "-frames:v", str(frames),
                                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
                                 "-r", str(fps), "-an", str(out)], check=True, capture_output=True)
    finally:
        last.unlink(missing_ok=True)
        for path in texts:
            path.unlink(missing_ok=True)
    return out
