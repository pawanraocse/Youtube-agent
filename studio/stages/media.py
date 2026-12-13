"""B5 to B10: voice, picture, post and verticals — the stages that make media.

Each takes the episode `Context` and returns the path of its principal artefact.
"""

from __future__ import annotations

import functools
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from studio.checks import CODE_OR_SUPPLIED, check_durations
from studio.checks.text_gate import best_take
from studio.core.cas import hash_inputs, sha256_file
from studio.core.config import ROOT as ROOT_DIR
from studio.core.config import PlatformSpec
from studio.core.context import Context
from studio.core.likeness import (PLATE_PROMPT, plate_path, portrait_path, record_style, reference_prompt,
                                   signed_names)
from studio.core.likeness import status as likeness_status
from studio.providers import MUSIC_LIBRARY
from studio.providers.music import LibraryMusic
from studio.render.ambience import scene_track
from studio.render.assemble import (concat_with_silence, concat_with_transitions, match_levels, mix_audio,
                                    mux, probe)
from studio.render.captions import caption_band_top
from studio.render.sfx import layer, sfx_track
from studio.render.shotplan import DRAWN_IN_CODE, compose, on_screen, plan_shots
from studio.render.verticals import cut_vertical


def b5_voice(ctx: Context) -> Path:
    """Narration first. Picture is cut to it, never the reverse.

    Each chunk is spoken in its speaker's registered voice (the narrator's when no
    speaker is set), after T-8 turns written forms into spoken ones. Chunks are
    level-matched before the concat (REQ-015), and the measured speaking rate is
    reported against the band as advice to LOCK 1 (REQ-020).
    """
    from studio.text.normalise import to_spoken
    chunks = ctx.read_json("script.json")
    cast = {c["id"]: c for c in ctx.register_cast()}
    host = next((c for c in cast.values() if c["role"] == "host"), None)
    narrator = (host or {}).get("voice_id") or ctx.fmt.providers.get("narrator_voice", "am_michael")
    tts, align = ctx.providers["tts"], ctx.providers["align"]
    wavs, takes, voices, revoiced = [], [], set(), []
    for i, c in enumerate(chunks):
        voice = cast.get(c.get("speaker") or "", {}).get("voice_id") or narrator
        lang = ctx.fmt.providers.get("lang", "en")
        voices.add(voice)
        spoken = to_spoken(c["text"], lang=lang)
        # REQ-017: keyed by everything that changes the sound, so an unchanged chunk
        # is never synthesised again — after a script edit only the edited lines are.
        wav = _voice_path(ctx, tts, spoken, voice, lang, getattr(tts, "speed", 1.0))
        wav = wav if wav.exists() else tts.speak(spoken, wav, voice=voice, lang=lang)
        wav, speed = _paced(ctx, tts, spoken, voice, lang, wav)
        wav, words, wer, tried = _retaken(ctx, tts, align, spoken, c["text"], voice, lang, wav, speed)
        if len(tried) > 1:
            revoiced.append({"chunk": i, "wer": tried})
        wavs.append(wav)
        takes.append((words, wer))
    wavs = match_levels(wavs, target_lufs=-20.0)
    parts, cursor_ms, timeline = [], 0, []
    for c, wav, pause_ms in zip(chunks, wavs, _pauses(chunks, ctx.fmt.providers)):
        dur_ms = int(float(probe(wav)["format"]["duration"]) * 1000)
        timeline.append({"beat_id": c["beat_id"], "start_ms": cursor_ms, "end_ms": cursor_ms + dur_ms,
                         "text": c["text"], "speaker": c.get("speaker")})
        cursor_ms += dur_ms + pause_ms
        parts.append((wav, pause_ms))
    vo = concat_with_silence(parts, ctx.path("vo_en.wav"))
    ctx.write_json("vo_timeline.json", timeline)
    # Aligned per chunk, then offset by the chunk's exact start. One pass over the
    # whole voice-over let proportional re-timing drift by seconds across a minute,
    # which put the authored pauses mid-sentence and split captions there ("He
    # caught ‖ him", seen in the first film). Per chunk, drift is bounded by one
    # sentence and every gap between chunks is exact.
    alignment, wers = [], []
    for (words, wer), t in zip(takes, timeline):
        off = t["start_ms"] / 1000
        wers.append(wer)
        alignment += [{**w, "start": round(w["start"] + off, 3), "end": round(w["end"] + off, 3)}
                      for w in words]
    ctx.write_json("alignment.json", alignment)
    ctx.write_json("voice_report.json", {
        "voices": sorted(voices), "wer": wers, "revoiced": revoiced,
        "advisory": [str(f) for f in check_durations(alignment, timeline)]})
    return vo


PACE_MAX, PACE_TARGET, SLOWEST = 185.0, 170.0, 0.7


