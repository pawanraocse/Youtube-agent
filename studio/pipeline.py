"""The stage runner.

Reads its stage list from the format, not from code, so a listicle that skips
casting and a music video that composes before picture are both config changes.
Every stage goes through `Store.step`, which is what makes a crashed run resumable
rather than expensive.
"""

from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from studio.checks import (Finding, check_captions, check_disclosure, check_durations, check_licences,
                           check_master, check_picture, check_script)
from studio.core.briefs import SPECS, records_step, script_sha
from studio.core.cas import AssetStore, hash_inputs, sha256_file
from studio.core.config import ROOT as ROOT_DIR
from studio.core.config import Format, Pack, PlatformSpec
from studio.core.errors import PipelineHalt
from studio.core.schemas import GATES, Stage
from studio.core.state import Store
from studio.render.ambience import scene_track
from studio.render.assemble import concat_clips, match_levels, mix_audio, mux, probe
from studio.render.shotplan import NO_TEXT, compose, plan_shots
from studio.render.verticals import cut_vertical


class GateBlocked(PipelineHalt):
    """A lock did not open. Either a check failed or no human has decided yet."""


class AwaitingAgent(PipelineHalt):
    """A judgement stage has no ingested artefact yet.

    Not a failure. The run has walked as far as determinism can take it and is
    waiting for a Claude Code agent to do the thinking and hand the result back
    through `studio ingest`.
    """

    def __init__(self, stage: Stage, agent: str, episode_id: str) -> None:
        self.stage, self.agent = stage, agent
        super().__init__(
            f"{stage.value} is owned by {agent} — run"
            f" `studio brief --episode {episode_id} --stage {stage.value} --json`"
        )


@dataclass
class Context:
    episode_id: str
    topic: str
    root: Path            # channels/<slug>/episodes/EPnn
    store: Store
    cas: AssetStore
    fmt: Format
    pack: Pack
    providers: dict
    auto_approve_as: str | None = None   # mock/dev only; never a real publish path
    text_mode: str = "mock"              # "agent" hands the text stages to subagents

    def path(self, *parts: str) -> Path:
        p = self.root.joinpath(*parts)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def write_json(self, name: str, data) -> Path:
        p = self.path(name)
        p.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return p

    def read_json(self, name: str):
        return json.loads(self.path(name).read_text())


# --------------------------------------------------------------------------
# Stages. Each returns the path of its principal artefact.
# --------------------------------------------------------------------------

def a1_validate(ctx: Context) -> Path:
    # Score by the same formula ingest applies in briefs._score_demand, so the mock
    # and the real path never disagree on what niche_score means.
    rpm, density, volume = 8.0, 0.4, 20000
    rpgh = rpm * volume / 1000 / max(ctx.fmt.gpu_budget_hours, 0.01)
    return ctx.write_json("demand.json", {
        "topic": ctx.topic, "rights_verdict": "clear",
        "projected_rpm": rpm, "competition_density": density, "demand_volume": volume,
        "revenue_per_gpu_hour": round(rpgh, 1),
        "niche_score": round(rpgh * (1 - density), 1),
        "angle": f"The part of {ctx.topic} nobody explains",
    })


def a2_research(ctx: Context) -> Path:
    n = int(ctx.pack.research.get("min_sources", 5))
    ctx.write_json("sources.json", [
        {"id": f"s{i}", "tier": ctx.pack.research["tiers"][i % len(ctx.pack.research["tiers"])],
         "title": f"Source {i} on {ctx.topic}", "url": f"https://example.invalid/{i}"}
        for i in range(n)
    ])
    p = ctx.path("research.md")
    p.write_text(f"# {ctx.topic}\n\nMock research body.\n", encoding="utf-8")
    return p


def a3_series(ctx: Context) -> Path:
    return ctx.write_json("series.json", {
        "topic": ctx.topic,
        "episodes": [{"number": i + 1, "promise": f"Episode {i + 1} promise",
                      "cliffhanger": f"Hook into {i + 2}"} for i in range(8)],
    })


