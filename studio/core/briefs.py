"""What an agent is given for a stage, and what it must hand back.

One registry, read by three callers: `studio brief` builds the packet an agent
works from, `studio ingest` validates the reply against the same row, and the
pipeline asks whether a stage is agent-owned before running a mock in its place.

Keeping all three on one table is what stops the brief and the validator drifting
apart, which is the failure mode that makes an agent produce something plausible
that nothing downstream can read.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter, ValidationError

from studio.checks import (Finding, check_beats, check_cast, check_demand, check_script,
                           check_series_look, check_storyboard)
from studio.checks.packaging import check_opening, check_packaging, check_script_length
from studio.core.config import ChannelPolicy, Format, Pack
from studio.core import lessons, treatment
from studio.core.schemas import (
    Beat,
    Character,
    Demand,
    FactCheck,
    GateScore,
    Packaging,
    PictureReview,
    PolicyReview,
    PublishPlan,
    ScriptChunk,
    SeriesMap,
    Source,
    Stage,
    Storyboard,
)


@dataclass(frozen=True)
class StageSpec:
    """One agent-owned stage: who does it, what it writes, what it may read."""

    stage: Stage
    agent: str
    artefact: str                        # filename written into the episode root
    schema: Any                          # pydantic model, or list[model]
    produces: str                        # one line, shown in the brief
    needs: tuple[str, ...] = field(default_factory=tuple)   # upstream artefacts
    also_writes: tuple[str, ...] = field(default_factory=tuple)  # prose alongside
    records_step: bool = True
    """False for a gate. A critique is an input to a lock, not the lock's completion:
    if ingest recorded B4 as done, the walk would skip the gate and LOCK 1 would
    open on a score, which is exactly what `gate_is_open` exists to prevent."""


SPECS: dict[Stage, StageSpec] = {
    Stage.A1_VALIDATE: StageSpec(
        stage=Stage.A1_VALIDATE,
        agent="studio-producer",
        artefact="demand.json",
        schema=Demand,
        produces="A rights verdict, a competitor scan, and the estimates the score is built from.",
    ),
    Stage.A2_RESEARCH: StageSpec(
        stage=Stage.A2_RESEARCH,
        agent="studio-researcher",
        artefact="sources.json",
        schema=list[Source],
        produces="Tiered sources, each tied to the specific claim it supports.",
        needs=("demand.json",),
        also_writes=("research.md",),
    ),
    Stage.A3_SERIES: StageSpec(
        stage=Stage.A3_SERIES,
        agent="studio-producer",
        artefact="series.json",
        schema=SeriesMap,
        produces="The episode list, each with its own promise and a hook into the next.",
        needs=("demand.json", "sources.json"),
    ),
    Stage.A4_LOOK_CAST: StageSpec(
        stage=Stage.A4_LOOK_CAST,
        agent="studio-director",
        artefact="cast.json",
        schema=list[Character],
        produces="The recurring cast: a host and characters, each with a fixed canon look and a voice, and "
                 "any recurring prop the story turns on (role `prop`: a canon look, no voice).",
        needs=("series.json", "sources.json"),
    ),
    Stage.B1_PACKAGE: StageSpec(
        stage=Stage.B1_PACKAGE,
        agent="studio-writer",
        artefact="packaging.json",
        schema=Packaging,
        produces="Title variants (each 100 characters or fewer, one within 60), a thumbnail concept, the "
                 "thumbnail_text (three words or fewer, none from the lead title) and the promise in "
                 "eight words or fewer.",
        needs=("demand.json", "series.json"),
    ),
    Stage.B2_BEATS: StageSpec(
        stage=Stage.B2_BEATS,
        agent="studio-writer",
        artefact="beats.json",
        schema=list[Beat],
        produces="The beat sheet with timings and clippable moments marked.",
        needs=("packaging.json", "series.json", "sources.json"),
    ),
    Stage.B3_SCRIPT: StageSpec(
        stage=Stage.B3_SCRIPT,
        agent="studio-writer",
        artefact="script.json",
        schema=list[ScriptChunk],
        produces="Narration, one chunk per sentence, each with an authored pause.",
        needs=("beats.json", "sources.json", "packaging.json"),
    ),
    Stage.B4_SCRIPT_REVIEW: StageSpec(
        stage=Stage.B4_SCRIPT_REVIEW,
        agent="studio-critic",
        artefact="critique.json",
        schema=GateScore,
        produces="A score per rubric dimension, with the notes a revision would act on.",
        needs=("script.json", "beats.json", "packaging.json", "sources.json"),
        records_step=False,
    ),
    Stage.B4S_STORYBOARD: StageSpec(
        stage=Stage.B4S_STORYBOARD,
        agent="studio-director",
        artefact="storyboard.json",
        schema=Storyboard,
        produces="The shot plan: one or more pictures per script chunk, framing, camera and look.",
        needs=("script.json", "beats.json", "cast.json", "packaging.json"),
    ),
    # Reviews behind the locks of an `auto` channel (AUTONOMY-PLAN §3.2). Gate inputs,
    # like the critique: ingest writes them and the next walk's gate reads them.
    Stage.B4F_FACTCHECK: StageSpec(
        stage=Stage.B4F_FACTCHECK,
        agent="studio-factcheck",
        artefact="factcheck.json",
        schema=FactCheck,
        produces="Every checkable claim in the script, re-read against the source it cites, with a verdict.",
        needs=("script.json", "sources.json"),
        records_step=False,
    ),
    Stage.B4C_COMPLIANCE: StageSpec(
        stage=Stage.B4C_COMPLIANCE,
        agent="studio-compliance",
        artefact="compliance_script.json",
        schema=PolicyReview,
        produces="The script against each platform's policy: sensitive category, AI persona, likeness, "
                 "deception, a pass or fail per platform.",
        needs=("script.json", "packaging.json", "demand.json"),
        records_step=False,
    ),
    Stage.B7E_EDIT_REVIEW: StageSpec(
        stage=Stage.B7E_EDIT_REVIEW,
        agent="studio-editor",
        artefact="edit_review.json",
        schema=PictureReview,
        produces="The rough cut judged from its contact sheet: pacing, continuity, shots that do not "
                 "match their line, a score out of 100.",
        needs=("shots.json", "storyboard.json", "script.json"),
        records_step=False,
    ),
    Stage.B9Q_QC_REVIEW: StageSpec(
        stage=Stage.B9Q_QC_REVIEW,
        agent="studio-qc",
        artefact="qc_review.json",
        schema=PictureReview,
        produces="The master judged from its contact sheet and measurements: faces, lip-sync, artefacts, "
                 "whether the title's promise is paid off, a score out of 100.",
        needs=("packaging.json", "script.json", "voice_report.json", "shots.json"),
        records_step=False,
    ),
    Stage.B9C_COMPLIANCE: StageSpec(
        stage=Stage.B9C_COMPLIANCE,
        agent="studio-compliance",
        artefact="compliance_master.json",
        schema=PolicyReview,
        produces="The finished master against each platform's policy, including the AI disclosure.",
        needs=("packaging.json", "script.json", "disclosure.json", "likeness.json"),
        records_step=False,
    ),
    Stage.B10P_PUBLISH_PLAN: StageSpec(
        stage=Stage.B10P_PUBLISH_PLAN,
        agent="studio-publisher",
        artefact="publish_plan.json",
        schema=PublishPlan,
        produces="One post per platform the channel publishes to: title, caption and hashtags written "
                 "for that platform. Never the same caption twice.",
        needs=("packaging.json", "script.json", "sources.json", "verticals.json", "disclosure.json"),
        records_step=False,
    ),
}

#: What each review is evidence about. A review of an older script or render is stale.
TARGETS = {Stage.B4F_FACTCHECK: "script", Stage.B4C_COMPLIANCE: "script",
           Stage.B7E_EDIT_REVIEW: "picture.mp4", Stage.B9Q_QC_REVIEW: "master.mp4",
           Stage.B9C_COMPLIANCE: "master.mp4"}


def target_sha(stage: Stage, root: Path) -> str | None:
    t = TARGETS.get(stage)
    if t is None:
        return None
    if t == "script":
        return script_sha(root)
    p = root / t
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16] if p.exists() else None


def is_agent_owned(stage: Stage) -> bool:
    return stage in SPECS


def records_step(stage: Stage) -> bool:
    """True when ingesting this stage's artefact completes it for the resume rule."""
    spec = SPECS.get(stage)
    return spec is not None and spec.records_step