def _paced(ctx: Context, tts, spoken: str, voice: str, lang: str, wav: Path) -> tuple[Path, float | None]:
    """REQ-020: a line over the pace band is voiced again, slower in proportion. One speed for
    the whole voice left short lines at 224-237 wpm while long ones sat in the band (real run,
    2026-11-19). A provider with no speed control is left as it is. Returns the take and the
    speed it was spoken at (None without speed control)."""
    base, words = getattr(tts, "speed", None), len(spoken.split())
    if base is None or words < 4:
        return wav, base
    wpm = words / (float(probe(wav)["format"]["duration"]) / 60)
    # The band is set at speed 1.0 and scales with the format's chosen speed; a fixed band
    # would slow every line of a faster voice straight back down.
    if wpm <= PACE_MAX * base:
        return wav, base
    speed = round(max(SLOWEST, base * PACE_TARGET * base / wpm), 3)
    return _take(ctx, tts, spoken, voice, lang, speed), speed


def _still_style(host_style: str | None, cutaway_style: str | None, board: dict, shot: dict,
                 cast: dict[str, dict] | None = None) -> str:
    """A still with a character on screen takes the channel's `host_style`, and every other still its
    `cutaway_style`; either one unset falls back to the episode's style. EP02's painted episode style
    made the host read as AI, and then the painted cutaways beside a photographed host did the same
    (operator and B7E, 2026-11-28). A recurring prop is not a character: a shot of it alone is a cutaway."""
    people = on_screen(shot, cast) if cast is not None else shot.get("character_ids")
    own = host_style if people else cutaway_style
    return own or board.get("style", "")


def _pauses(chunks: list[dict], providers: dict) -> list[int]:
    """Each chunk's authored pause, capped by the format. `pause_cap_ms` caps a pause inside a
    beat and `beat_pause_cap_ms` the pause after a beat's last chunk. The operator found the
    authored pauses (up to 1200 ms, 21% of EP02's runtime) made the host sound slow (2026-11-28).
    A format without the caps keeps every pause as written."""
    inner, beat = providers.get("pause_cap_ms"), providers.get("beat_pause_cap_ms")
    out = []
    for i, c in enumerate(chunks):
        last = i == len(chunks) - 1 or chunks[i + 1]["beat_id"] != c["beat_id"]
        cap = beat if last else inner
        out.append(c["pause_ms"] if cap is None else min(c["pause_ms"], int(cap)))
    return out


def _voice_path(ctx: Context, tts, spoken: str, voice: str, lang: str, speed: float) -> Path:
    """A take's file, keyed by everything that changes its sound. A provider's `take_tag` adds
    what it changed about speaking this one line, so only the lines it affects are voiced again."""
    tag = tts.take_tag(spoken, voice) if hasattr(tts, "take_tag") else ()
    return ctx.path("vo", f"{hash_inputs(spoken, voice, lang, ctx.fmt.providers.get('tts', ''), speed, *tag)[:16]}.wav")


def _take(ctx: Context, tts, spoken: str, voice: str, lang: str, speed: float) -> Path:
    out = _voice_path(ctx, tts, spoken, voice, lang, speed)
    return out if out.exists() else tts.speak(spoken, out, voice=voice, lang=lang, speed=speed)


#: Each retake is spoken this much slower than the take before it was paced at.
RETAKE_SLOWER = (0.94, 0.88)


def _retaken(ctx: Context, tts, align, spoken: str, text: str, voice: str, lang: str, wav: Path,
             speed: float | None) -> tuple[Path, list[dict], float | None, list[float | None]]:
    """A line heard more than WER_LIMIT away from its script is voiced again (Task 10;
    09-LANDSCAPE.md item 14). Kokoro is deterministic, so a retake at the same speed is the
    same take; speaking a little slower is the free variation. Retakes stop at the first one
    that passes, and the take heard closest to the script is kept, so a retake that is worse
    never replaces a better one. An aligner that does not transcribe (WER None) and a TTS
    without speed control are left as they are. Returns (take, its word timings, its WER,
    every WER measured in order)."""
    from studio.checks.quality import WER_LIMIT
    words = align.align(wav, text)
    tried = [getattr(align, "last_wer", None)]
    best = (tried[0], wav, words)
    if tried[0] is None or tried[0] <= WER_LIMIT or speed is None:
        return wav, words, tried[0], tried
    for factor in RETAKE_SLOWER:
        slower = round(max(SLOWEST, speed * factor), 3)
        if slower >= speed:
            break
        retake = _take(ctx, tts, spoken, voice, lang, slower)
        retake_words = align.align(retake, text)
        wer = getattr(align, "last_wer", None)
        tried.append(wer)
        if wer is not None and wer < best[0]:
            best = (wer, retake, retake_words)
        if wer is not None and wer <= WER_LIMIT:
            break
    return best[1], best[2], best[0], tried