def a4_look_cast(ctx: Context) -> Path:
    """A host is required by nearly every format — a consistent face in the
    thumbnail is among the strongest click-through levers a faceless channel has."""
    chars = []
    if ctx.fmt.host_required:
        chars.append({"id": "host-01", "name": "The Narrator", "role": "host",
                      "canon": {"look": "mid-30s, neutral studio lighting"},
                      "voice_id": "am_michael", "likeness_checked_at": "mock"})
    if ctx.fmt.cast_required:
        chars.append({"id": "cast-01", "name": "Lead", "role": "cast",
                      "canon": {"look": "period dress"}, "voice_id": "af_heart",
                      "likeness_checked_at": "mock"})
    path = ctx.write_json("cast.json", chars)
    _register_cast(ctx)
    return path


def _cast(ctx: Context) -> list[dict]:
    p = ctx.root / "cast.json"
    return json.loads(p.read_text()) if p.exists() else []


def _register_cast(ctx: Context) -> list[dict]:
    """cast.json is the artefact; the characters table is the registry the picture
    checks read. In agent mode A4 arrives through ingest, so the registry is filled
    here, from the artefact, by every stage that depends on it."""
    cast = _cast(ctx)
    for c in cast:
        ctx.store.upsert_character(c)
    return cast


def b1_package(ctx: Context) -> Path:
    """Written before the script. If the promise does not fit in eight words, the
    topic is not ready, and that is cheaper to learn here than after rendering."""
    return ctx.write_json("packaging.json", {
        "titles": [f"The truth about {ctx.topic}", f"Why {ctx.topic} still matters"],
        "thumbnail_concept": "Host, wide eyes, one bold number",
        "promise": f"What {ctx.topic} actually changed",
    })


def b2_beats(ctx: Context) -> Path:
    """Clippable moments are marked here, not hunted for after the master exists."""
    lo, hi = ctx.fmt.length_minutes
    total = (lo + hi) / 2 * 60
    plan = [("cold_open", 0.08, True), ("promise", 0.10, False),
            ("escalation", 0.30, True), ("escalation", 0.28, True),
            ("payoff", 0.16, True), ("loop", 0.08, False)]
    beats = [{"id": f"b{i}", "kind": k, "summary": f"{k} of {ctx.topic}",
              "target_seconds": round(total * frac, 1), "clippable": clip}
             for i, (k, frac, clip) in enumerate(plan)]
    return ctx.write_json("beats.json", beats)


def b3_script(ctx: Context) -> Path:
    """Chunked per sentence with an authored pause on each — Kokoro emits flat
    continuous speech, so breath is written, not hoped for."""
    beats = ctx.read_json("beats.json")
    sources = ctx.read_json("sources.json")
    chunks = []
    for bi, b in enumerate(beats):
        sentences = max(2, int(b["target_seconds"] / 12))
        for si in range(sentences):
            chunks.append({
                "beat_id": b["id"],
                "text": f"{b['summary']}, part {si + 1}. "
                        f"This is mock narration standing in for real prose.",
                "pause_ms": 700 if si == sentences - 1 else 320,
                "needs_citation": si == 0,
                "source_id": sources[bi % len(sources)]["id"],
            })
    return ctx.write_json("script.json", chunks)


def b4s_storyboard(ctx: Context) -> Path:
    """Mock shot plan: one shot per chunk, cycling camera moves. The real plan is
    the studio-director's (agent mode); this keeps the mock walk end to end."""
    script = ctx.read_json("script.json")
    cast = [c["id"] for c in _cast(ctx)]
    cams = ["push_in", "pan_right", "pull_out", "pan_left", "tilt_up", "drift"]
    shots = [{"chunk": i, "prompt": f"{c['text'][:70]}", "framing": "medium",
              "character_ids": [cast[0]] if (i == 0 and cast) else [],
              "camera": cams[i % len(cams)], "motion": "kenburns"} for i, c in enumerate(script)]
    src = ctx.read_json("sources.json")[0]["id"]
    if len(shots) > 2:      # one chart and one change of place, so the walk covers both paths
        shots[2].update(motion="chart", chart={"kind": "bar", "source_ids": [src], "source_label": f"Source: {src}",
                                                "labels": ["Before", "After"], "values": [3.0, 5.0],
                                                "title": "Mock figure"}, ambience="interior")
    return ctx.write_json("storyboard.json", {"style": "flat colour test card", "music_mood": "calm",
                                              "ambience": "wind", "shots": shots})


