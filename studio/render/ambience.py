"""Scene ambience beneath every scene (REQ-027): the sound of the place.

Synthesised with FFmpeg's own generators — filtered noise, modulated tones, sparse
random impulses — so it is our own work, cleared for every platform, costs no model
and no licence. The storyboard names a bed per shot (or one for the whole board);
the track follows the shot timeline, holding a bed across consecutive shots that
share it and fading out and in where the place changes, so a cut to a new scene is heard.

Spot foley — a footstep landing on a frame — needs picture analysis this studio
does not do; the bed is what sits "beneath every scene".
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from studio.core.config import FFMPEG

RATE = 48000
LEVEL_LUFS = -34.0     # ~14 LU under the voice (chunks sit at -20): felt more than heard
FADE_S = 0.4

# Each bed is one lavfi graph ending in [out0]. Noise is seeded: anoisesrc picks a random
# seed by default, and the same episode must render the same bytes every time.
BEDS = {
    "wind":     "anoisesrc=seed=7:c=brown:a=0.7:r=48000,bandpass=f=420:width_type=o:w=2.5,"
                "tremolo=f=0.13:d=0.75[out0]",
    "water":    "anoisesrc=seed=7:c=pink:a=0.5:r=48000,highpass=f=250,lowpass=f=3800,tremolo=f=2.7:d=0.35[out0]",
    "rain":     "anoisesrc=seed=7:c=white:a=0.3:r=48000,highpass=f=1400,lowpass=f=9000,tremolo=f=11:d=0.15[out0]",
    "fire":     "anoisesrc=seed=7:c=brown:a=0.5:r=48000,lowpass=f=500[r];"
                "aevalsrc=exprs='if(lt(random(0),0.0009),random(1)*1.6-0.8,0)':s=48000,highpass=f=1800[c];"
                "[r][c]amix=inputs=2:normalize=0[out0]",
    "night":    "anoisesrc=seed=7:c=brown:a=0.25:r=48000,lowpass=f=700[w];"
                "aevalsrc=exprs='0.08*sin(2*PI*4650*t)*gt(sin(2*PI*28*t),0.55)*gt(sin(2*PI*0.71*t),-0.3)':s=48000[k];"
                "[w][k]amix=inputs=2:normalize=0[out0]",
    "crowd":    "anoisesrc=seed=7:c=pink:a=0.5:r=48000,bandpass=f=900:width_type=o:w=2.2,tremolo=f=0.45:d=0.5[out0]",
    "forest":   "anoisesrc=seed=7:c=brown:a=0.35:r=48000,bandpass=f=500:width_type=o:w=2,tremolo=f=0.1:d=0.6[l];"
                "aevalsrc=exprs='0.06*sin(2*PI*(3200+900*sin(2*PI*11*t))*t)*gt(sin(2*PI*0.37*t),0.96)':s=48000[b];"
                "[l][b]amix=inputs=2:normalize=0[out0]",
    "interior": "anoisesrc=seed=7:c=brown:a=0.4:r=48000,lowpass=f=260[out0]",
}
KINDS = ("none", *BEDS)


def bed(kind: str, duration_ms: int, out: Path) -> Path:
    """One bed of `kind`, stereo 48 kHz, levelled and faded at both ends."""
    seconds = duration_ms / 1000
    fade_out = max(0.0, seconds - FADE_S)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp.wav")
    subprocess.run(FFMPEG + ["-f", "lavfi", "-i", BEDS[kind], "-t", f"{seconds:.3f}",
                             "-af", f"loudnorm=I={LEVEL_LUFS}:TP=-9,afade=t=in:d={FADE_S},"
                                    f"afade=t=out:st={fade_out:.3f}:d={FADE_S},"
                                    "aformat=sample_fmts=s16:sample_rates=48000:channel_layouts=stereo",
                             str(tmp)], check=True, capture_output=True)
    tmp.replace(out)
    return out


def runs(shots: list[dict]) -> list[tuple[str, int, int]]:
    """Consecutive shots sharing a bed merge into one run: (kind, start_ms, end_ms)."""
    out: list[tuple[str, int, int]] = []
    for s in shots:
        kind = s.get("ambience") or "none"
        if out and out[-1][0] == kind and out[-1][2] == s["start_ms"]:
            out[-1] = (kind, out[-1][1], s["end_ms"])
        else:
            out.append((kind, s["start_ms"], s["end_ms"]))
    return out


def scene_track(shots: list[dict], out: Path) -> Path | None:
    """The whole episode's ambience, sample-aligned to the shots; None when no shot
    asks for one (the mix then carries room tone alone)."""
    plan = runs(shots)
    if all(kind == "none" for kind, _, _ in plan):
        return None
    parts = []
    for i, (kind, start, end) in enumerate(plan):
        piece = out.parent / f"{out.stem}-{i:03d}.wav"
        if kind == "none":
            subprocess.run(FFMPEG + ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                                     "-t", f"{(end - start) / 1000:.3f}", "-c:a", "pcm_s16le", str(piece)],
                           check=True, capture_output=True)
        else:
            bed(kind, end - start, piece)
        parts.append(piece)
    listing = out.with_suffix(".txt")
    listing.write_text("".join(f"file '{p.resolve()}'\n" for p in parts), encoding="utf-8")
    tmp = out.with_suffix(".tmp.wav")
    subprocess.run(FFMPEG + ["-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(tmp)],
                   check=True, capture_output=True)
    tmp.replace(out)
    for p in parts:
        p.unlink(missing_ok=True)
    listing.unlink(missing_ok=True)
    return out
