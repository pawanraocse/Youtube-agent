"""The stage runner.

Reads its stage list from the format, not from code, so a listicle that skips
casting and a music video that composes before picture are both config changes.
Every stage goes through `Store.step`, which is what makes a crashed run resumable
rather than expensive.
"""

from __future__ import annotations

import json
from pathlib import Path

from studio.checks import (Finding, check_captions, check_disclosure, check_licences, check_master,
                           check_picture, check_real_media, check_script)
from studio.checks import policy as pol
from studio.checks import quality as q
from studio.core.briefs import SPECS, records_step, script_sha, target_sha
from studio.core.cas import hash_inputs
from studio.core.config import PlatformSpec
from studio.core.context import Context
from studio.core.errors import AwaitingAgent, GateBlocked
from studio.core.schemas import GATES, Stage
from studio.render.review import contact_sheet
from studio.render.shotplan import slideshow_risk
from studio.stages.media import b5_voice, b6_shots, b8_post, b10_multiply
from studio.stages.publish import b11_distribute

__all__ = ["AwaitingAgent", "Context", "GateBlocked", "STAGES", "run", "step_hash"]


# --------------------------------------------------------------------------
# Stages. Each returns the path of its principal artefact.
# --------------------------------------------------------------------------

def a1_validate(ctx: Context) -> Path:
    # Score by the same formula ingest applies in briefs._score_demand, so the mock
    # and the real path never disagree on what niche_score means.
    rpm, density, volume = 8.0, 0.4, 20000
    rpgh = rpm * volume / 1000 / max(ctx.fmt.gpu_budget_hours, 0.01)
    demand = {"topic": ctx.topic, "angle": f"The part of {ctx.topic} nobody explains"}
    refused = pol.check_topic_policy(demand, ctx.policy, ctx.fmt)
    if refused:     # the same refusal ingest applies to a producer's A1
        raise GateBlocked("A1 refused: " + "; ".join(str(f) for f in refused))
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
                      "voice_id": "am_michael"})
    if ctx.fmt.cast_required:
        chars.append({"id": "cast-01", "name": "Lead", "role": "cast",
                      "canon": {"look": "period dress"}, "voice_id": "af_heart"})
    path = ctx.write_json("cast.json", chars)
    ctx.register_cast()
    return path