def b5_voice(ctx: Context) -> Path:
    """Narration first. Picture is cut to it, never the reverse.

    Each chunk is spoken in its speaker's registered voice (the narrator's when no
    speaker is set), after T-8 turns written forms into spoken ones. Chunks are
    level-matched before the concat (REQ-015), and the measured speaking rate is
    reported against the band as advice to LOCK 1 (REQ-020).
    """
    from studio.text.normalise import to_spoken
    chunks = ctx.read_json("script.json")
    cast = {c["id"]: c for c in _register_cast(ctx)}
    host = next((c for c in cast.values() if c["role"] == "host"), None)
    narrator = (host or {}).get("voice_id") or ctx.fmt.providers.get("narrator_voice", "am_michael")
    tts, align = ctx.providers["tts"], ctx.providers["align"]
    wavs, voices = [], set()
    for c in chunks:
        voice = cast.get(c.get("speaker") or "", {}).get("voice_id") or narrator
        lang = ctx.fmt.providers.get("lang", "en")
        voices.add(voice)
        spoken = to_spoken(c["text"], lang=lang)
        # REQ-017: keyed by everything that changes the sound, so an unchanged chunk
        # is never synthesised again — after a script edit only the edited lines are.
        key = hash_inputs(spoken, voice, lang, ctx.fmt.providers.get("tts", ""),
                          getattr(tts, "speed", 1.0))[:16]
        wav = ctx.path("vo", f"{key}.wav")
        wavs.append(wav if wav.exists() else tts.speak(spoken, wav, voice=voice, lang=lang))
    match_levels(wavs, target_lufs=-20.0)
    parts, cursor_ms, timeline = [], 0, []
    for c, wav in zip(chunks, wavs):
        dur_ms = int(float(probe(wav)["format"]["duration"]) * 1000)
        timeline.append({"beat_id": c["beat_id"], "start_ms": cursor_ms, "end_ms": cursor_ms + dur_ms,
                         "text": c["text"], "speaker": c.get("speaker")})
        cursor_ms += dur_ms + c["pause_ms"]
        parts.append((wav, c["pause_ms"]))
    vo = _concat_with_silence(parts, ctx.path("vo_en.wav"))
    ctx.write_json("vo_timeline.json", timeline)
    # Aligned per chunk, then offset by the chunk's exact start. One pass over the
    # whole voice-over let proportional re-timing drift by seconds across a minute,
    # which put the authored pauses mid-sentence and split captions there ("He
    # caught ‖ him", seen in the first film). Per chunk, drift is bounded by one
    # sentence and every gap between chunks is exact.
    alignment = []
    for c, wav, t in zip(chunks, wavs, timeline):
        off = t["start_ms"] / 1000
        alignment += [{**w, "start": round(w["start"] + off, 3), "end": round(w["end"] + off, 3)}
                      for w in align.align(wav, c["text"])]
    ctx.write_json("alignment.json", alignment)
    ctx.write_json("voice_report.json", {
        "voices": sorted(voices),
        "advisory": [str(f) for f in check_durations(alignment, timeline)]})
    return vo


def _ensure_references(ctx: Context, style: str, cast: list[dict]) -> dict[str, Path]:
    """One reference portrait per character, generated once and reused by every shot
    that character appears in. This is the face lock: shots are conditioned on the
    portrait, not re-imagined from prose (TODO H2)."""
    image = ctx.providers["image"]
    refs = {}
    for c in cast:
        look = ", ".join(c.get("canon", {}).values())
        prompt = (f"{style}. Character reference portrait: {look}. Front view, head and "
                  f"shoulders, even soft light, plain neutral background, sharp focus. {NO_TEXT}.")
        # Named by the prompt, so a changed canon draws a new face even when the
        # version was not bumped; the still keys include this path, so they follow.
        out = (ctx.root.parent.parent / "characters" / c["id"]
               / f"ref-v{c.get('version', 1)}-{hash_inputs(prompt)[:12]}.png")
        if not out.exists():
            image.generate(prompt, out, width=1024, height=1024)
        refs[c["id"]] = out
    return refs