def _ensure_references(ctx: Context, style: str, cast: list[dict]) -> dict[str, Path]:
    """One reference portrait per character, generated once and reused by every shot
    that character appears in. This is the face lock: shots are conditioned on the
    portrait, not re-imagined from prose (TODO H2). A recurring prop gets the same lock
    from an object reference drawn from its canon (EP01's tank: five shapes in five shots)."""
    image = ctx.providers["image"]
    refs = {}
    for c in cast:
        out = portrait_path(ctx.root.parent.parent / "characters" / c["id"], c, style)
        if not out.exists():
            # Same version, same person: a portrait redrawn without a version bump (the canon's
            # wording or the prompt changed) is drawn from the signed one, so the face carries over.
            signed = [out.parent / n for n in sorted(signed_names(out.parent, c.get("version", 1)))
                      if (out.parent / n).exists()]
            image.generate(reference_prompt(style, c), out, width=1024, height=1024,
                           reference=signed[:1] or None)
            record_style(out, style)
        refs[c["id"]] = out
    return refs


def _plates(image, refs: dict[str, Path]) -> dict[str, Path]:
    """Each portrait with its background painted out, drawn once from the portrait itself."""
    plates = {}
    for cid, ref in refs.items():
        plate = plate_path(ref)
        if not plate.exists():
            image.generate(PLATE_PROMPT, plate, width=1280, height=720, reference=[ref])
        plates[cid] = plate
    return plates


def _conditioning(image, every: dict[str, Path], cast: dict[str, dict]) -> tuple[dict[str, Path], dict[str, Path]]:
    """(faces, what stills are conditioned on). A prop has no face: no sign-off, no lip-sync, no
    identity score, and its reference is already on a plain ground, so shots are conditioned on
    it directly rather than on a plate."""
    faces = {cid: ref for cid, ref in every.items() if cast[cid]["role"] != "prop"}
    return faces, {**_plates(image, faces), **{cid: ref for cid, ref in every.items() if cid not in faces}}


def _lipsync(ctx: Context, shots: list[dict], rendered: list[tuple[int, Path]],
             refs: dict[str, Path]) -> list[tuple[int, Path]]:
    """H-2: re-draw the mouth of every presenter shot to its slice of the voice-over, one
    at a time (the lip-sync model takes the GPU), and record what was measured: the
    sync confidence, and the face against the host's reference portrait (H-3)."""
    by_idx = {s["idx"]: s for s in shots}
    presenters = [i for i, _ in rendered if by_idx[i]["motion"] == "presenter"]
    if not presenters:
        return rendered
    from studio.providers.lipsync import cut_audio
    lips, ident = ctx.providers.get("lipsync"), ctx.providers.get("identity")
    if lips is None:
        raise RuntimeError(f"{len(presenters)} presenter shot(s) but the format names no lip-sync model "
                           "— set providers.lipsync (formats/presenter.yaml uses musetalk)")
    synced, sync_log, id_log = dict(rendered), [], []
    for i in presenters:
        s, clip = by_idx[i], synced[i]
        out = clip.with_name(f"{clip.stem}.{getattr(lips, 'VERSION', 'lips')}.lips.mp4")
        audio = cut_audio(ctx.path("vo_en.wav"), ctx.path("lips", f"{i:03d}.wav"),
                          start_ms=s["start_ms"], end_ms=s["end_ms"])
        measure = lips.sync(clip, audio, out)
        sync_log.append({"idx": i, **measure})
        host = next((c for c in s["character_ids"] if c in refs), None) if refs else None
        id_log.append({"idx": i, "similarity": ident.similarity(out, refs.get(host) if host else None)
                       if ident else None})
        synced[i] = out
    ctx.write_json("lipsync.json", sync_log)
    ctx.write_json("identity.json", id_log)
    return sorted(synced.items())


