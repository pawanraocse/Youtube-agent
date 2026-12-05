"""The `studio` CLI.

Every subcommand takes --json, because skills read its output and must not have to
parse prose. Nothing in here reasons; judgement lives in the Claude Code agents
that call these commands.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from studio.checks import Finding, check_cohort, check_licences
from studio.core import briefs, lessons
from studio.core.briefs import SPECS
from studio.core.cas import AssetStore
from studio.core.config import ROOT, ChannelPolicy, Format, Pack, PlatformSpec
from studio.core.schemas import GATES, ChartSpec, Stage
from studio.core.state import Store
from studio.pipeline import AwaitingAgent, Context, GateBlocked, run, step_hash

DB = ROOT / "data" / "studio.db"


def _providers(kind: str, fmt: Format, drop_dir: Path, platforms: tuple[str, ...] = (),
               presenter: str | None = None) -> dict:
    from studio.providers import build
    return build(kind, fmt, drop_dir, platforms, presenter)


def episode_paths(slug: str, season: int, number: int) -> tuple[str, str, Path]:
    """(episode id, series id, root). Season 1 keeps the original EPnn names, so
    every channel made before seasons existed resolves exactly as it did."""
    if season == 1:
        return (f"{slug}-EP{number:02d}", f"{slug}-s1",
                ROOT / "channels" / slug / "episodes" / f"EP{number:02d}")
    return (f"{slug}-S{season:02d}EP{number:02d}", f"{slug}-s{season}",
            ROOT / "channels" / slug / "episodes" / f"S{season:02d}EP{number:02d}")


def cmd_run(a: argparse.Namespace) -> int:
    slug = a.channel or _slug(a.topic)
    episode_id, series_id, ep_root = episode_paths(slug, a.season, a.episode)
    store = Store(DB)
    cas = AssetStore(ROOT / "data" / "assets", store.conn)
    fmt, pack = Format.load(a.format), Pack.load(a.pack)

    # A paused channel stays paused: `studio pause` is the operator's, not the run's.
    store.upsert_channel(id=slug, name=slug, pack=pack.name, format=fmt.name,
                         status=store.channel_status(slug) or "live")
    store.upsert_series(id=series_id, channel_id=slug, topic=a.topic)
    store.create_episode(episode_id, series_id, a.episode, a.topic)

    policy = ChannelPolicy.load(ROOT / "channels" / slug)
    fmt = policy.apply(fmt)      # a channel's opt-ins (hero_video), before anything renders with it
    ctx = Context(episode_id=episode_id, topic=a.topic, root=ep_root, store=store, cas=cas,
                  fmt=fmt, pack=pack,
                  providers=_providers(a.providers, fmt, ep_root / "drop", policy.platforms,
                                       policy.presenter_render),
                  auto_approve_as=a.auto_approve, policy=policy,
                  text_mode="mock" if a.providers == "mock" else "agent")
    if a.auto_approve and ctx.providers.get("_publish_real"):
        store.close()
        raise SystemExit("--auto-approve is refused with a real publish set (CONSTITUTION §4)")
    try:
        results = run(ctx)
    except AwaitingAgent as exc:
        _emit(a, {"ok": False, "episode": episode_id, "awaiting": exc.stage.value,
                  "agent": exc.agent, "state": store.episode_state(episode_id),
                  "next": f"studio brief --episode {episode_id} --stage {exc.stage.value} --json"})
        return 4
    except GateBlocked as exc:
        _emit(a, {"ok": False, "episode": episode_id,
                  "state": store.episode_state(episode_id), "blocked": str(exc)})
        return 2
    finally:
        store.close()

    payload = {
        "ok": True, "episode": episode_id, "root": str(ep_root),
        "ran": [s.value for s, skipped in results if not skipped],
        "skipped": [s.value for s, skipped in results if skipped],
        "master": str(ep_root / "master.mp4"),
        "verticals": len(json.loads((ep_root / "verticals.json").read_text()))
        if (ep_root / "verticals.json").exists() else 0,
    }
    _emit(a, payload)
    return 0


#: F-3: what the operator gives, as the studio-make skill's §1 table, in one place.
MAKE_KINDS = {
    "epic": ("character-narrative", "mythology"),        # an epic, myth, history or book
    "product": ("product-story", "product"),             # a feature of our own product
    "film": ("ai-film", "mythology"),                    # a short film idea with characters
    "data": ("data-explainer", "geography-economics"),   # a data or economics topic
    "talk": ("presenter", "general"),                    # an AI host explains any topic to camera
    "faceless": ("faceless", "general"),                 # a one-minute vertical story over AI stills
}


def cmd_make(a: argparse.Namespace) -> int:
    """F-3: one line from an idea to the first decision. The CLI cannot think, so it walks
    as far as determinism goes and stops where an agent or a person is owed something:
    exit 4 names the agent and the `brief` to hand it (the studio-make skill dispatches
    it), exit 2 names the lock. Re-running the same line resumes; nothing is redone."""
    fmt, pack = MAKE_KINDS[a.kind]
    return cmd_run(argparse.Namespace(
        json=a.json, topic=a.idea, channel=a.channel or _slug(a.idea), episode=a.episode, season=a.season,
        format=fmt, pack=pack, providers=a.providers, auto_approve=None))


SERIES_ARTEFACTS = {"A1": "demand.json", "A2": "sources.json", "A3": "series.json", "A4": "cast.json"}


def cmd_expand(a: argparse.Namespace) -> int:
    """Turn a pilot's series map into every episode of every season.

    Lane A runs once per series: the demand verdict, the sources, the season map
    and the cast belong to the series, not to an episode. Each new episode gets
    copies of those artefacts with their steps recorded, and an `episode.json`
    naming which entry of the map it is, so its B-lane brief knows its own promise.
    """
    store, ec, fmt, pack, root = _resolve(a.episode)
    try:
        series = json.loads((root / "series.json").read_text())
        made = []
        for entry in series["episodes"]:
            season, number = entry.get("season", 1), entry["number"]
            eid, sid, eroot = episode_paths(ec["channel_id"], season, number)
            store.upsert_series(id=sid, channel_id=ec["channel_id"], topic=ec["topic"])
            store.create_episode(eid, sid, number, ec["topic"])
            eroot.mkdir(parents=True, exist_ok=True)
            (eroot / "episode.json").write_text(json.dumps(entry, indent=2), encoding="utf-8")
            if eroot != root:
                for name in [*SERIES_ARTEFACTS.values(), "research.md"]:
                    if (root / name).exists():
                        (eroot / name).write_bytes((root / name).read_bytes())
            for stage_value, name in SERIES_ARTEFACTS.items():
                stage = Stage(stage_value)
                if stage in fmt.stages and (eroot / name).exists():
                    ihash = step_hash(ec["topic"], fmt.name, pack.name, stage)
                    if not store.completed(eid, stage, ihash):
                        with store.step(eid, stage, ihash) as holder:
                            holder[0] = str(eroot / name)
            made.append({"episode": eid, "season": season, "number": number,
                         "title": entry["title"], "root": str(eroot)})
        _emit(a, {"ok": True, "series": ec["topic"], "episodes": made})
        return 0
    finally:
        store.close()


def _resolve(episode: str) -> tuple[Store, dict, Format, Pack, Path]:
    """Everything a stage-scoped command needs, from an episode id alone."""
    store = Store(DB)
    ec = store.episode_context(episode)
    if ec is None:
        store.close()
        raise SystemExit(f"unknown episode {episode!r} — run `studio status` to list them")
    # The season lives in the series id (`<slug>-s<n>`, see episode_paths).
    _, _, tail = ec["series_id"].rpartition("-s")
    season = int(tail) if tail.isdigit() else 1
    root = episode_paths(ec["channel_id"], season, ec["number"])[2]
    # The channel's opt-ins, as `run` applies them: a brief and its checks must judge the
    # episode by the format it renders with (a raised hero budget, a chosen voice).
    fmt = ChannelPolicy.load(ROOT / "channels" / ec["channel_id"]).apply(Format.load(ec["format"]))
    return store, ec, fmt, Pack.load(ec["pack"]), root


def _spec(stage_value: str):
    try:
        stage = Stage(stage_value)
    except ValueError:
        raise SystemExit(f"no such stage {stage_value!r}")
    spec = SPECS.get(stage)
    if spec is None:
        raise SystemExit(f"{stage_value} is not agent-owned — "
                         f"agent stages are {', '.join(s.value for s in SPECS)}")
    return spec


def cmd_brief(a: argparse.Namespace) -> int:
    """Hand an agent everything it needs for one stage, and nothing else."""
    spec = _spec(a.stage)
    store, ec, fmt, pack, root = _resolve(a.episode)
    store.close()
    _emit(a, briefs.build(spec, topic=ec["topic"], root=root, fmt=fmt, pack=pack))
    return 0


def cmd_ingest(a: argparse.Namespace) -> int:
    """Take an agent's artefact, validate it, and record the step if it holds.

    A stage with findings is not recorded, so the resume rule leaves it undone and
    the agent is asked again with the specific failures rather than 'try harder'.
    """
    spec = _spec(a.stage)
    store, ec, fmt, pack, root = _resolve(a.episode)
    try:
        raw = json.loads(Path(a.input).read_text())
        data, findings = briefs.validate(spec, raw, root=root, fmt=fmt, pack=pack)
        if spec.stage is Stage.A1_VALIDATE:
            findings = _commission(store, a.episode, findings, data, a.auto_approve)
        if spec.stage is Stage.B4_SCRIPT_REVIEW and data is not None:
            findings = _escalate(store, a.episode, findings, data, pack)
        warnings = [str(f) for f in findings if f.warn]
        findings = [f for f in findings if not f.warn]
        if findings:
            _emit(a, {"ok": False, "stage": spec.stage.value, "recorded": False,
                      "findings": [str(f) for f in findings], "warnings": warnings})
            return 4
        out = root / spec.artefact
        text = json.dumps(data, indent=2)
        ihash = step_hash(ec["topic"], fmt.name, pack.name, spec.stage)
        prev = store.completed(a.episode, spec.stage, ihash) if spec.records_step else None
        unchanged = bool(prev) and Path(prev).is_file() and Path(prev).read_text(encoding="utf-8") == text
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        if spec.stage in briefs.REVIEW_DIMENSIONS:
            lessons.record(root, spec.stage.value, data["worst"])
        if spec.records_step:
            with store.step(a.episode, spec.stage, ihash) as holder:
                holder[0] = str(out)
        superseded = 0
        if spec.records_step and spec.stage in fmt.stages and not unchanged:
            # A step's identity does not hash its inputs, so everything built from the
            # previous artefact would still read as done: a changed storyboard would be
            # mastered from the old picture under the old LOCK 2 (EP02, 2026-11-29).
            # A byte-identical re-ingest changes nothing downstream, so its locks stand.
            later = fmt.stages[fmt.stages.index(spec.stage) + 1:]
            superseded = store.supersede(a.episode, [s.value for s in later],
                                         [GATES[s] for s in later if s in GATES])
        _emit(a, {"ok": True, "stage": spec.stage.value, "artefact": str(out),
                  "recorded": spec.records_step, "superseded_steps": superseded, "warnings": warnings,
                  "computed": {k: data[k] for k in ("niche_score", "revenue_per_gpu_hour")}
                  if spec.stage is Stage.A1_VALIDATE else {}})
        return 0
    finally:
        store.close()


COMMISSION = "A1_COMMISSION"


def _commission(store: Store, episode: str, findings: list, data: dict | None,
                dev_name: str | None) -> list:
    """The revenue floor is advice an operator may overrule for a piece they want
    made anyway (a film, a gift, a portfolio piece). Rights findings are never
    overruled: they protect the channel, not the forecast. The decision is a lock
    like any other, opened only by `studio approve <ep> A1_COMMISSION --as <name>`,
    or by --auto-approve on a dev run."""
    floor = [f for f in findings if f.check == "score" and "below" in f.detail]
    if not floor:
        return findings
    if not store.gate_is_open(episode, COMMISSION):
        it = store.gate_iterations(episode, COMMISSION) + 1
        store.record_gate(episode, COMMISSION, it,
                          {"total": (data or {}).get("revenue_per_gpu_hour"),
                           "findings": [str(f) for f in floor]},
                          decided_by=f"auto:{dev_name}" if dev_name else None)
    if store.gate_is_open(episode, COMMISSION):
        return [f for f in findings if f not in floor]
    return findings + [Finding("score", f"to make it anyway, the operator runs "
                                     f"`studio approve {episode} {COMMISSION} --as <name>`")]


CRITIQUE = "B4_CRITIQUE"


def _escalate(store: Store, episode: str, findings: list, data: dict, pack: Pack) -> list:
    """Every critique is recorded, so the score trend is visible. Below the rubric's
    iteration cap a failing score sends the script back to the writer; at the cap it
    goes to a human instead of looping. The critique is then accepted marked
    `escalated` with its trend, and LOCK 1 — which only a person opens — decides.
    Rubric-shape findings are never escalated: a malformed critique is not a score."""
    below = [f for f in findings if f.check == "score"]
    if len(below) != len(findings):
        return findings          # malformed or stale: not a score, and not an attempt
    store.record_gate(episode, CRITIQUE, store.gate_iterations(episode, CRITIQUE) + 1,
                      {"total": data.get("total")}, decided_by=None)
    if not below:
        return findings
    cap = int(pack.rubric().get("max_iterations", 3))
    # Counted by the store, never from the critique's own `iteration` field: the
    # agent being capped must not be able to declare itself at the cap.
    attempts = store.gate_iterations(episode, CRITIQUE)
    if attempts < cap:
        return findings
    data["escalated"] = True
    data["trend"] = store.gate_trend(episode, CRITIQUE)
    return []


def cmd_render_chart(a: argparse.Namespace) -> int:
    """Render one chart spec to a clip, so an agent or a person can see a chart
    before it is placed in a shot list."""
    try:
        spec = ChartSpec.model_validate_json(Path(a.input).read_text())
    except ValidationError as exc:
        _emit(a, {"ok": False, "findings": [
            f"{'.'.join(str(p) for p in e['loc']) or '<root>'}: {e['msg']}" for e in exc.errors()]})
        return 4
    from studio.render.charts import render_chart   # matplotlib is slow to import
    plat = PlatformSpec.load(a.platform)
    out = render_chart(spec, Path(a.out), duration_ms=a.duration_ms, width=plat.width,
                       height=plat.height, safe_area=plat.caption_safe_area)
    _emit(a, {"ok": True, "out": str(out), "platform": plat.name,
              "width": plat.width, "height": plat.height, "duration_ms": a.duration_ms})
    return 0


def cmd_status(a: argparse.Namespace) -> int:
    store = Store(DB)
    eps = store.list_episodes()
    out = []
    for e in eps:
        steps = store.episode_steps(e["id"])
        out.append({
            "episode": e["id"], "state": e["state"], "updated": e["updated_at"],
            "wall_seconds": round(sum(s["wall_seconds"] or 0 for s in steps), 2),
            "blocked": [s["stage"] for s in steps if s["status"] == "blocked"],
            "failed": [s["stage"] for s in steps if s["status"] == "failed"],
        })
    store.close()
    _emit(a, {"episodes": out})
    return 0


def cmd_approve(a: argparse.Namespace) -> int:
    """Records the human decision that opens a lock. No agent can call this path."""
    store = Store(DB)
    it = store.gate_iterations(a.episode, a.gate)
    if it == 0:
        store.close()
        _emit(a, {"ok": False, "error": f"no {a.gate} scores recorded for {a.episode}"})
        return 1
    store.record_gate(a.episode, a.gate, it + 1, {"total": None, "manual": True},
                      decided_by=a.as_, notes=a.note or "")
    store.close()
    _emit(a, {"ok": True, "episode": a.episode, "gate": a.gate, "decided_by": a.as_})
    return 0


def cmd_cast_attest(a: argparse.Namespace) -> int:
    """A person's sign-off that a character's portrait resembles no real person. No agent
    calls this path: the autopilot skill is told never to."""
    from studio.core.likeness import attest
    char_dir = ROOT / "channels" / a.channel / "characters" / a.character
    refs = sorted(char_dir.glob("ref-*.png"), key=lambda p: p.stat().st_mtime)
    ref = Path(a.ref) if a.ref else (refs[-1] if refs else None)
    if ref is None or not ref.exists():
        _emit(a, {"ok": False, "error": f"no reference portrait in {char_dir}; render B6 first"})
        return 1
    _emit(a, {"ok": True, "character": a.character, **attest(ref, a.as_, a.note), "ref": str(ref)})
    return 0


def cmd_redo(a: argparse.Namespace) -> int:
    """Re-run an episode from one stage on: after a rejected picture, a changed
    storyboard or a fixed renderer. Later locks need a person again; files are
    kept, and content addressing reuses every still and clip whose inputs did not
    change."""
    store, ec, fmt, pack, root = _resolve(a.episode)
    try:
        stage = Stage(a.from_)
        if stage not in fmt.stages:
            raise SystemExit(f"{a.from_} is not a stage of format {fmt.name}")
        later = fmt.stages[fmt.stages.index(stage):]
        gates = [GATES[s] for s in later if s in GATES]
        n = store.supersede(a.episode, [s.value for s in later], gates)
        _emit(a, {"ok": True, "episode": a.episode, "superseded_steps": n,
                  "stages": [s.value for s in later], "locks_reset": gates})
        return 0
    finally:
        store.close()


AUDITION_TEXT = ("In the year 1499, the river rose for forty days. Nobody in the village "
                 "had seen anything like it, and nobody was ready.")


def cmd_audition(a: argparse.Namespace) -> int:
    """REQ-019: the same passage in each candidate voice, so the operator chooses by
    ear before a character's voice is fixed in cast.json. Files only; no decision
    is recorded here — the choice is the operator's."""
    from studio.providers import build
    from studio.text.normalise import to_spoken
    fmt = Format.load(a.format)
    tts = build(a.providers, fmt, Path(a.out))["tts"]
    known = briefs._tts_voices(fmt)
    if a.all:
        if not known:
            _emit(a, {"ok": False, "error": "--all needs the Kokoro voices; load the weights first"})
            return 1
        voices = sorted(known)
    else:
        voices = [v.strip() for v in (a.voices or "").split(",") if v.strip()]
        if not voices:
            _emit(a, {"ok": False, "error": "name voices with --voices, or pass --all"})
            return 1
    unknown = [v for v in voices if known is not None and v not in known]
    if unknown:
        _emit(a, {"ok": False, "error": f"unknown voices {unknown}"})
        return 1
    text = to_spoken(a.text or AUDITION_TEXT)
    out = Path(a.out)
    files = {v: str(tts.speak(text, out / f"audition-{v}.wav", voice=v)) for v in voices}
    result = {"ok": True, "text": text, "files": files}
    if a.all:
        from studio.providers.kokoro import write_voice_index
        result["index"] = str(write_voice_index(files, out))
    _emit(a, result)
    return 0