def b6_shots(ctx: Context) -> Path:
    """Shot durations fall out of the narration rather than being guessed. Stills
    are content-addressed by their prompt and references, so a crashed render
    resumes at the first missing still instead of starting again."""
    timeline = ctx.read_json("vo_timeline.json")
    board_path = ctx.root / "storyboard.json"
    board = ctx.read_json("storyboard.json") if board_path.exists() else {"style": "", "shots": []}
    cast_list = _register_cast(ctx)
    cast = {c["id"]: c for c in cast_list}
    words = ctx.read_json("alignment.json") if (ctx.root / "alignment.json").exists() else None
    shots = plan_shots(ctx.fmt.mean_shot_seconds_max, timeline, board, words)
    ctx.write_json("shots.json", shots)

    image, video = ctx.providers["image"], ctx.providers["video"]
    refs = _ensure_references(ctx, board.get("style", ""), [c for c in cast_list
                              if any(c["id"] in s["character_ids"] for s in shots)]) if ctx.providers.get("_real") else {}

    # Pass 1: stills (GPU image model resident). One per storyboard entry.
    stills: dict[str, Path] = {}
    for s in shots:
        key = s["still_key"]
        if key in stills or s["motion"] == "chart":     # a chart is drawn, not imagined
            continue
        if s["motion"] == "asset":
            stills[key] = ROOT_DIR / s["asset"]
            continue
        prompt = compose(board.get("style", ""), s, cast)
        ref = [refs[c] for c in s["character_ids"] if c in refs]
        sha = hash_inputs(prompt, *[str(r) for r in ref])[:16]
        out = ctx.path("stills", f"{sha}.png")
        if not out.exists():
            image.generate(prompt, out, width=1920, height=1080, reference=ref or None)
        out.with_suffix(".motion.txt").write_text(s["prompt"], encoding="utf-8")
        stills[key] = out

    # Pass 2: motion. Camera moves are CPU subprocesses and run in parallel; hero
    # clips take the GPU lock inside their provider and so run one at a time.
    motion = {s["idx"]: f"{'flat' if s['motion'] == 'asset' else s['motion']}:{s['camera']}"
              for s in shots}
    plat = PlatformSpec.load("youtube-long")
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
            return ctx.path("clips", f"{hash_inputs(ident, 'chart', frame_ms(s), plat.width, plat.height, json.dumps(plat.caption_safe_area, sort_keys=True))[:16]}.mp4")
        still = stills[s["still_key"]]
        ident = still.name if still.parent.name == "stills" else sha256_file(still)
        return ctx.path("clips", f"{hash_inputs(ident, motion[s['idx']], frame_ms(s), renderer)[:16]}.mp4")

    prepare = getattr(video, "prepare", None)
    if prepare is not None:
        prepare([(stills[s["still_key"]], motion[s["idx"]]) for s in shots
                 if s["motion"] != "chart" and not clip_path(s).exists()])

    def render(s: dict) -> tuple[int, Path]:
        clip = clip_path(s)
        if not clip.exists() and s["motion"] == "chart":
            # REQ-023: the cited numbers, plotted — never an image model's idea of a chart.
            from studio.core.schemas import ChartSpec
            from studio.render.charts import render_chart
            render_chart(ChartSpec.model_validate(s["chart"]), clip, duration_ms=frame_ms(s),
                         width=plat.width, height=plat.height, safe_area=plat.caption_safe_area)
        elif not clip.exists():
            video.animate(stills[s["still_key"]], clip, duration_ms=frame_ms(s),
                          motion=motion[s["idx"]])
        return s["idx"], clip

    with ThreadPoolExecutor(max_workers=min(6, os.cpu_count() or 4)) as pool:
        rendered = sorted(pool.map(render, shots))
    return concat_clips([c for _, c in rendered], ctx.path("picture.mp4"))


def b8_post(ctx: Context) -> Path:
    """Captions burned on picture, music scored to length, the mix, the master and
    the disclosure record. `master_clean.mp4` keeps the uncaptioned picture for the
    verticals, which carry captions in their own geometry."""
    from studio.render.captions import burn_captions
    spec = PlatformSpec.load("youtube-long")
    vo = ctx.path("vo_en.wav")
    duration_ms = int(float(probe(vo)["format"]["duration"]) * 1000)
    board = ctx.read_json("storyboard.json") if (ctx.root / "storyboard.json").exists() else {}
    track = ctx.providers["music"].score(board.get("music_mood", "calm"), duration_ms,
                                         ctx.path("music_bed.wav"))
    ctx.write_json("music.json", track)
    amb = scene_track(ctx.read_json("shots.json"), ctx.path("ambience.wav"))
    mixed = mix_audio(vo, Path(track["file"]) if track else None, ctx.path("mix.wav"),
                      room_tone_db=-60.0 if ctx.providers.get("_real") else None, ambience=amb)
    mux(ctx.path("picture.mp4"), mixed, ctx.path("master_clean.mp4"))
    captioned, cues = burn_captions(ctx.path("picture.mp4"), ctx.read_json("alignment.json"),
                                    ctx.path("picture_captioned.mp4"), spec=spec)
    ctx.write_json("captions.json", cues)
    _write_disclosure(ctx)
    return mux(captioned, mixed, ctx.path("master.mp4"))