def _present(ctx: Context, shots: list[dict], stills: dict[str, Path], refs: dict[str, Path],
             frame_ms, gate=None, gated: list[dict] | None = None) -> list[tuple[int, Path]]:
    """Task 6: every presenter shot rendered by the talking-head model its framing routes to
    (the channel's `renderers/<name>.yaml`), one at a time, finished to the master's clip spec
    and scored. Writes the lipsync.json and identity.json LOCK 3 reads, and presenter.json: per
    clip the renderer, config sha256, seed, wall time, memory peaks, post steps and any fallback.
    With a text `gate`, a clip the model wrote subtitles into (it does, unasked, under Hindi
    speech) is rendered again from the next seeds while text remains (`checks/text_gate.best_take`);
    a clean clip is scored once and kept with its seed and key."""
    from studio.checks.quality import mark_unmeasurable
    from studio.providers.lipsync import cut_audio
    from studio.providers.presenter import shot_seed, start_still
    pres, ident = ctx.providers["presenter"], ctx.providers.get("identity")
    done, records, sync_log, id_log = [], [], [], []
    for s in [s for s in shots if s["motion"] == "presenter"]:
        i, host = s["idx"], next((c for c in s["character_ids"] if c in refs), None)
        # presenter-v3: a config may start each framing from its own approved still beside the host's portrait
        still =start_still(getattr(pres, "cfg", None), s["framing"], refs.get(host)) or stills[s["still_key"]]
        audio = cut_audio(ctx.path("vo_en.wav"), ctx.path("lips", f"{i:03d}.wav"),
                          start_ms=s["start_ms"], end_ms=s["end_ms"])
        base = s.get("take", 0)             # best-of-N: another seed for the same shot; 0 is the original
        still_id, audio_sha = (still.name if still.parent.name == "stills" else sha256_file(still)), sha256_file(audio)
        seeds = lambda t: shot_seed(pres.cfg.seed_salt, ctx.episode_id, s["start_ms"], s["end_ms"], base + t)
        # Content-addressed like every clip, and keyed by the config's sha256 through VERSION.
        path_for = lambda t: ctx.path("clips", hash_inputs(still_id, audio_sha, frame_ms(s), s["framing"], s["camera"],
                                                          s["prompt"], pres.VERSION, seeds(t))[:16] + ".mp4")
        made: dict[str, dict] = {}

        def make(t: int, out: Path) -> None:
            made[out.name] = pres.render(still=still, audio=audio, out=out, duration_ms=frame_ms(s),
                                         framing=s["framing"], camera=s["camera"], seed=seeds(t), prompt=s["prompt"],
                                         reference=refs.get(host))
        shown = None                        # a reframed copy that replaces the rendered clip on screen
        if gate is not None:
            from studio.checks.text_gate import best_take
            from studio.render.presenter_post import reframe_above
            clip, tried = best_take(path_for, make, gate, retakes=PRESENTER_RETAKES)
            take = base + next(t["take"] for t in tried if t["file"] == clip.name)
            boxes = gate(clip)["boxes"]
            low = [b for b in boxes if b[1] >= _height(clip) / 2]     # subtitles; a box higher up is not
            if boxes and len(low) == len(boxes):
                top = min(b[1] for b in low)
                fixed = clip.with_name(f"{hash_inputs(clip.stem, 'reframe', top)[:16]}.mp4")
                if fixed.exists() or reframe_above(clip, fixed, text_top=top):
                    verdict = gate(fixed)
                    tried.append({"take": "reframe", "file": fixed.name, "boxes": len(verdict["boxes"]),
                                  "area": verdict["area"]})
                    shown = None if verdict["boxes"] else fixed
            _gate_record(gated if gated is not None else [], "presenter", [i], tried)
        else:
            clip, take = path_for(0), base
        if clip.name not in made:          # a clip already on disk: its record is beside it
            make(take - base, clip)
        rec = made[clip.name]
        records.append({"idx": i, "clip": (shown or clip).name, **rec, **({"take": take} if take else {}),
                        **({"reframed_from": clip.name} if shown else {})})
        clip = shown or clip
        sync_log.append({"idx": i, **rec["lipsync"]})
        id_log.append({"idx": i, "similarity": ident.similarity(clip, refs.get(host)) if ident else None})
        done.append((i, clip))
    ctx.write_json("presenter.json", records)
    ctx.write_json("lipsync.json", mark_unmeasurable(sync_log, shots))
    ctx.write_json("identity.json", id_log)
    return done


#: Seeds tried after a presenter clip's first when it shows text. 0: each costs ~16 min of GPU and
#: none of 6 came out clean (E01-hi); a reframe above the band (`presenter_post.reframe_above`) does.
PRESENTER_RETAKES = 0


def _height(clip: Path) -> int:
    from studio.render.assemble import probe
    return next(s for s in probe(clip)["streams"] if s.get("codec_type") == "video")["height"]


def _text_gate(ctx: Context, generated: bool = False):
    """The text gate's scorer, or None: real renders only, unless the channel turns it off.
    A mock still is a coloured grid and the detector is not installed for the mock walk.
    `generated`: the stricter scorer for a hero (Wan) clip, which invents pixels the still never had."""
    if not (ctx.policy.text_gate and ctx.providers.get("_real")):
        return None
    from studio.checks.text_gate import measure
    return functools.partial(measure, generated=True) if generated else measure


def _gate_record(gated: list[dict], kind: str, shots: list[int], tried: list[dict]) -> None:
    """Every gated picture that had text in any take, for text_gate.json and LOCK 2."""
    if tried[0]["boxes"]:
        gated.append({"kind": kind, "shots": shots, "tried": tried,
                      "kept": min(tried, key=lambda t: t["area"])["file"],
                      "clean": any(not t["boxes"] for t in tried)})


