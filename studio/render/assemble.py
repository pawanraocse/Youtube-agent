"""FFmpeg assembly: picture to the locked voice-over, then the mix and the master.

Picture is cut to narration, never the other way round. Music ducks under the
voice via sidechain compression, because music sitting at a flat level under
speech is the loudest amateur tell in this medium.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

FFMPEG = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]


def _run(args: list[str]) -> None:
    subprocess.run(args, check=True, capture_output=True)


def concat_clips(clips: list[Path], out: Path) -> Path:
    """Join shot clips in order. Stream copy — no re-encode, so it is near-instant."""
    out.parent.mkdir(parents=True, exist_ok=True)
    listing = out.with_suffix(".concat.txt")
    listing.write_text("".join(f"file '{c.resolve()}'\n" for c in clips), encoding="utf-8")
    _run(FFMPEG + ["-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(out)])
    listing.unlink(missing_ok=True)
    return out


def _mix_chain(*, music: bool, duck_db: float, hp_hz: int, room_tone_db: float | None,
               ambience: bool = False) -> tuple[str, int]:
    """The filtergraph, and how many generated inputs it expects after the voice.

    The music is high-passed at `hp_hz` before it ducks: below about 200 Hz a bed
    only muddies the voice's fundamental, and nobody hears it on a phone anyway. A
    room-tone bed under everything stops digital silence between sentences, which
    reads as a dropout rather than a pause.
    """
    # Every branch is forced to one layout first. sidechaincompress cannot negotiate
    # a mono key against a stereo bed, and the voice is read twice (key and mix),
    # which a filtergraph only allows through an explicit split.
    fmt = "aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo"
    beds = []
    chain = f"[0:a]{fmt},asplit=2[vo][key];"
    if music:
        chain += (f"[1:a]{fmt},highpass=f={hp_hz},volume=0.35[bed];"
                  f"[bed][key]sidechaincompress=threshold=0.05:ratio=8:attack=5:release=250"
                  f":makeup={duck_db / 12:.2f}[ducked];")
        beds.append("[ducked]")
    idx = 2 if music else 1
    if room_tone_db is not None:
        chain += f"[{idx}:a]{fmt},lowpass=f=900,volume={room_tone_db}dB[room];"
        beds.append("[room]")
        idx += 1
    if ambience:
        # Already levelled ~20 LU under the master (render/ambience.py); not ducked,
        # because the place should not breathe with the narrator.
        chain += f"[{idx}:a]{fmt}[amb];"
        beds.append("[amb]")
    if not music:
        chain += "[key]anullsink;"      # the sidechain key exists only for the music duck
    if beds:
        chain += (f"[vo]{''.join(beds)}amix=inputs={1 + len(beds)}:duration=first"
                  ":dropout_transition=0:normalize=0[mixed];[mixed]")
    else:
        chain += "[vo]"
    chain += "loudnorm=I=-14:TP=-1.5:LRA=7[out]"
    return chain, len(beds)


def mix_audio(vo: Path, music: Path | None, out: Path, *, duck_db: float = 12.0,
              hp_hz: int = 200, room_tone_db: float | None = None, ambience: Path | None = None) -> Path:
    """Voice plus an optional ducked, high-passed music bed and room tone,
    normalised to broadcast loudness."""
    out.parent.mkdir(parents=True, exist_ok=True)
    chain, _ = _mix_chain(music=music is not None, duck_db=duck_db, hp_hz=hp_hz,
                          room_tone_db=room_tone_db, ambience=ambience is not None)
    inputs = ["-i", str(vo)]
    if music is not None:
        inputs += ["-i", str(music)]
    if room_tone_db is not None:
        inputs += ["-f", "lavfi", "-i", "anoisesrc=color=brown:amplitude=0.5:r=48000"]
    if ambience is not None:
        inputs += ["-i", str(ambience)]
    _run(FFMPEG + inputs + ["-filter_complex", chain, "-map", "[out]",
                            "-ar", "48000", "-ac", "2", str(out)])
    return out


def match_levels(wavs: list[Path], *, target_lufs: float = -20.0, tolerance_lu: float = 0.5) -> list[Path]:
    """REQ-015: bring every narration chunk to one integrated level before concat.

    A TTS voice drifts a few LU between sentences, and two adjacent chunks more than
    2 LU apart sound like two takes. Each chunk is measured and gained in place;
    chunks already within `tolerance_lu` are left untouched.
    """
    from studio.checks import _loudness
    for wav in wavs:
        level = _loudness(wav)["input_i"]
        if level == float("-inf") or abs(level - target_lufs) <= tolerance_lu:
            continue
        tmp = wav.with_suffix(".lvl.wav")
        _run(FFMPEG + ["-i", str(wav), "-af", f"volume={target_lufs - level:.2f}dB,alimiter=limit=0.89",
                       "-ar", "48000", "-ac", "1", str(tmp)])
        tmp.replace(wav)
    return wavs


def mux(video: Path, audio: Path, out: Path, *, nvenc: bool = False) -> Path:
    """Marry picture and mix into the master. Shortest stream wins, so a long
    picture tail cannot leave silence hanging off the end."""
    out.parent.mkdir(parents=True, exist_ok=True)
    vcodec = ["-c:v", "h264_nvenc", "-preset", "p4"] if nvenc else ["-c:v", "copy"]
    _run(FFMPEG + ["-i", str(video), "-i", str(audio), *vcodec,
                   "-c:a", "aac", "-b:a", "192k", "-shortest",
                   "-movflags", "+faststart", str(out)])
    return out


def probe(path: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration:stream=width,height,codec_type",
         "-of", "json", str(path)],
        check=True, capture_output=True, text=True,
    )
    import json as _json
    return _json.loads(out.stdout)
