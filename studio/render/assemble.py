"""FFmpeg assembly: picture to the locked voice-over, then the mix and the master.

Picture is cut to narration, never the other way round. Music ducks under the
voice via sidechain compression, because music sitting at a flat level under
speech is the loudest amateur tell in this medium.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from studio.core.config import FFMPEG


def _run(args: list[str]) -> None:
    subprocess.run(args, check=True, capture_output=True)


#: Length of each transition in seconds. A dissolve overlaps the two shots, so it is held
#: half before and half after the cut. A dip to black fades out over the last half of the
#: outgoing shot and in over the first half of the incoming one, so black falls on the cut.
TRANSITION_S = {"dissolve": 0.5, "dip_black": 0.4}


def concat_with_transitions(clips: list[Path], transitions: list[str], out: Path, *, fps: int = 30,
                            lut: Path | None = None, graded: list[bool] | None = None) -> Path:
    """Join shot clips, with a dissolve or dip where `transitions[i]` says so (clip 0's entry is
    ignored). Every transition is centred on its cut, so total length and each cut stay where
    the voice-over puts them. Dissolves are xfade overlaps; a dip is two fades that meet at the
    cut. V-4: `lut` (a .cube file) grades every clip whose `graded` entry is true (all when
    `graded` is None). All-cut, ungraded input is a stream copy; anything else re-encodes."""
    if len(transitions) != len(clips):
        raise ValueError(f"{len(transitions)} transitions for {len(clips)} clips")
    unknown = sorted({t for t in transitions[1:] if t != "cut" and t not in TRANSITION_S})
    if unknown:
        raise ValueError(f"unknown transition {', '.join(map(repr, unknown))}; use cut, dissolve or dip_black")
    kinds = ["cut", *transitions[1:]]
    if graded is not None and len(graded) != len(clips):
        raise ValueError(f"{len(graded)} grade flags for {len(clips)} clips")
    if lut is not None and not Path(lut).is_file():
        raise FileNotFoundError(f"grade LUT {lut} is missing")
    grade = [lut is not None and (graded is None or graded[i]) for i in range(len(clips))]
    if all(k == "cut" for k in kinds) and not any(grade):
        return concat_clips(clips, out)
    durs = [float(probe(c)["format"]["duration"]) for c in clips]
    head, tail = [0.0] * len(clips), [0.0] * len(clips)
    fade_in, fade_out = [0.0] * len(clips), [0.0] * len(clips)
    for i in range(1, len(clips)):
        kind = kinds[i]
        if kind == "dissolve":
            d = TRANSITION_S[kind]
            if durs[i - 1] < d or durs[i] < d:
                raise ValueError(f"shot {i} is shorter than its {kind} ({d:.1f} s): make it longer or cut")
            tail[i - 1], head[i] = d / 2, d / 2
        elif kind == "dip_black":
            half = TRANSITION_S[kind] / 2
            if durs[i - 1] < half or durs[i] < half:
                raise ValueError(f"shot {i} is shorter than its {kind} ({half * 2:.1f} s): make it longer or cut")
            fade_out[i - 1], fade_in[i] = half, half
    streams = probe(clips[0])["streams"]
    w, h = next((s["width"], s["height"]) for s in streams if s.get("codec_type") == "video")
    # Groups of clips joined by transitions; cuts separate groups and are concatenated.
    groups, cur = [], [0]
    for i in range(1, len(clips)):
        if kinds[i] != "dissolve":  # cuts and dips join by concat; only dissolves overlap
            groups.append(cur)
            cur = []
        cur.append(i)
    groups.append(cur)
    filters, labels, lengths = [], [], []
    for i in range(len(clips)):
        fades = []
        if fade_in[i]:
            fades.append(f"fade=t=in:st=0:d={fade_in[i]:.4f}:color=black")
        if fade_out[i]:
            fades.append(f"fade=t=out:st={durs[i] - fade_out[i]:.4f}:d={fade_out[i]:.4f}:color=black")
        pads = []
        if head[i]:
            pads.append(f"tpad=start_duration={head[i]:.4f}:start_mode=clone")
        if tail[i]:
            pads.append(f"tpad=stop_duration={tail[i]:.4f}:stop_mode=clone")
        look = [f"lut3d=file={_filter_path(lut)}"] if grade[i] else []
        chain = ",".join([*look, *fades, *pads, f"scale={w}:{h}", f"fps={fps}", "format=yuv420p", "setsar=1"])
        filters.append(f"[{i}:v]{chain}[v{i}]")
        lengths.append(durs[i] + head[i] + tail[i])
    n_xf = 0
    for g in groups:
        acc, acc_len = f"[v{g[0]}]", lengths[g[0]]
        for j in g[1:]:
            d = TRANSITION_S["dissolve"]
            n_xf += 1
            label = f"[x{n_xf}]"
            filters.append(f"{acc}[v{j}]xfade=transition=fade:duration={d:.4f}:offset={acc_len - d:.4f}{label}")
            acc, acc_len = label, acc_len + lengths[j] - d
        labels.append((acc, acc_len))
    if len(labels) == 1:
        final = labels[0][0]
    else:
        final = "[vout]"
        filters.append("".join(lbl for lbl, _ in labels) + f"concat=n={len(labels)}:v=1:a=0{final}")
    out.parent.mkdir(parents=True, exist_ok=True)
    args = FFMPEG + [*sum((["-i", str(c)] for c in clips), []), "-filter_complex", ";".join(filters),
                     "-map", final, "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
                     "-pix_fmt", "yuv420p", "-r", str(fps), "-an", str(out)]
    _run(args)
    return out


def _filter_path(p: Path) -> str:
    """A path as an ffmpeg filter argument, quoted so ':' and ',' are literal. A quote in the
    path cannot be escaped portably through both filtergraph levels, so it is refused."""
    path = str(Path(p).resolve())
    if "'" in path:
        raise ValueError(f"rename {path}: a quote in a filter path is not supported")
    return f"'{path}'"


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
        # Seeded: anoisesrc picks a random seed by default, and a remix must write the same bytes.
        inputs += ["-f", "lavfi", "-i", "anoisesrc=seed=7:color=brown:amplitude=0.5:r=48000"]
    if ambience is not None:
        inputs += ["-i", str(ambience)]
    _run(FFMPEG + inputs + ["-filter_complex", chain, "-map", "[out]",
                            "-ar", "48000", "-ac", "2", str(out)])
    return out


def match_levels(wavs: list[Path], *, target_lufs: float = -20.0, tolerance_lu: float = 0.5) -> list[Path]:
    """REQ-015: bring every narration chunk to one integrated level before concat.

    A TTS voice drifts a few LU between sentences, and two adjacent chunks more than
    2 LU apart sound like two takes. Each chunk is measured and gained into a sibling
    `<name>.lvl.wav`, made once; chunks already within `tolerance_lu` are used as they are.
    Returns the files to use, in order. The take itself is never rewritten: gained in place,
    a take measured outside the tolerance again (-19 LUFS) and was gained and shifted 5 ms by
    alimiter on every run, so the voice-over and every presenter clip key changed each time.
    """
    from studio.checks import _loudness
    out = []
    for wav in wavs:
        lvl = wav.with_suffix(".lvl.wav")
        if not lvl.exists():
            level = _loudness(wav)["input_i"]
            if level == float("-inf") or abs(level - target_lufs) <= tolerance_lu:
                out.append(wav)
                continue
            tmp = wav.with_suffix(".lvl.tmp.wav")
            _run(FFMPEG + ["-i", str(wav), "-af", f"volume={target_lufs - level:.2f}dB,alimiter=limit=0.89",
                           "-ar", "48000", "-ac", "1", str(tmp)])
            tmp.replace(lvl)
        out.append(lvl)
    return out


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


def concat_with_silence(parts: list[tuple[Path, int]], out: Path) -> Path:
    """Join voice chunks, each followed by its authored pause, into one 48 kHz mono track.
    REQ-013/014: the pauses are exact to ±10 ms and the timeline to ±20 ms (E-2)."""
    inputs, filters = [], []
    for i, (wav, pause_ms) in enumerate(parts):
        inputs += ["-i", str(wav)]
        # apad with pad_dur=0 pads forever and ffmpeg never exits: a zero pause passes through.
        pad = f"apad=pad_dur={pause_ms / 1000:.3f}" if pause_ms > 0 else "anull"
        filters.append(f"[{i}:a]{pad}[a{i}]")
    chain = ";".join(filters) + ";" + "".join(f"[a{i}]" for i in range(len(parts)))
    chain += f"concat=n={len(parts)}:v=0:a=1[out]"
    subprocess.run(
        [*FFMPEG, *inputs,
         "-filter_complex", chain, "-map", "[out]", "-ar", "48000", "-ac", "1", str(out)],
        check=True, capture_output=True,
    )
    return out