def _stills(ctx: Context, shots: list[dict], board: dict, cast: dict, plates: dict[str, Path], image,
            gate, gated: list[dict], redraw: dict | None = None, master: str = "youtube-long") -> dict[str, Path]:
    """One still per storyboard entry, content-addressed by prompt and references. With a `gate`,
    a cutaway still (no presenter on screen) is scored for lettering and drawn again from another
    seed while text remains (`checks/text_gate.best_take`). Take 0 keeps the original key and seed,
    so a clean cached still is scored once and kept; only one with text is ever drawn again.
    `redraw`, when given, receives each gated still's (path_for, make, kept take), so B6 can draw
    it again when its camera move enlarges lettering the full still hid."""
    stills: dict[str, Path] = {}
    frame = PlatformSpec.load(master)
    # A landscape still keeps its original key; any other frame size is part of the key.
    size = [] if (frame.width, frame.height) == (1920, 1080) else [f"{frame.width}x{frame.height}"]
    for s in shots:
        key = s["still_key"]
        if key in stills or s["motion"] in DRAWN_IN_CODE:   # drawn, not imagined
            continue
        if s["motion"] == "asset":
            stills[key] = ROOT_DIR / s["asset"]
            continue
        prompt = compose(_still_style(ctx.policy.host_style, ctx.policy.cutaway_style, board, s, cast), s, cast)
        ref = [plates[c] for c in s["character_ids"] if c in plates]

        def path_for(take: int, prompt=prompt, ref=ref) -> Path:     # bound now: redraw calls it later
            sha = hash_inputs(prompt, *[str(r) for r in ref], *size, *([take] if take else []))[:16]
            return ctx.path("stills", f"{sha}.png")

        def make(take: int, out: Path, prompt=prompt, ref=ref, motion_prompt=s["prompt"]) -> None:
            image.generate(prompt, out, width=frame.width, height=frame.height, reference=ref or None,
                           **({"take": take} if take else {}))
            out.with_suffix(".motion.txt").write_text(motion_prompt, encoding="utf-8")

        if gate is not None and s["motion"] != "presenter":
            out, tried = best_take(path_for, make, gate)
            _gate_record(gated, "still", [x["idx"] for x in shots if x["still_key"] == key], tried)
            if redraw is not None:
                redraw[key] = (path_for, make, next(t["take"] for t in tried if t["file"] == out.name))
        else:
            out = path_for(0)
            if not out.exists():
                make(0, out)
        out.with_suffix(".motion.txt").write_text(s["prompt"], encoding="utf-8")
        stills[key] = out
    return stills


def _gate_camera(rendered: list[tuple[int, Path]], shots: list[dict], motion: dict[int, str], redraw: dict,
                 clip_for, gate, gated: list[dict], animate) -> list[tuple[int, Path]]:
    """A camera move shows its still enlarged (a push-in ends 14% closer, at 1080p), and lettering
    too small to score on the still can be plain in the clip (EP02 shot 63, B7E 2026-11-29). So
    every camera cutaway's frames are scored too, and the remedy is the still's next take, since
    all its text comes from the still. Take 0 is the clip as rendered, so a clean cached clip is
    scored once and kept. Run after the pool, one at a time: a retake draws on the GPU."""
    by_idx = {s["idx"]: s for s in shots}
    out = []
    for i, clip in rendered:
        s = by_idx[i]
        if s["still_key"] not in redraw or s["motion"] == "presenter" or motion[i].startswith("aivideo:"):
            out.append((i, clip))
            continue
        path_for, make, start = redraw[s["still_key"]]

        def make_clip(take: int, dest: Path, s=s, path_for=path_for, make=make, start=start) -> None:
            still = path_for(start + take)
            if not still.exists():
                make(start + take, still)
            animate(s, still, dest)

        kept, tried = best_take(lambda take, s=s, path_for=path_for, start=start: clip_for(s, path_for(start + take)),
                                make_clip, gate)
        _gate_record(gated, "clip", [i], tried)
        out.append((i, kept))
    return out


