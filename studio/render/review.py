"""Contact sheets: what a reviewing agent looks at instead of watching a video.

One JPEG of up to twenty evenly spaced frames. The studio-editor reads the picture's
sheet at LOCK 2 and the studio-qc reads the master's at LOCK 3; both are ordinary
image reads, so no agent ever needs a video decoder.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from studio.core.config import FFMPEG

COLS, ROWS = 5, 4


def contact_sheet(video: Path, out: Path) -> Path:
    from studio.render.assemble import probe
    duration = float(probe(video)["format"]["duration"])
    every = max(duration / (COLS * ROWS), 0.1)
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(FFMPEG + ["-i", str(video), "-vf",
                             f"fps=1/{every:.3f},scale=320:-2,tile={COLS}x{ROWS}",
                             "-frames:v", "1", "-q:v", "4", str(out)],
                   check=True, capture_output=True)
    return out