#: The critique loop (Task 10): what each picture review scores 1-10, and the least any
#: dimension may score for the review to pass.
REVIEW_DIMENSIONS = {
    Stage.B7E_EDIT_REVIEW: ("pacing", "continuity", "line_match", "variety"),
    Stage.B9Q_QC_REVIEW: ("promise", "host", "artefacts", "voice"),
}
CRITIQUE_FLOOR = 8
#: The stages that write the next prompts read what the last reviews found.
READS_LESSONS = (Stage.B3_SCRIPT, Stage.B4S_STORYBOARD)
#: Packaging reads only what real viewers taught (`studio learn`, stage PERF): a picture
#: review's shot notes say nothing about a title or a thumbnail.
READS_PERF_LESSONS = (Stage.B1_PACKAGE,)


def build(spec: StageSpec, *, topic: str, root: Path, fmt: Format, pack: Pack) -> dict:
    """The packet an agent works from. Data only — craft lives in the agent file."""
    upstream: dict[str, Any] = {}
    missing: list[str] = []
    for name in spec.needs:
        path = root / name
        if not path.exists():
            missing.append(name)
            continue
        upstream[name] = json.loads(path.read_text())

    # Which entry of the series map this episode is (written by `studio expand`).
    if (root / "episode.json").exists():
        upstream["episode.json"] = json.loads((root / "episode.json").read_text())

    # Prose written by earlier stages is not JSON and cannot be inlined, but an
    # agent that never reads research.md writes from sources.json alone — which is
    # a bibliography, not an argument. Point at it.
    prose = [str(root / n) for other in SPECS.values() for n in other.also_writes
             if (root / n).exists()]
    board = spec.stage is Stage.B4S_STORYBOARD
    policy = ChannelPolicy.for_episode(root)
    # F3: the motion format's director plans to the approved style's pace and look.
    style_ref = root.parents[1] / "style_ref.json"
    if board and fmt.providers.get("motion") and style_ref.exists():
        upstream["style_ref.json"] = json.loads(style_ref.read_text())

    return {
        "stage": spec.stage.value,
        "agent": spec.agent,
        "produces": spec.produces,
        "write_to": str(root / spec.artefact),
        "also_writes": [str(root / n) for n in spec.also_writes],
        "ingest_with": f"studio ingest --episode <id> --stage {spec.stage.value}"
                       f" --input {root / spec.artefact}",
        "schema": TypeAdapter(spec.schema).json_schema(),
        "topic": topic,
        "format": {
            "name": fmt.name,
            "length_minutes": list(fmt.length_minutes),
            "gpu_budget_hours": fmt.gpu_budget_hours,
            "mean_shot_seconds_max": fmt.mean_shot_seconds_max,
            "shot_vocabulary": fmt.shot_vocabulary,
            "master": fmt.master,
            "hero_shot_budget": fmt.hero_shot_budget,
            "opening_motion": fmt.opening_motion,
            "notes": fmt.notes,
        },
        "pack": {
            "name": pack.name,
            "research": pack.research,
            "narrative": pack.narrative,
            "sensitivity": pack.sensitivity,
            "demand": pack.demand,
        },
        "rubric": pack.rubric(),
        "voices": sorted(_tts_voices(fmt) or []) if spec.stage is Stage.A4_LOOK_CAST else [],
        "script_sha": script_sha(root) if spec.stage is Stage.B4_SCRIPT_REVIEW else None,
        "target_sha": target_sha(spec.stage, root),
        "contact_sheet": str(root / "review" / f"{TARGETS[spec.stage].split('.')[0]}_sheet.jpg")
        if TARGETS.get(spec.stage, "script") != "script" else None,
        "platforms": list(policy.platforms),
        # Who the series is for and how much of it moves: every agent writes, casts, frames and
        # judges for this audience (a kids series is made for kids on YouTube, Help 9528076).
        "channel": {"audience": policy.audience, "made_for_kids": policy.made_for_kids,
                    "motion": policy.motion, "language": policy.language, "monetised": policy.monetised,
                    "art_style": policy.art_style, "presenter_render": policy.presenter_render},
        "review_dimensions": list(REVIEW_DIMENSIONS.get(spec.stage, ())),
        "critique_floor": CRITIQUE_FLOOR if spec.stage in REVIEW_DIMENSIONS else None,
        "lessons": lessons.recent(root) if spec.stage in READS_LESSONS
        else [e for e in lessons.recent(root, 50) if e["stage"] == "PERF"][-lessons.RECENT:]
        if spec.stage in READS_PERF_LESSONS else [],
        # Task 10: the look rules in full, the example only by path (read it after the treatment).
        "style_rules": treatment.style_rules(root) if board else None,
        "demo": str(demo) if board and (demo := treatment.demo_path(root)) else None,
        "treatment_min_different": treatment.MIN_DIFFERENT if board else None,
        "upstream": upstream,
        "read_also": prose,
        "missing_upstream": missing,
    }