def b6_shots(ctx: Context) -> Path:
    """Shot durations fall out of the narration rather than being guessed. Stills
    are content-addressed by their prompt and references, so a crashed render
    resumes at the first missing still instead of starting again."""
    timeline = ctx.read_json("vo_timeline.json")
    board = ctx.read_json("storyboard.json", {"style": "", "shots": []})
    cast_list = ctx.register_cast()
    cast = {c["id"]: c for c in cast_list}
    words = ctx.read_json("alignment.json", None)
    shots = plan_shots(ctx.fmt.mean_shot_seconds_max, timeline, board, words)
    ctx.write_json("shots.json", shots)

    image, video = ctx.providers["image"], ctx.providers["video"]
    every = _ensure_references(ctx, board.get("style", ""), [c for c in cast_list
                               if any(c["id"] in s["character_ids"] for s in shots)]) if ctx.providers.get("_real") else {}
    refs, plates = _conditioning(image, every, cast)
    ctx.write_json("likeness.json", likeness_status(refs))     # read by compliance at B9C

    # Pass 1: stills (GPU image model resident). One per storyboard entry.
    gate, hero_gate = _text_gate(ctx), _text_gate(ctx, generated=True)
    gated: list[dict] = []
    redraw: dict[str, tuple] = {}
    stills = _stills(ctx, shots, board, cast, plates, image, gate, gated, redraw, master=ctx.fmt.master)

    # Pass 2: motion. Camera moves are CPU subprocesses and run in parallel; hero
    # clips take the GPU lock inside their provider and so run one at a time.
    # A presenter shot's base clip is an ordinary camera move; its mouth is re-drawn after.
    motion = {s["idx"]: f"{ {'asset': 'flat', 'presenter': 'kenburns'}.get(s['motion'], s['motion'])}:{s['camera']}"
              for s in shots}
    plat = PlatformSpec.load(ctx.fmt.master)
    renderer = f"{ctx.fmt.providers.get('video', '')}/{getattr(video, 'VERSION', '')}" if ctx.providers.get("_real") else "mock"

    def frame_ms(s: dict) -> int:
        # Whole frames between the shot's absolute edges, so per-clip rounding never
        # accumulates: after 150 shots the cuts are still on the voice's timeline.
        return round((round(s["end_ms"] * 30 / 1000) - round(s["start_ms"] * 30 / 1000)) * 1000 / 30)

    def clip_path(s: dict) -> Path:
        # Content-addressed like the stills: a re-planned storyboard renumbers shots,
        # and a clip keyed by its index would be reused with the wrong picture.
        # The renderer is part of the key too: a clip made by the mock, or by an older
        # camera, must not stand in for one the current renderer would make.
        if s["motion"] == "chart":
            ident = json.dumps(s["chart"], sort_keys=True)
            from studio.render.charts import VERSION as chart_version
            return ctx.path("clips", f"{hash_inputs(ident, 'chart', chart_version, frame_ms(s), plat.width, plat.height, json.dumps(plat.caption_safe_area, sort_keys=True), round(caption_band_top(plat.width, plat.height, plat.caption_safe_area)))[:16]}.mp4")
        if s["motion"] == "drawn":
            # The page's bytes are in the key, so an edited page is drawn again.
            # So are the bytes of every screen it loads, so a re-captured screen is drawn again.
            from studio.render.drawn import VERSION as drawn_version
            from studio.render.drawn import inputs_digest
            page = ROOT_DIR / s["drawn"]["page"]
            loads = inputs_digest(page, s["drawn"].get("inputs") or [])
            return ctx.path("clips", f"{hash_inputs(sha256_file(page), json.dumps(s['drawn'].get('params', {}), sort_keys=True), 'drawn', drawn_version, frame_ms(s), plat.width, plat.height, *loads)[:16]}.mp4")
        return clip_for(s, stills[s["still_key"]])

    def clip_for(s: dict, still: Path) -> Path:
        ident = still.name if still.parent.name == "stills" else sha256_file(still)
        return ctx.path("clips", f"{hash_inputs(ident, motion[s['idx']], frame_ms(s), renderer)[:16]}.mp4")

    # Task 6: a channel whose channel.yaml names `presenter_render` has a `presenter` provider,
    # and its presenter shots skip the camera pass for a talking-head model (`_present`).
    # Without one, everything below is the original path.
    presenter = ctx.providers.get("presenter")
    camera_shots = [s for s in shots if not (presenter is not None and s["motion"] == "presenter")]

    prepare = getattr(video, "prepare", None)
    if prepare is not None:
        prepare([(stills[s["still_key"]], motion[s["idx"]]) for s in camera_shots
                 if s["motion"] not in DRAWN_IN_CODE and not clip_path(s).exists()])

    def render(s: dict) -> tuple[int, Path]:
        clip = clip_path(s)
        if not clip.exists() and s["motion"] == "chart":
            # REQ-023: the cited numbers, plotted — never an image model's idea of a chart.
            from studio.core.schemas import ChartSpec
            from studio.render.charts import render_chart
            render_chart(ChartSpec.model_validate(s["chart"]), clip, duration_ms=frame_ms(s),
                         width=plat.width, height=plat.height, safe_area=plat.caption_safe_area)
        elif not clip.exists() and s["motion"] == "drawn":
            # Task 10: a cutaway drawn in code, captured by headless Chrome on the CPU.
            from studio.render.drawn import render_drawn
            render_drawn(ROOT_DIR / s["drawn"]["page"], clip, duration_ms=frame_ms(s),
                         params=s["drawn"].get("params"), width=plat.width, height=plat.height)
        elif gate is not None and motion[s["idx"]].startswith("aivideo:") and getattr(video, "hero", None):
            # Only Wan invents new pixels; a camera move shows the (already gated) still and no more.
            base = clip         # take 0 keeps the clip's original key; a retake's key adds the take
            clip, tried = best_take(
                lambda take: base if not take else base.with_name(f"{hash_inputs(base.stem, take)[:16]}.mp4"),
                lambda take, out: video.animate(stills[s["still_key"]], out, duration_ms=frame_ms(s),
                                                motion=motion[s["idx"]], **({"take": take} if take else {})),
                hero_gate)
            _gate_record(gated, "clip", [s["idx"]], tried)
        elif not clip.exists():
            video.animate(stills[s["still_key"]], clip, duration_ms=frame_ms(s),
                          motion=motion[s["idx"]])
        return s["idx"], clip

    with ThreadPoolExecutor(max_workers=min(6, os.cpu_count() or 4)) as pool:
        rendered = sorted(pool.map(render, camera_shots))
    if gate is not None:
        rendered = _gate_camera(rendered, camera_shots, motion, redraw, clip_for, gate, gated,
                                lambda s, still, out: video.animate(still, out, duration_ms=frame_ms(s),
                                                                    motion=motion[s["idx"]]))
    rendered = (sorted(rendered + _present(ctx, shots, stills, refs, frame_ms, gate, gated)) if presenter is not None
                else _lipsync(ctx, shots, rendered, refs))
    if gate is not None:
        ctx.write_json("text_gate.json", sorted(gated, key=lambda r: (r["kind"], r["shots"])))
    # V-1: all-cut picture stays a stream copy; a dissolve or dip re-encodes, centred on its cut.
    # V-4: a channel's grade.cube grades every shot except charts and product screens,
    # whose colours carry data or must match the real product.
    # The LUT is not in the step hash: after changing it, `studio redo --from B6`.
    by_idx = {s["idx"]: s for s in shots}
    lut = ctx.root.parent.parent / "grade.cube"
    return concat_with_transitions([c for _, c in rendered],
                                   [by_idx[i].get("transition", "cut") for i, _ in rendered],
                                   ctx.path("picture.mp4"), lut=lut if lut.is_file() else None,
                                   graded=[by_idx[i]["motion"] not in CODE_OR_SUPPLIED for i, _ in rendered])


