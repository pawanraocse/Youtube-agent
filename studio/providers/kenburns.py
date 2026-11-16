"""Ken Burns camera moves over a still, the default picture path (8 GB constraint).

Not parallax: there is no depth separation, only a smooth virtual camera. The move
is chosen per shot by the storyboard (push in, pull out, pan, tilt, drift), so
consecutive shots do not repeat one motion and the master never reads as a
slideshow. The still is upscaled before `zoompan`, because zoompan rounds its
crop window to whole pixels and at 1:1 that rounding is visible as judder.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

FFMPEG = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
FPS = 30
ZOOM = 0.14          # total zoom travel across a shot; more reads as a crash zoom

# Expressions in zoompan terms: `on` is the output frame, `p` the eased progress.
MOVES = {
    "push_in":   ("1+{z}*p", "(iw-iw/zoom)/2", "(ih-ih/zoom)/2"),
    "pull_out":  ("1+{z}*(1-p)", "(iw-iw/zoom)/2", "(ih-ih/zoom)/2"),
    "pan_left":  ("1+{z}", "(iw-iw/zoom)*(1-p)", "(ih-ih/zoom)/2"),
    "pan_right": ("1+{z}", "(iw-iw/zoom)*p", "(ih-ih/zoom)/2"),
    "tilt_up":   ("1+{z}", "(iw-iw/zoom)/2", "(ih-ih/zoom)*(1-p)"),
    "tilt_down": ("1+{z}", "(iw-iw/zoom)/2", "(ih-ih/zoom)*p"),
    "drift":     ("1+{z}*0.5+{z}*0.3*p", "(iw-iw/zoom)*(0.35+0.3*p)", "(ih-ih/zoom)*(0.45+0.1*p)"),
}


def camera_of(motion: str) -> str:
    """`motion` arrives as "kenburns:pan_left"; a bare kind gets a gentle push."""
    _, _, cam = motion.partition(":")
    return cam if cam in MOVES else "push_in"


class KenBurns:
    def __init__(self, width: int = 1920, height: int = 1080) -> None:
        self.width, self.height = width, height

    def animate(self, still: Path, out: Path, *, duration_ms: int, motion: str) -> Path:
        out.parent.mkdir(parents=True, exist_ok=True)
        frames = max(2, round(duration_ms / 1000 * FPS))
        z, x, y = MOVES[camera_of(motion)]
        ease = f"(1-cos(PI*on/{frames - 1}))/2"           # smooth start and stop
        # `p` is the only lowercase p in these expressions (iw, ih, zoom, PI have none).
        z, x, y = (e.replace("{z}", str(ZOOM)).replace("p", f"({ease})") for e in (z, x, y))
        vf = (f"scale={self.width * 2}:{self.height * 2}:force_original_aspect_ratio=increase,"
              f"crop={self.width * 2}:{self.height * 2},"
              f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={self.width}x{self.height}:fps={FPS},"
              "format=yuv420p")
        # Written aside and renamed, so a killed encode never leaves a clip that a
        # resume would take for finished.
        tmp = out.with_suffix(".tmp.mp4")
        subprocess.run(FFMPEG + ["-i", str(still), "-vf", vf, "-frames:v", str(frames),
                                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                                 "-r", str(FPS), str(tmp)], check=True, capture_output=True)
        tmp.replace(out)
        return out