def _write_disclosure(ctx: Context) -> Path:
    """REQ-036. Written from what actually ran, not from what an agent says ran."""
    real = bool(ctx.providers.get("_real"))
    want = ctx.fmt.providers
    voice_report = ctx.read_json("voice_report.json") if (ctx.root / "voice_report.json").exists() else {}
    models = ([want.get("image"), want.get("video"), want.get("hero_video"), want.get("tts")]
              if real else ["mock"])
    return ctx.write_json("disclosure.json", {
        "ai_generated": True,
        "models": [m for m in models if m],
        "voices": [f"{want.get('tts', 'mock') if real else 'mock'}:{v}" for v in voice_report.get("voices", ["mock"])],
        "platform_flags": {"youtube-long": True},
    })


def b10_multiply(ctx: Context) -> Path:
    """Six to eight verticals from moments that were designed to stand alone, cut
    from the uncaptioned master and captioned in vertical geometry."""
    from studio.render.captions import burn_captions
    spec = PlatformSpec.load("vertical")
    beats = {b["id"]: b for b in ctx.read_json("beats.json")}
    timeline = ctx.read_json("vo_timeline.json")
    words = ctx.read_json("alignment.json") if (ctx.root / "alignment.json").exists() else []
    source = ctx.path("master_clean.mp4") if (ctx.root / "master_clean.mp4").exists() else ctx.path("master.mp4")
    clippable = [t for t in timeline if beats[t["beat_id"]]["clippable"]]
    made = []
    for i, seg in enumerate(clippable[:8]):
        end = min(seg["end_ms"], seg["start_ms"] + spec.max_seconds * 1000)
        raw = cut_vertical(source, ctx.path("verticals", f"v{i:02d}.raw.mp4"),
                           start_ms=seg["start_ms"], end_ms=end, width=spec.width, height=spec.height)
        t0, t1 = seg["start_ms"] / 1000, end / 1000
        local = [{"word": w["word"], "start": round(w["start"] - t0, 3), "end": round(w["end"] - t0, 3)}
                 for w in words if t0 <= w["start"] < t1]
        out, _ = burn_captions(raw, local, ctx.path("verticals", f"v{i:02d}.mp4"), spec=spec)
        raw.unlink(missing_ok=True)
        made.append({"file": str(out), "beat_id": seg["beat_id"],
                     "hooks": {t: f"Hook for {t}: {seg['text'][:40]}" for t in spec.targets}})
    return ctx.write_json("verticals.json", made)