def cmd_youtube_auth(a: argparse.Namespace) -> int:
    """Loopback OAuth: prints the consent URL, waits for Google's redirect on
    localhost, and stores the refresh token. Run by the operator, once."""
    import http.server
    import urllib.parse
    from studio.providers.youtube import consent_url, exchange_code
    base = ROOT / "data" / "youtube"
    secrets = base / "client_secret.json"
    if not secrets.exists():
        raise SystemExit(f"save a Desktop-app OAuth client JSON at {secrets} first")
    d = json.loads(secrets.read_text())
    client = d.get("installed") or d.get("web") or d
    redirect = f"http://localhost:{a.port}/"
    got: dict = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            got.update(urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Authorised. You can close this tab.")

        def log_message(self, *args):
            pass

    print(f"Open this URL, sign in to the channel's account and allow upload:\n{consent_url(client, redirect)}")
    with http.server.HTTPServer(("localhost", a.port), Handler) as srv:
        while "code" not in got and "error" not in got:
            srv.handle_request()
    if "error" in got:
        raise SystemExit(f"consent refused: {got['error'][0]}")
    tok = exchange_code(client, got["code"][0], redirect)
    (base / "token.json").write_text(json.dumps(tok), encoding="utf-8")
    _emit(a, {"ok": True, "token": str(base / "token.json")})
    return 0


def cmd_licence_audit(a: argparse.Namespace) -> int:
    from studio.doctor import MEDIA_ROLES
    fmt = Format.load(a.format)
    findings = check_licences({k: v for k, v in fmt.providers.items() if k in MEDIA_ROLES})
    _emit(a, {"ok": not findings, "format": fmt.name,
              "findings": [str(f) for f in findings]})
    return 0 if not findings else 3


def cmd_music_check(a: argparse.Namespace) -> int:
    from studio.providers import MUSIC_LIBRARY
    from studio.providers.music import validate_manifest
    from studio.render import sfx
    manifest = Path(a.manifest) if a.manifest else (sfx.SFX_LIBRARY if a.sfx else MUSIC_LIBRARY)
    problems = (sfx.validate if a.sfx else validate_manifest)(manifest)
    tracks = (len(json.loads(manifest.read_text()).get("sfx" if a.sfx else "tracks", []))
              if manifest.exists() else 0)
    _emit(a, {"ok": not problems, "manifest": str(manifest), "tracks": tracks, "problems": problems})
    return 0 if not problems else 3


def cmd_check_cohort(a: argparse.Namespace) -> int:
    rows = json.loads(Path(a.input).read_text())
    _emit(a, {"verdicts": check_cohort(rows)})
    return 0


def cmd_doctor(a: argparse.Namespace) -> int:
    from studio.doctor import run_doctor
    platforms = ChannelPolicy.load(ROOT / "channels" / a.channel).platforms if a.channel else ()
    checks = run_doctor(Format.load(a.format), live=a.live, platforms=platforms)
    ok = all(c.ok for c in checks)
    _emit(a, {"ok": ok, "format": a.format, "checks": [str(c) for c in checks]})
    return 0 if ok else 3


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in text.lower()).strip("-")[:40]