def validate(spec: StageSpec, raw: Any, *, root: Path, fmt: Format, pack: Pack
             ) -> tuple[Any, list[Finding]]:
    """Parse against the stage's schema, then run its deterministic checks.

    Returns the parsed payload as plain data plus any findings. A stage with
    findings is never recorded, so the resume rule leaves it undone and the
    agent is asked again with the specific failures.
    """
    try:
        parsed = TypeAdapter(spec.schema).validate_python(raw)
    except ValidationError as exc:
        return None, [
            Finding("schema", f"{'.'.join(str(p) for p in e['loc']) or '<root>'}: {e['msg']}")
            for e in exc.errors()
        ]

    data = TypeAdapter(spec.schema).dump_python(parsed, mode="json")
    if spec.stage is Stage.A1_VALIDATE:
        data = _score_demand(data, fmt)
    if spec.stage is Stage.B4_SCRIPT_REVIEW:
        # The critique must name the script it read (the brief hands out the hash).
        # Stamping the current hash at ingest instead would bless a first-draft
        # critique ingested after the writer had already replaced the draft.
        current = script_sha(root)
        claimed = raw.get("script_sha") if isinstance(raw, dict) else None
        if claimed != current:
            return data, [Finding("stale", f"critique names script {claimed!r} but the current script is "
                                           f"{current!r} — re-read script.json and score it again")]
        data["script_sha"] = current
    if spec.stage in TARGETS:
        current = target_sha(spec.stage, root)
        claimed = (raw.get("script_sha") or raw.get("target_sha")) if isinstance(raw, dict) else None
        if current is None or claimed != current:
            return data, [Finding("stale", f"review names {claimed!r} but the current {TARGETS[spec.stage]} is "
                                           f"{current!r} — review the current one")]
    findings = _checks(spec.stage, data, root=root, fmt=fmt, pack=pack)
    findings += [Finding("artefact", f"{n} was not written alongside {spec.artefact}")
                 for n in spec.also_writes if not (root / n).exists()]
    return data, findings