def b1_package(ctx: Context) -> Path:
    """Written before the script. If the promise does not fit in eight words, the
    topic is not ready, and that is cheaper to learn here than after rendering."""
    return ctx.write_json("packaging.json", {
        "titles": [f"The truth about {ctx.topic}", f"Why {ctx.topic} still matters"],
        "thumbnail_concept": "Host, wide eyes, one bold number",
        "thumbnail_text": "Nobody saw it",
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
    promise = ctx.read_json("packaging.json", {}).get("promise", "") if ctx.policy.auto else ""
    chunks = []
    for bi, b in enumerate(beats):
        sentences = max(2, int(b["target_seconds"] / 12))
        for si in range(sentences):
            chunks.append({
                "beat_id": b["id"],
                "text": f"{b['summary']}, part {si + 1}. "
                        f"This is mock narration standing in for real prose."
                        + (f" {promise}." if promise and bi == si == 0 else ""),
                "pause_ms": 700 if si == sentences - 1 else 320,
                "needs_citation": si == 0,
                "source_id": sources[bi % len(sources)]["id"],
            })
    return ctx.write_json("script.json", chunks)


def b4s_storyboard(ctx: Context) -> Path:
    """Mock shot plan: one shot per chunk, cycling camera moves. The real plan is
    the studio-director's (agent mode); this keeps the mock walk end to end."""
    script = ctx.read_json("script.json")
    cast = [c["id"] for c in ctx.read_json("cast.json", [])]
    cams = ["push_in", "pan_right", "pull_out", "pan_left", "tilt_up", "drift"]
    shots = [{"chunk": i, "prompt": f"{c['text'][:70]}", "framing": "medium",
              "character_ids": [cast[0]] if (i == 0 and cast) else [],
              "camera": cams[i % len(cams)], "motion": "kenburns"} for i, c in enumerate(script)]
    if cast and ctx.fmt.providers.get("lipsync"):     # a host format: the host opens and closes
        for i in {0, len(shots) - 1}:
            shots[i].update(motion="presenter", framing="medium", character_ids=[cast[0]])
    if ctx.fmt.opening_motion:      # the format's hook shot, e.g. an animated first still
        shots[0]["motion"] = ctx.fmt.opening_motion
    if ctx.fmt.full_motion:         # `motion: full`: no stills, as the director's real plan must be
        for s in shots:
            if s["motion"] == "kenburns":
                s["motion"] = "aivideo"
    if ctx.fmt.providers.get("motion"):     # F3: every shot a graphic; one of each kind the walk can take
        kinds = [{"type": "title", "title": "Mock title"}, {"type": "kinetic_text", "text": "mock words over voice"},
                 {"type": "number", "title": "Mock figure", "value": 1200, "prefix": "₹"},
                 {"type": "still_overlay", "title": "Mock still"},
                 {"type": "list", "title": "Mock list", "items": ["one", "two"]}]
        # A graphic is never split, so a long line gets two shots, as the director's would.
        shots = [dict(s, motion="graphic", character_ids=[], graphic=kinds[(2 * i + k) % len(kinds)])
                 for i, s in enumerate(shots) for k in range(2)]
        return ctx.write_json("storyboard.json", {"style": "flat colour test card", "music_mood": "calm",
                                                  "shots": shots})
    src = ctx.read_json("sources.json")[0]["id"]
    if len(shots) > 2:      # one chart and one change of place, so the walk covers both paths
        shots[2].update(motion="chart", chart={"kind": "bar", "source_ids": [src], "source_label": f"Source: {src}",
                                                "labels": ["Before", "After"], "values": [3.0, 5.0],
                                                "title": "Mock figure"}, ambience="interior")
    return ctx.write_json("storyboard.json", {"style": "flat colour test card", "music_mood": "calm",
                                              "ambience": "wind", "shots": shots})


# --------------------------------------------------------------------------
# Gates
# --------------------------------------------------------------------------

def _gate(ctx: Context, stage: Stage, findings: list[Finding], score: float, *,
          owners: str = "", reasons: list[str] | None = None) -> Path:
    """Deterministic checks, then a score, then a decision. Never a score alone.

    The decision is a person's (`studio approve`), a dev run's (`auto:<name>`), or, on a
    channel whose policy is `auto`, the gates' own (`gates:<owners>`) — recorded only when
    there are no findings, no review gave a reason to stop, and the lock was never vetoed."""
    gate = GATES[stage]
    reasons = reasons or []
    iteration = ctx.store.gate_iterations(ctx.episode_id, gate) + 1
    payload = {"total": score, "findings": [str(f) for f in findings], "reasons": reasons}
    decided_by = f"auto:{ctx.auto_approve_as}" if ctx.auto_approve_as and not findings else None
    if (decided_by is None and ctx.policy.auto and not findings and not reasons
            and not ctx.store.gate_vetoed(ctx.episode_id, gate)):
        decided_by = f"gates:{owners}"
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
                                  human_only=bool(ctx.providers.get("_publish_real")),
                                  allow_gates=ctx.policy.auto):
        why = f" — parked: {'; '.join(reasons)}" if reasons else ""
        raise GateBlocked(f"{gate} needs a recorded human decision — "
                          f"run `studio approve {ctx.episode_id} {gate} --as <name>`{why}")
    return ctx.write_json(f"{gate.lower()}.json", payload)


def _review(ctx: Context, stage: Stage) -> dict:
    """A reviewing agent's verdict on the current script or render. In agent mode a
    missing or stale review stops the walk and names the agent; the mock stands in
    with a passing review so a mock walk covers the whole auto path."""
    spec = SPECS[stage]
    if ctx.text_mode != "agent":
        mock = {"target_sha": target_sha(stage, ctx.root) or "", "passed": True, "issues": [],
                "score": 90.0, "category": "none",
                "platforms": {p: "pass" for p in ctx.policy.platforms}}
        ctx.write_json(spec.artefact, mock)
        return mock
    data = ctx.read_json(spec.artefact, {})
    claimed = data.get("script_sha") or data.get("target_sha")
    if not data or claimed != target_sha(stage, ctx.root):
        raise AwaitingAgent(stage, spec.agent, ctx.episode_id)
    return data


def b4_script_review(ctx: Context) -> Path:
    script, packaging = ctx.read_json("script.json"), ctx.read_json("packaging.json")
    findings = check_script(script, packaging, ctx.read_json("sources.json"))
    score = _critic_score(ctx)
    findings += _critique_findings(ctx)
    reasons: list[str] = []
    if ctx.policy.auto:
        findings += pol.check_persona_claims(script, ctx.policy)
        findings += pol.check_variety(packaging, script, pol.channel_history(ctx.root, ctx.policy.variety_window))
        if ctx.read_json("critique.json", {}).get("escalated"):
            reasons.append("the critique reached its iteration cap below the pass mark")
        if not _review(ctx, Stage.B4F_FACTCHECK)["passed"]:
            reasons.append("the fact-check found unsupported or contradicted claims")
        cp = _review(ctx, Stage.B4C_COMPLIANCE)
        if not cp["passed"]:
            reasons.append(f"compliance failed the script: {'; '.join(cp.get('issues', [])[:3])}")
    return _gate(ctx, Stage.B4_SCRIPT_REVIEW, findings, score,
                 owners="studio-critic,studio-factcheck,studio-compliance", reasons=reasons)


def _critique_findings(ctx: Context) -> list[Finding]:
    """A critique under the pass mark blocks LOCK 1 here as it does at ingest. The critic copies
    the script's hash from its brief, so a matching hash alone does not mean ingest accepted the
    score; without this, a dev run (`auto:`) or an auto channel (`gates:`) opened LOCK 1 on a
    refused 77.6. An escalated critique (the iteration cap) goes to a person instead."""
    if ctx.text_mode != "agent":
        return []
    critique = ctx.read_json("critique.json", {})
    if critique.get("escalated"):
        return []
    from studio.core.briefs import _check_critique
    return _check_critique(critique, ctx.pack)


def _critic_score(ctx: Context) -> float:
    """The critic's number, from the critic. Never from the agent that wrote the script."""
    if ctx.text_mode != "agent":
        return 86.0
    critique = ctx.read_json("critique.json", {})
    # Only an ingested critique of *this* script counts: ingest stamps the hash of
    # the script it scored, and a rejected or out-of-date critique does not carry it.
    if not critique or critique.get("script_sha") != script_sha(ctx.root):
        raise AwaitingAgent(Stage.B4_SCRIPT_REVIEW, "studio-critic", ctx.episode_id)
    return float(critique["total"])


def _motion_checks(ctx: Context, shots: list[dict]) -> list:
    """F3: the motion format's pace against its references, and no frame of a reference in the cut."""
    from studio.checks.motion import check_not_a_copy, check_style_match
    channel, root = ctx.root.parents[1], ctx.root.parents[3]
    style = channel / "style_ref.json"
    refs = json.loads((channel / "references.json").read_text()) if (channel / "references.json").exists() else []
    found = check_style_match(shots, json.loads(style.read_text())["measured"]) if style.exists() else []
    return found + check_not_a_copy(ctx.path("picture.mp4"), [(r["id"], root / r["file"]) for r in refs if r.get("file")])


def b7_animatic_review(ctx: Context) -> Path:
    ctx.register_cast()
    registered = ctx.store.character_ids()
    shots = ctx.read_json("shots.json")
    findings = check_picture(shots, registered, ctx.fmt)
    if any(s.get("motion") == "graphic" for s in shots):
        findings += _motion_checks(ctx, shots)
    risk = slideshow_risk(shots)
    review, reasons = None, []
    if ctx.policy.auto:
        findings += q.check_picture_quality(risk, ctx.policy)
        findings += q.check_text_gate(ctx.read_json("text_gate.json", []))
        contact_sheet(ctx.path("picture.mp4"), ctx.path("review", "picture_sheet.jpg"))
        review = _review(ctx, Stage.B7E_EDIT_REVIEW)
    score = q.picture_score(risk, review)
    if ctx.policy.auto and score < ctx.policy.min_quality:
        reasons.append(f"picture scored {score}, under the channel's {ctx.policy.min_quality}")
    return _gate(ctx, Stage.B7_ANIMATIC_REVIEW, findings, score,
                 owners="studio-editor", reasons=reasons + ((review or {}).get("issues", [])
                                                           if review and not review["passed"] else []))


def b9_master_qc(ctx: Context) -> Path:
    spec = PlatformSpec.load(ctx.fmt.master)
    real = bool(ctx.providers.get("_real"))
    # Mock pictures are not 1080p; geometry is only meaningful for a real render.
    # A vertical master is posted as itself, so its music must be cleared wherever the channel posts.
    posts_to = ["youtube-long"] if spec.name == "youtube-long" else [p for p in ctx.policy.platforms
                                                                      if p != "youtube-long"]
    findings = check_master(ctx.path("master.mp4"), posts_to, ctx.read_json("music.json", None),
                            spec=spec if real else None)
    presenter = ctx.providers.get("presenter")     # Task 6: every weight a presenter clip can use
    findings += check_licences({**{k: v for k, v in ctx.fmt.providers.items()
                                   if k in ("image", "video", "hero_video", "depth", "tts", "align", "music",
                                            "lipsync")},
                                **(presenter.licences() if presenter is not None else {}),
                                **getattr(ctx.providers.get("video"), "licences", dict)()}
                               if real else {})
    disclosure = ctx.read_json("disclosure.json", None)
    findings += check_disclosure(disclosure, list(ctx.policy.platforms))
    if ctx.providers.get("_publish_real"):
        findings += check_real_media(disclosure)
    if (ctx.root / "captions.json").exists():
        findings += check_captions(ctx.read_json("captions.json"), spec)
    shots = ctx.read_json("shots.json", [])
    score, measured = q.master_measurements(
        ctx.read_json("voice_report.json", {}), q.mark_unmeasurable(ctx.read_json("lipsync.json", []), shots),
        ctx.read_json("identity.json", []), presenter_shots=sum(s.get("motion") == "presenter" for s in shots),
        real=real, policy=ctx.policy)
    reasons: list[str] = []
    if ctx.policy.auto:
        findings += measured + pol.check_promise(ctx.read_json("packaging.json"), ctx.read_json("script.json"))
        contact_sheet(ctx.path("master.mp4"), ctx.path("review", "master_sheet.jpg"))
        qc = _review(ctx, Stage.B9Q_QC_REVIEW)
        score = min(score, float(qc["score"]))
        if not qc["passed"]:
            reasons += qc.get("issues", [])[:3] or ["the QC review did not pass"]
        cp = _review(ctx, Stage.B9C_COMPLIANCE)
        if not cp["passed"]:
            reasons.append(f"compliance failed the master: {'; '.join(cp.get('issues', [])[:3])}")
        if score < ctx.policy.min_quality:
            reasons.append(f"master scored {score}, under the channel's {ctx.policy.min_quality}")
    return _gate(ctx, Stage.B9_MASTER_QC, findings, score,
                 owners="studio-qc,studio-compliance", reasons=reasons)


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