def b11_distribute(ctx: Context) -> Path:
    """Publish once per (episode, platform, file). The posts table is checked before
    every upload and written only after a confirmed id, so a resumed or repeated
    run never double-publishes (REQ-046)."""
    pub = ctx.providers["publish"]
    if ctx.providers.get("_publish_real"):
        if ctx.auto_approve_as:
            raise GateBlocked("refusing a real publish on an --auto-approve run (CONSTITUTION §4)")
        # The locks may have been opened by an earlier dev run; a real upload needs
        # every one of them opened by a person.
        dev = [GATES[s] for s in ctx.fmt.stages if s in GATES
               and not ctx.store.gate_is_open(ctx.episode_id, GATES[s], human_only=True)]
        if dev:
            raise GateBlocked(f"{', '.join(dev)} opened by --auto-approve, not a person — run "
                              f"`studio approve {ctx.episode_id} <gate> --as <name>` before publishing")
    packaging = ctx.read_json("packaging.json")
    disclosure = ctx.read_json("disclosure.json") if (ctx.root / "disclosure.json").exists() else {}
    music = ctx.read_json("music.json") if (ctx.root / "music.json").exists() else None
    credit = f"\n\nMusic: {music['credit']}" if music and music.get("credit") else ""
    description = (f"{packaging['promise']}.\n\n"
                   "Made with AI: picture and voice are generated "
                   f"({', '.join(disclosure.get('models', []))}).{credit}")

    def once(platform: str, video: Path, meta: dict) -> str:
        sha = sha256_file(video)
        done = ctx.store.posted_id(ctx.episode_id, platform, sha)
        if done:
            return done
        ext = pub.publish(video, meta)
        ctx.store.record_post(ctx.episode_id, platform, sha, ext)
        return ext

    posted = [{"platform": "youtube-long",
               "external_id": once("youtube-long", ctx.path("master.mp4"),
                                   {"title": packaging["titles"][0], "promise": packaging["promise"],
                                    "description": description, "privacy": "unlisted",
                                    "synthetic": True})}]
    # Verticals go to the folder drop until each platform has a provider.
    from studio.providers.mock import MockPublish
    drop = pub if not ctx.providers.get("_publish_real") else MockPublish(ctx.root / "drop")
    for v in ctx.read_json("verticals.json"):
        for target, hook in v["hooks"].items():
            sha = sha256_file(Path(v["file"]))
            ext = ctx.store.posted_id(ctx.episode_id, target, sha) or drop.publish(Path(v["file"]), {"hook": hook})
            ctx.store.record_post(ctx.episode_id, target, sha, ext)
            posted.append({"platform": target, "external_id": ext})
    return ctx.write_json("posted.json", posted)


# --------------------------------------------------------------------------
# Gates
# --------------------------------------------------------------------------

def _gate(ctx: Context, stage: Stage, findings: list[Finding], score: float) -> Path:
    """Deterministic checks, then a score, then a human. Never a score alone."""
    gate = GATES[stage]
    iteration = ctx.store.gate_iterations(ctx.episode_id, gate) + 1
    payload = {"total": score, "findings": [str(f) for f in findings]}
    decided_by = f"auto:{ctx.auto_approve_as}" if ctx.auto_approve_as and not findings else None
    ctx.store.record_gate(ctx.episode_id, gate, iteration, payload, decided_by=decided_by)
    if findings:
        cap = int(ctx.pack.rubric().get("max_iterations", 3))
        msg = f"{gate} blocked by {len(findings)} check(s): " + "; ".join(str(f) for f in findings[:4])
        if iteration > cap:
            # A score that stops improving means the problem is upstream, and more
            # rewriting will not fix it. Escalate with the trend rather than loop.
            trend = ctx.store.gate_trend(ctx.episode_id, gate)
            msg += (f" — {iteration} iterations exceeds the cap of {cap}; score trend"
                    f" {trend}. Fix this upstream, not by rewriting again.")
        raise GateBlocked(msg)
    if not ctx.store.gate_is_open(ctx.episode_id, gate,
                                  human_only=bool(ctx.providers.get("_publish_real"))):
        raise GateBlocked(f"{gate} needs a recorded human decision — "
                          f"run `studio approve {ctx.episode_id} {gate} --as <name>`")
    return ctx.write_json(f"{gate.lower()}.json", payload)


def b4_script_review(ctx: Context) -> Path:
    findings = check_script(ctx.read_json("script.json"),
                            ctx.read_json("packaging.json"),
                            ctx.read_json("sources.json"))
    return _gate(ctx, Stage.B4_SCRIPT_REVIEW, findings, _critic_score(ctx))


def _critic_score(ctx: Context) -> float:
    """The critic's number, from the critic. Never from the agent that wrote the script."""
    if ctx.text_mode != "agent":
        return 86.0
    path = ctx.path("critique.json")
    critique = json.loads(path.read_text()) if path.exists() else {}
    # Only an ingested critique of *this* script counts: ingest stamps the hash of
    # the script it scored, and a rejected or out-of-date critique does not carry it.
    if not critique or critique.get("script_sha") != script_sha(ctx.root):
        raise AwaitingAgent(Stage.B4_SCRIPT_REVIEW, "studio-critic", ctx.episode_id)
    return float(critique["total"])


def b7_animatic_review(ctx: Context) -> Path:
    _register_cast(ctx)
    registered = ctx.store.character_ids()
    findings = check_picture(ctx.read_json("shots.json"), registered, ctx.fmt)
    return _gate(ctx, Stage.B7_ANIMATIC_REVIEW, findings, 88.0)