def _checks(stage: Stage, data: Any, *, root: Path, fmt: Format, pack: Pack) -> list[Finding]:
    from studio.checks import policy as pol
    channel = ChannelPolicy.for_episode(root)
    if stage is Stage.A1_VALIDATE:
        return check_demand(data, pack, fmt) + pol.check_topic_policy(data, channel, fmt)
    if stage in (Stage.B4F_FACTCHECK, Stage.B4C_COMPLIANCE, Stage.B7E_EDIT_REVIEW,
                 Stage.B9Q_QC_REVIEW, Stage.B9C_COMPLIANCE, Stage.B10P_PUBLISH_PLAN):
        return _check_review(stage, data, root=root, fmt=fmt, channel=channel)
    if stage is Stage.A2_RESEARCH:
        return _check_sources(data, pack)
    if stage is Stage.B2_BEATS:
        return check_beats(data, fmt, pack)
    if stage is Stage.B1_PACKAGE:
        return check_packaging(data)
    if stage is Stage.B3_SCRIPT:
        found = check_script(data, json.loads((root / "packaging.json").read_text()),
                             json.loads((root / "sources.json").read_text()))
        found += check_opening(data) + check_script_length(data, fmt)
        found += pol.check_persona_claims(data, channel)
        cast_path = root / "cast.json"
        cast = {c["id"] for c in json.loads(cast_path.read_text())} if cast_path.exists() else set()
        found += [Finding("speaker", f"chunk {i} speaker {c['speaker']!r} is not in cast.json")
                  for i, c in enumerate(data) if c.get("speaker") and c["speaker"] not in cast]
        return found
    if stage is Stage.B4_SCRIPT_REVIEW:
        return _check_critique(data, pack)
    if stage is Stage.A4_LOOK_CAST:
        return check_cast(data, fmt, _tts_voices(fmt))
    if stage is Stage.B4S_STORYBOARD:
        cast = json.loads((root / "cast.json").read_text())
        from studio.core.config import ROOT
        found = check_storyboard(data, json.loads((root / "script.json").read_text()),
                                 {c["id"] for c in cast}, fmt, root=ROOT,
                                 props={c["id"] for c in cast if c.get("role") == "prop"},
                                 sources={x["id"] for x in json.loads((root / "sources.json").read_text())}
                                 if (root / "sources.json").exists() else None)
        on_screen = {cid for s in data.get("shots", []) for cid in s.get("character_ids", [])}
        found += full_motion_findings(data, channel)
        return found + treatment.check(data, root) + check_series_look(
            data.get("style", ""), [c for c in cast if c["id"] in on_screen and c.get("role") != "prop"],
            root.parent.parent / "characters")
    return []