def b8_post(ctx: Context) -> Path:
    """Captions burned on picture, music scored to length, the mix, the master and
    the disclosure record. `master_clean.mp4` keeps the uncaptioned picture for the
    verticals, which carry captions in their own geometry."""
    from studio.render.captions import burn_captions
    spec = PlatformSpec.load(ctx.fmt.master)
    vo = ctx.path("vo_en.wav")
    duration_ms = int(float(probe(vo)["format"]["duration"]) * 1000)
    # A channel's end card follows the story: the voice is held silent under it and the
    # music runs on to the end, so the mix and the picture stay the same length.
    card = ctx.policy.end_card
    card_ms = round(card["seconds"] * 1000) if card else 0
    if card:
        vo = concat_with_silence([(vo, card_ms)], ctx.path("vo_card.wav"))
    board = ctx.read_json("storyboard.json", {})
    # A-3: a track the storyboard pins (the operator's choice at LOCK 2) comes from the
    # library whatever the format's default; otherwise the format's provider picks by mood.
    pinned = board.get("music")
    music = LibraryMusic(MUSIC_LIBRARY) if pinned else ctx.providers["music"]
    track = music.score(board.get("music_mood", "calm"), duration_ms + card_ms, ctx.path("music_bed.wav"),
                        track=pinned, key=ctx.episode_id)
    ctx.write_json("music.json", track)
    shots = ctx.read_json("shots.json")
    amb = scene_track(shots, ctx.path("ambience.wav"))
    if board.get("sfx"):  # A-4: opt-in per storyboard
        amb = layer(amb, sfx_track(shots, duration_ms, ctx.path("sfx.wav"), key=ctx.episode_id),
                    ctx.path("beds.wav"))
    mixed = mix_audio(vo, Path(track["file"]) if track else None, ctx.path("mix.wav"),
                      room_tone_db=-60.0 if ctx.providers.get("_real") else None, ambience=amb)
    mux(ctx.path("picture.mp4"), mixed, ctx.path("master_clean.mp4"))
    captioned, cues = burn_captions(ctx.path("picture.mp4"), ctx.read_json("alignment.json"),
                                    ctx.path("picture_captioned.mp4"), spec=spec,
                                    style=ctx.fmt.caption_style)
    ctx.write_json("captions.json", cues)
    if card:
        from studio.render.endcard import render_end_card
        note = " ".join(ctx.pack.sensitivity.get("disclaimers", [])) or None
        tail = render_end_card(ctx.path("picture.mp4"), ctx.path("end_card.mp4"), title=card["title"],
                               url=card["url"], note=note, seconds=card["seconds"])
        captioned = concat_with_transitions([captioned, tail], ["cut", "dip_black"],
                                            ctx.path("picture_card.mp4"))
    _write_disclosure(ctx)
    return mux(captioned, mixed, ctx.path("master.mp4"))