def _emit(a: argparse.Namespace, payload: dict) -> None:
    if getattr(a, "json", False):
        print(json.dumps(payload, indent=2))
        return
    for k, v in payload.items():
        print(f"{k}: {v}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="studio", description="Multi-channel AI video studio")
    p.add_argument("--json", action="store_true", help="machine-readable output for skills")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="walk an episode through its format's stage list")
    r.add_argument("--topic", required=True)
    r.add_argument("--channel")
    r.add_argument("--episode", type=int, default=1)
    r.add_argument("--season", type=int, default=1)
    r.add_argument("--format", default="data-explainer")
    r.add_argument("--pack", default="geography-economics")
    r.add_argument("--providers", default="mock")
    r.add_argument("--auto-approve", metavar="NAME",
                   help="mock/dev only: record locks as decided by NAME")
    r.set_defaults(fn=cmd_run)

    mk = sub.add_parser("make", help="one idea to the first decision: picks format and pack, then runs")
    mk.add_argument("idea", help='e.g. "Ramayana" or "gst-buddy invoice matching"')
    mk.add_argument("--kind", required=True, choices=sorted(MAKE_KINDS),
                    help="epic: myth/history/book; product: our product; film: short film; data: economics; "
                         "talk: an AI host on any topic; faceless: a one-minute vertical story short")
    mk.add_argument("--channel", help="slug kept for the whole series; default from the idea")
    mk.add_argument("--episode", type=int, default=1)
    mk.add_argument("--season", type=int, default=1)
    mk.add_argument("--providers", default="local", help="local renders; youtube also publishes after LOCK 3")
    mk.set_defaults(fn=cmd_make)

    b = sub.add_parser("brief", help="what an agent needs to do one stage")
    b.add_argument("--episode", required=True)
    b.add_argument("--stage", required=True)
    b.set_defaults(fn=cmd_brief)

    ing = sub.add_parser("ingest", help="validate an agent's artefact and record the step")
    ing.add_argument("--episode", required=True)
    ing.add_argument("--stage", required=True)
    ing.add_argument("--input", required=True)
    ing.add_argument("--auto-approve", metavar="NAME",
                     help="dev runs only: commission a below-floor A1 under this name")
    ing.set_defaults(fn=cmd_ingest)

    rc = sub.add_parser("render-chart", help="render one chart spec to an MP4")
    rc.add_argument("--input", required=True)
    rc.add_argument("--out", required=True)
    rc.add_argument("--duration-ms", type=int, default=4000)
    rc.add_argument("--platform", default="youtube-long")
    rc.set_defaults(fn=cmd_render_chart)

    ex = sub.add_parser("expand", help="create every season and episode from a pilot's series map")
    ex.add_argument("--episode", required=True, help="the pilot episode id whose A-lane is done")
    ex.set_defaults(fn=cmd_expand)

    ya = sub.add_parser("youtube-auth", help="one-time OAuth consent for uploads (operator only)")
    ya.add_argument("--port", type=int, default=8765)
    ya.set_defaults(fn=cmd_youtube_auth)

    s = sub.add_parser("status", help="where every episode is")
    s.set_defaults(fn=cmd_status)

    au = sub.add_parser("audition", help="one passage in several voices, to choose by ear")
    au.add_argument("--voices", default=None, help="comma-separated voice ids")
    au.add_argument("--all", action="store_true", help="every Kokoro voice, with an index page (A-1)")
    au.add_argument("--text", default=None)
    au.add_argument("--format", default="character-narrative")
    au.add_argument("--providers", default="local")
    au.add_argument("--out", default=str(ROOT / "data" / "auditions"))
    au.set_defaults(fn=cmd_audition)

    rd = sub.add_parser("redo", help="re-run an episode from a stage on; later locks need a person again")
    rd.add_argument("--episode", required=True)
    rd.add_argument("--from", dest="from_", required=True, metavar="STAGE")
    rd.set_defaults(fn=cmd_redo)

    ap = sub.add_parser("approve", help="record the human decision that opens a lock")
    ap.add_argument("episode")
    ap.add_argument("gate")
    ap.add_argument("--as", dest="as_", required=True)
    ap.add_argument("--note", default="")
    ap.set_defaults(fn=cmd_approve)

    ca = sub.add_parser("cast-attest", help="sign off, after looking, that a character's portrait "
                                             "resembles no real person (operator only)")
    ca.add_argument("--channel", required=True)
    ca.add_argument("--character", required=True)
    ca.add_argument("--as", dest="as_", required=True)
    ca.add_argument("--ref", help="the portrait to sign; default the newest ref-*.png")
    ca.add_argument("--note", default="")
    ca.set_defaults(fn=cmd_cast_attest)

    la = sub.add_parser("licence-audit", help="fail if any non-commercial weight is reachable")
    la.add_argument("--format", default="data-explainer")
    la.set_defaults(fn=cmd_licence_audit)

    mc = sub.add_parser("music-check", help="validate every track in the music (A-2) or sfx (A-4) library")
    mc.add_argument("--sfx", action="store_true", help="check sfx/manifest.json instead")
    mc.add_argument("--manifest", default=None, help="default: music/manifest.json or sfx/manifest.json")
    mc.set_defaults(fn=cmd_music_check)

    cc = sub.add_parser("check-cohort", help="ninety-day keep/extend/kill verdicts")
    cc.add_argument("--input", required=True)
    cc.set_defaults(fn=cmd_check_cohort)

    dr = sub.add_parser("doctor", help="is this machine ready to make and publish")
    dr.add_argument("--format", default="data-explainer")
    dr.add_argument("--channel", help="also check the token of every platform this channel posts to")
    dr.add_argument("--live", action="store_true",
                    help="load each model once, make a voice line and clips, read the channel; uploads nothing")
    dr.set_defaults(fn=cmd_doctor)

    from studio.autopilot import register
    register(sub)

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