def _check_review(stage: Stage, data: dict, *, root: Path, fmt: Format,
                  channel: ChannelPolicy) -> list[Finding]:
    """Recompute `passed` from the review's own contents: an agent may judge, but it
    may not mark a review passed that its own verdicts fail."""
    from studio.checks.policy import check_publish_plan
    out: list[Finding] = []
    if stage is Stage.B4F_FACTCHECK:
        n = len(json.loads((root / "script.json").read_text()))
        out += [Finding("claim", f"claim points at chunk {c['chunk']}, past the script's end")
                for c in data["claims"] if c["chunk"] >= n]
        data["passed"] = all(c["verdict"] in ("supported", "opinion") for c in data["claims"])
    elif stage in (Stage.B4C_COMPLIANCE, Stage.B9C_COMPLIANCE):
        out += [Finding("platforms", f"no verdict for {p}") for p in channel.platforms if p not in data["platforms"]]
        sensitive = data["category"] != "none" and channel.monetised and fmt.host_required
        data["passed"] = all(v == "pass" for v in data["platforms"].values()) and not sensitive
    elif stage in (Stage.B7E_EDIT_REVIEW, Stage.B9Q_QC_REVIEW):
        want = set(REVIEW_DIMENSIONS[stage])
        if set(data["dimensions"]) != want:
            out.append(Finding("dimensions", f"score exactly {sorted(want)}; got {sorted(data['dimensions'])}"))
        data["passed"] = (data["score"] >= channel.min_quality
                          and all(n >= CRITIQUE_FLOOR for n in data["dimensions"].values()))
    elif stage is Stage.B10P_PUBLISH_PLAN:
        out += check_publish_plan(data, channel.platforms, audience=channel.audience)
    return out