def _write_disclosure(ctx: Context) -> Path:
    """REQ-036. Written from what actually ran, not from what an agent says ran."""
    real = bool(ctx.providers.get("_real"))
    want = ctx.fmt.providers
    voice_report = ctx.read_json("voice_report.json", {})
    models = ([want.get("image"), want.get("video"), want.get("hero_video"), want.get("tts")]
              if real else ["mock"])
    # The talking-head models that rendered presenter shots (Task 6), from their records.
    if ctx.providers.get("presenter") is not None:
        models += sorted({r["model"] for r in ctx.read_json("presenter.json", []) if not r.get("fallback")})
    return ctx.write_json("disclosure.json", {
        "ai_generated": True,
        "models": [m for m in models if m],
        "voices": [f"{want.get('tts', 'mock') if real else 'mock'}:{v}" for v in voice_report.get("voices", ["mock"])],
        # Every platform the channel posts to: each carries the AI label at B11 (YouTube's
        # synthetic-media flag, TikTok's is_aigc, the caption notice everywhere).
        "platform_flags": {pl: True for pl in ctx.policy.platforms},
    })


def b10_multiply(ctx: Context) -> Path:
    """Six to eight verticals from moments that were designed to stand alone, cut
    from the uncaptioned master and captioned in vertical geometry."""
    from studio.render.captions import burn_captions
    spec = PlatformSpec.load("vertical")
    if ctx.fmt.master == spec.name:
        # A vertical master is already the short: it posts whole, captions and all, to every
        # vertical platform, under the lead title rather than a cut's first line.
        title = ctx.read_json("packaging.json", {}).get("titles", [""])[0]
        hook = _hook(title or ctx.read_json("vo_timeline.json")[0]["text"])
        return ctx.write_json("verticals.json", [{"file": str(ctx.path("master.mp4")), "beat_id": "master",
                                                  "hooks": {t: hook for t in spec.targets}}])
    beats = {b["id"]: b for b in ctx.read_json("beats.json")}
    timeline = ctx.read_json("vo_timeline.json")
    words = ctx.read_json("alignment.json", [])
    source = ctx.path("master_clean.mp4") if (ctx.root / "master_clean.mp4").exists() else ctx.path("master.mp4")
    made = []
    for i, seg in enumerate(_clip_spans(timeline, beats, spec.max_seconds * 1000)[:8]):
        end = seg["end_ms"]
        raw = cut_vertical(source, ctx.path("verticals", f"v{i:02d}.raw.mp4"),
                           start_ms=seg["start_ms"], end_ms=end, width=spec.width, height=spec.height)
        t0, t1 = seg["start_ms"] / 1000, end / 1000
        local = [{"word": w["word"], "start": round(w["start"] - t0, 3), "end": round(w["end"] - t0, 3)}
                 for w in words if t0 <= w["start"] < t1]
        out, _ = burn_captions(raw, local, ctx.path("verticals", f"v{i:02d}.mp4"), spec=spec)
        raw.unlink(missing_ok=True)
        made.append({"file": str(out), "beat_id": seg["beat_id"],
                     "hooks": {t: _hook(seg["text"]) for t in spec.targets}})
    return ctx.write_json("verticals.json", made)


def _clip_spans(timeline: list[dict], beats: dict[str, dict], max_ms: int) -> list[dict]:
    """One span per run of a clippable beat's chunks: the beat is the moment designed to
    stand alone, a chunk is one sentence of it. A run longer than the cap ends on the last
    chunk that fits, so it closes on a sentence; a single chunk over the cap is cut at it."""
    spans: list[dict] = []
    prev = None
    for t in timeline:
        if not beats[t["beat_id"]]["clippable"]:
            prev = None
            continue
        if prev is not None and prev["beat_id"] == t["beat_id"]:
            if t["end_ms"] - prev["start_ms"] <= max_ms:
                prev["end_ms"] = t["end_ms"]
            continue
        prev = {"beat_id": t["beat_id"], "start_ms": t["start_ms"], "text": t["text"],
                "end_ms": min(t["end_ms"], t["start_ms"] + max_ms)}
        spans.append(prev)
    return spans


def _hook(text: str, limit: int = 100) -> str:
    """A vertical's own words: the line it opens on, cut at a word. It is the title and
    caption wherever the publisher wrote none, so it is never a stub or a label."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[:limit - 1].rsplit(" ", 1)[0].rstrip(",;:-") + "…"