def b9_master_qc(ctx: Context) -> Path:
    spec = PlatformSpec.load("youtube-long")
    # Mock pictures are not 1080p; geometry is only meaningful for a real render.
    findings = check_master(ctx.path("master.mp4"), ["youtube-long"], _music_meta(ctx),
                            spec=spec if ctx.providers.get("_real") else None)
    findings += check_licences({k: v for k, v in ctx.fmt.providers.items()
                                if k in ("image", "video", "hero_video", "depth", "tts", "align", "music")}
                               if ctx.providers.get("_real") else {})
    disclosure = ctx.read_json("disclosure.json") if (ctx.root / "disclosure.json").exists() else None
    findings += check_disclosure(disclosure, ["youtube-long"])
    if (ctx.root / "captions.json").exists():
        findings += check_captions(ctx.read_json("captions.json"), spec)
    return _gate(ctx, Stage.B9_MASTER_QC, findings, 90.0)


STAGES = {
    Stage.A1_VALIDATE: a1_validate, Stage.A2_RESEARCH: a2_research,
    Stage.A3_SERIES: a3_series, Stage.A4_LOOK_CAST: a4_look_cast,
    Stage.B1_PACKAGE: b1_package, Stage.B2_BEATS: b2_beats, Stage.B3_SCRIPT: b3_script,
    Stage.B4_SCRIPT_REVIEW: b4_script_review, Stage.B4S_STORYBOARD: b4s_storyboard,
    Stage.B5_VOICE: b5_voice,
    Stage.B6_SHOTS: b6_shots, Stage.B7_ANIMATIC_REVIEW: b7_animatic_review,
    Stage.B8_POST: b8_post, Stage.B9_MASTER_QC: b9_master_qc,
    Stage.B10_MULTIPLY: b10_multiply, Stage.B11_DISTRIBUTE: b11_distribute,
}


def step_hash(topic: str, fmt_name: str, pack_name: str, stage: Stage) -> str:
    """The one definition of a step's identity. `studio ingest` recomputes it, so
    a divergence here would silently re-run every stage on the next walk."""
    return hash_inputs(topic, fmt_name, pack_name, stage.value)


def run(ctx: Context) -> list[tuple[Stage, bool]]:
    """Walk the format's stage list. Returns (stage, was_skipped) per stage."""
    results = []
    for stage in ctx.fmt.stages:
        fn = STAGES.get(stage)
        if fn is None:
            continue
        ihash = step_hash(ctx.topic, ctx.fmt.name, ctx.pack.name, stage)
        if stage is Stage.B11_DISTRIBUTE and ctx.providers.get("_publish_real"):
            # A folder-drop B11 must not satisfy a real one; the posts table keeps
            # the real one from ever uploading the same file twice.
            ihash = hash_inputs(ihash, "publish-real")
        if ctx.store.completed(ctx.episode_id, stage, ihash):
            results.append((stage, True))
            continue
        if ctx.text_mode == "agent" and records_step(stage):
            # Judgement stages are not computed here. The walk stops and names the
            # agent that owes the artefact; `studio ingest` records the step, and
            # the next walk skips it under the ordinary resume rule.
            raise AwaitingAgent(stage, SPECS[stage].agent, ctx.episode_id)
        with ctx.store.step(ctx.episode_id, stage, ihash) as out:
            out[0] = str(fn(ctx))
        results.append((stage, False))
    return results


# --------------------------------------------------------------------------

def _concat_with_silence(parts: list[tuple[Path, int]], out: Path) -> Path:
    import subprocess
    inputs, filters = [], []
    for i, (wav, pause_ms) in enumerate(parts):
        inputs += ["-i", str(wav)]
        filters.append(f"[{i}:a]apad=pad_dur={pause_ms / 1000:.3f}[a{i}]")
    chain = ";".join(filters) + ";" + "".join(f"[a{i}]" for i in range(len(parts)))
    chain += f"concat=n={len(parts)}:v=0:a=1[out]"
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *inputs,
         "-filter_complex", chain, "-map", "[out]", "-ar", "48000", "-ac", "1", str(out)],
        check=True, capture_output=True,
    )
    return out


def _music_meta(ctx: Context) -> dict | None:
    """The track B8 actually used, as its provider recorded it."""
    p = ctx.root / "music.json"
    return json.loads(p.read_text()) if p.exists() else None