def full_motion_findings(board: dict, channel: ChannelPolicy) -> list[Finding]:
    """B4S on a `motion: full` channel: a line spoken on screen needs a talking-head renderer.
    Without `presenter_render` a presenter shot is a still with a re-drawn mouth, not motion."""
    if channel.motion != "full" or channel.presenter_render:
        return []
    talking = [i for i, s in enumerate(board.get("shots", [])) if s.get("motion") == "presenter"]
    if not talking:
        return []
    return [Finding("motion", f"storyboard shot {talking[0]} is spoken on screen, but this `motion: full` channel "
                              "names no `presenter_render` in channel.yaml (cartoon-v2 for an animated cast, "
                              "presenter-v2.3 for a photographic one) — without it the line is a still with a "
                              "lip-synced mouth")]


def script_sha(root: Path) -> str | None:
    """The identity of the script a critique scored. A critique is only evidence
    about the exact script it read: B4 refuses one whose hash no longer matches, so
    a rewrite can never reach LOCK 1 on its previous draft's score."""
    p = root / "script.json"
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16] if p.exists() else None


def _tts_voices(fmt: Format) -> set[str] | None:
    """The voices the format's TTS actually has, or None when that cannot be known
    without loading weights (the mock accepts any name)."""
    if fmt.providers.get("tts") != "kokoro-82m":
        return None
    from studio.providers import kokoro_voice_ids
    return kokoro_voice_ids()


def _score_demand(demand: dict, fmt: Format) -> dict:
    """Arithmetic the agent does not do, so that it can be audited.

    Revenue per GPU hour is the metric that ranks niches correctly: RPM alone
    prefers niches with no audience, and view count alone prefers niches that pay
    nothing. The competition term discounts a crowded niche rather than barring it.
    """
    per_episode = demand["projected_rpm"] * demand["demand_volume"] / 1000
    rpgh = per_episode / max(fmt.gpu_budget_hours, 0.01)
    demand["revenue_per_gpu_hour"] = round(rpgh, 1)
    demand["niche_score"] = round(rpgh * (1 - demand["competition_density"]), 1)
    return demand


def _check_sources(sources: list[dict], pack: Pack) -> list[Finding]:
    out: list[Finding] = []
    want = int(pack.research.get("min_sources", 5))
    if len(sources) < want:
        out.append(Finding("sources", f"{len(sources)} sources, pack requires {want}"))
    allowed = set(pack.research.get("tiers", []))
    for s in sources:
        if allowed and s["tier"] not in allowed:
            out.append(Finding("tier", f"{s['id']}: {s['tier']!r} is not a tier in this pack"))
    if len({s["id"] for s in sources}) != len(sources):
        out.append(Finding("sources", "duplicate source ids"))
    top = pack.research.get("tiers", [None])[0]
    if top and not any(s["tier"] == top for s in sources):
        out.append(Finding("tier", f"no {top} source — this pack researches {top} first"))
    return out


def _check_critique(score: dict, pack: Pack) -> list[Finding]:
    """The critic may score however it likes; it may not invent dimensions."""
    out: list[Finding] = []
    rubric = pack.rubric()
    expected = set(rubric.get("dimensions", {}))
    got = set(score.get("dimensions", {}))
    if got != expected:
        out.append(Finding("rubric", f"dimensions {sorted(got)} do not match {sorted(expected)}"))
        return out
    weighted = sum(score["dimensions"][d] * rubric["dimensions"][d]["weight"] for d in expected)
    if abs(weighted - score["total"]) > 0.5:
        out.append(Finding("rubric", f"total {score['total']} is not the weighted sum {weighted:.1f}"))
    # Threshold the recomputed sum, not the agent's claimed total: the 0.5 above is a
    # rounding allowance on the consistency check, not a pass margin. Otherwise a critic
    # could claim 80.0 on dimensions that weight to 79.5 and round itself into a pass.
    threshold = float(rubric.get("pass_threshold", 80))
    if weighted < threshold:
        out.append(Finding("score", f"{weighted:.1f} is below the {threshold:.0f} threshold"))
    return out
