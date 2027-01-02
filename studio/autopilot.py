"""The operator's side of an autonomous channel: a topic goes in, a report comes out.

Deterministic like the rest of the CLI. The thinking is the studio-autopilot skill's,
run by `scripts/autopilot.sh` on a timer; it calls these commands to know what to make
next and to record what happened. The operator's own levers are here too: pause and
resume a channel, veto a master in its window, and read the report.

Backlog: `channels/<slug>/backlog.json`, a list of
{id, topic, kind, status: queued|running|done|refused|failed, episode, added, note}.
One item runs at a time per channel, so a tick that finds one running resumes it.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import time
from pathlib import Path

from studio.core.state import Store

STATUSES = ("queued", "running", "done", "refused", "failed")


def _cli():
    from studio import __main__ as cli   # read at call time: tests point ROOT and DB elsewhere
    return cli


def _backlog_path(slug: str) -> Path:
    return _cli().ROOT / "channels" / slug / "backlog.json"


def load_backlog(slug: str) -> list[dict]:
    p = _backlog_path(slug)
    return json.loads(p.read_text()) if p.exists() else []


def _save(slug: str, items: list[dict]) -> None:
    p = _backlog_path(slug)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(items, indent=2), encoding="utf-8")


def _next_episode(slug: str, items: list[dict]) -> int:
    root = _cli().ROOT / "channels" / slug / "episodes"
    used = {int(m.group(1)) for p in (root.iterdir() if root.exists() else [])
            if (m := re.fullmatch(r"EP(\d+)", p.name))}
    used |= {i["episode"] for i in items if i.get("episode")}
    return max(used, default=0) + 1


def cmd_backlog(a: argparse.Namespace) -> int:
    cli = _cli()
    items = load_backlog(a.channel)
    policy = _policy(a.channel)
    kind = a.kind or policy.kind
    if a.action == "add":
        if not a.topic:
            raise SystemExit("backlog add needs a topic")
        if not kind:
            raise SystemExit("backlog add needs --kind, or a `kind:` in the channel's channel.yaml")
        a.kind = kind
        if a.kind not in cli.MAKE_KINDS:
            raise SystemExit(f"kind {a.kind!r} is unknown — choose from {', '.join(sorted(cli.MAKE_KINDS))}")
        item = {"id": f"{len(items) + 1:03d}", "topic": a.topic.strip(), "kind": a.kind, "status": "queued",
                "episode": None, "added": time.strftime("%Y-%m-%dT%H:%M:%S"), "note": ""}
        items.append(item)
        _save(a.channel, items)
        cli._emit(a, {"ok": True, "channel": a.channel, "item": item})
        return 0
    if a.action == "next":
        item = next((i for i in items if i["status"] == "running"), None)
        if item is None:
            item = next((i for i in items if i["status"] == "queued"), None)
            if item is None:
                cli._emit(a, {"ok": True, "channel": a.channel, "item": None, **_refill(a.channel, policy, kind, items)})
                return 0
            item.update(status="running", episode=_next_episode(a.channel, items))
            _save(a.channel, items)
        cli._emit(a, {"ok": True, "channel": a.channel, "item": item,
                      "make": ["studio", "make", item["topic"], "--kind", item["kind"], "--channel", a.channel,
                               "--episode", str(item["episode"])]})
        return 0
    if a.action == "done":
        item = next((i for i in items if i["id"] == a.id), None)
        if item is None:
            raise SystemExit(f"no backlog item {a.id!r} on {a.channel}")
        if a.status not in STATUSES[2:]:
            raise SystemExit(f"status must be one of {', '.join(STATUSES[2:])}")
        item.update(status=a.status, note=a.note or item.get("note", ""))
        _save(a.channel, items)
        cli._emit(a, {"ok": True, "channel": a.channel, "item": item})
        return 0
    cli._emit(a, {"ok": True, "channel": a.channel, "items": items, "niche": policy.niche})
    return 0


#: Topics a series asks its producer for when its backlog runs dry: enough for a few ticks.
REFILL = 3


def _policy(slug: str):
    from studio.core.config import ChannelPolicy
    return ChannelPolicy.load(_cli().ROOT / "channels" / slug)


def _refill(slug: str, policy, kind: str, items: list[dict]) -> dict:
    """A series (channel.yaml `niche`) never runs dry: with nothing queued, the tick asks
    studio-producer for new topics in the niche and adds them. Topics are judgement, so the
    CLI only says what to ask for and how to record the answer; it never invents one."""
    if not policy.niche:
        return {}
    return {"refill": {
        "agent": "studio-producer", "niche": policy.niche, "kind": kind, "count": REFILL,
        "ask": (f"Propose {REFILL} new topics for the series niche \"{policy.niche}\". Each is one specific "
                "story that fits a one-minute vertical video, is safe to monetise, and repeats none of "
                "the topics already made. Reply with the topics only, one per line."),
        "already_made": [i["topic"] for i in items],
        "add": ["studio", "backlog", "add", "<topic>", "--channel", slug, "--kind", kind]}}


def cmd_pause(a: argparse.Namespace) -> int:
    cli = _cli()
    store = Store(cli.DB)
    try:
        changed = store.set_channel_status(a.channel, "paused" if a.cmd == "pause" else "live")
    finally:
        store.close()
    if not changed:
        cli._emit(a, {"ok": False, "error": f"no channel {a.channel!r} — it is created by its first run"})
        return 1
    cli._emit(a, {"ok": True, "channel": a.channel, "status": "paused" if a.cmd == "pause" else "live"})
    return 0


def cmd_veto(a: argparse.Namespace) -> int:
    """The operator stops a lock the gates opened. A person can still approve it later."""
    cli = _cli()
    store = Store(cli.DB)
    try:
        if store.gate_iterations(a.episode, a.gate) == 0:
            cli._emit(a, {"ok": False, "error": f"no {a.gate} recorded for {a.episode}"})
            return 1
        posted = store.episode_posts(a.episode)
        store.veto(a.episode, a.gate, a.as_, a.note or "")
    finally:
        store.close()
    cli._emit(a, {"ok": True, "episode": a.episode, "gate": a.gate, "vetoed_by": a.as_,
                  "already_posted": [r["platform"] for r in posted]})
    return 0


def report(store: Store, root: Path, channel: str | None) -> dict:
    eps = store.list_episodes(channel)
    out = []
    for e in eps:
        gates = {}
        for g in ("LOCK1_SCRIPT", "LOCK2_PICTURE", "LOCK3_MASTER"):
            row = store.latest_gate(e["id"], g)
            if row:
                score = json.loads(row[0] or "{}")
                gates[g] = {"score": score.get("total"), "decided_by": row[1],
                            "findings": score.get("findings", [])[:3], "reasons": score.get("reasons", [])[:3]}
        posts = store.episode_posts(e["id"])
        out.append({"episode": e["id"], "channel": e["channel_id"], "topic": e["promise"], "state": e["state"],
                    "updated": e["updated_at"], "gates": gates, "posts": posts,
                    "status": store.channel_status(e["channel_id"])})
    return {"generated": time.strftime("%Y-%m-%dT%H:%M:%S"), "channel": channel, "episodes": out}


def render_html(rep: dict) -> str:
    esc = html.escape
    rows = []
    for e in rep["episodes"]:
        gates = "<br>".join(f"{esc(g)}: {esc(str(v['score']))} · {esc(str(v['decided_by'] or 'waiting'))}"
                            + "".join(f"<div class=f>{esc(x)}</div>" for x in v["findings"] + v["reasons"])
                            for g, v in e["gates"].items())
        posts = "<br>".join(f"{esc(p['platform'])}: {esc(str(p['external_id']))}"
                            + (f" · {p['views']} views" if p.get("views") is not None else "") for p in e["posts"])
        rows.append(f"<tr><td>{esc(e['episode'])}<div class=f>{esc(e['topic'] or '')}</div></td>"
                    f"<td>{esc(e['state'])}</td><td>{gates}</td><td>{posts or '—'}</td></tr>")
    return ("<!doctype html><meta charset=utf-8><title>Studio report</title>"
            "<style>body{font:14px system-ui;margin:16px;background:#fff;color:#222}"
            "table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #ddd;padding:6px;"
            "vertical-align:top;text-align:left}.f{color:#a33;font-size:12px}</style>"
            f"<h1>Studio report</h1><p>{esc(rep['generated'])} · {esc(rep['channel'] or 'all channels')}</p>"
            "<table><tr><th>Episode</th><th>State</th><th>Locks</th><th>Posts</th></tr>"
            + "".join(rows) + "</table>")


def cmd_report(a: argparse.Namespace) -> int:
    cli = _cli()
    store = Store(cli.DB)
    try:
        rep = report(store, cli.ROOT, a.channel)
    finally:
        store.close()
    out = cli.ROOT / "data" / "reports"
    out.mkdir(parents=True, exist_ok=True)
    name = a.channel or "all"
    (out / f"{name}.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    (out / f"{name}.html").write_text(render_html(rep), encoding="utf-8")
    cli._emit(a, {"ok": True, "html": str(out / f"{name}.html"), "episodes": len(rep["episodes"]),
                  "report": rep if a.json else None})
    return 0


#: Comments are read only for posts this recent; older ones rarely get new ones.
COMMENT_DAYS = 14
YOUTUBE = ("youtube-long", "youtube_shorts")


def _all_publishers(root: Path) -> dict:
    from studio.core.config import PLATFORMS
    from studio.providers import social_publishers
    from studio.providers.youtube import YouTubePublish
    base = root / "data"
    pubs = social_publishers(PLATFORMS, base)
    pubs["youtube"] = YouTubePublish(base / "youtube" / "client_secret.json", base / "youtube" / "token.json")
    return pubs


def cmd_metrics(a: argparse.Namespace, publishers: dict | None = None) -> int:
    """Counts and recent comments for every real post on every platform. Views go to the
    posts table for the report; everything goes to `data/metrics/latest.json` for the
    studio-analyst. Comments are read, never answered. A platform that fails is named in
    `errors` and the others are still read."""
    cli = _cli()
    store = Store(cli.DB)
    out, errors, views = [], {}, []
    try:
        rows = store.live_posts()
        if publishers is None:
            publishers = _all_publishers(cli.ROOT)
        groups: dict[str, list[dict]] = {}
        for r in rows:
            groups.setdefault("youtube" if r["platform"] in YOUTUBE else r["platform"], []).append(r)
        since = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - COMMENT_DAYS * 86400))
        for key, posts in groups.items():
            pub = publishers.get(key)
            if pub is None:
                errors[key] = "no publisher configured"
                continue
            try:
                stats = pub.insights(list(dict.fromkeys(p["external_id"] for p in posts)))
            except Exception as exc:  # one platform's outage must not hide the others' numbers
                errors[key], stats = str(exc), {}
            for p in posts:
                m = stats.get(p["external_id"], {})
                if m.get("views") is not None:
                    views.append((p["platform"], p["external_id"], int(m["views"])))
                comments = []
                if key not in errors and (p["posted_at"] or "") >= since:
                    try:
                        comments = pub.comments(p["external_id"])
                    except Exception as exc:  # comments are optional reading; the counts stand
                        errors[key] = f"comments: {exc}"
                out.append({**p, "metrics": m, "comments": comments})
        store.set_post_views(views)
    finally:
        store.close()
    dest = cli.ROOT / "data" / "metrics"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "latest.json").write_text(json.dumps({"generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                                  "posts": out, "errors": errors}, indent=2), encoding="utf-8")
    cli._emit(a, {"ok": not errors, "posts": len(out), "file": str(dest / "latest.json"), "errors": errors})
    return 1 if errors else 0


def register(sub) -> None:
    bl = sub.add_parser("backlog", help="topics waiting for an autonomous channel")
    bl.add_argument("action", choices=("add", "next", "done", "list"))
    bl.add_argument("topic", nargs="?", help="for add: the topic, in your own words")
    bl.add_argument("--channel", required=True)
    bl.add_argument("--kind", default=None,
                    help="for add: a `studio make` kind (default: channel.yaml `kind`, else talk)")
    bl.add_argument("--id", help="for done: the item id")
    bl.add_argument("--status", default="done", help="for done: done, refused or failed")
    bl.add_argument("--note", default="")
    bl.set_defaults(fn=cmd_backlog)

    for name, what in (("pause", "stop a channel publishing; runs still render"),
                       ("resume", "let a paused channel publish again")):
        pp = sub.add_parser(name, help=what)
        pp.add_argument("channel")
        pp.set_defaults(fn=cmd_pause)

    vt = sub.add_parser("veto", help="stop a lock the gates opened (default LOCK3_MASTER, before it publishes)")
    vt.add_argument("episode")
    vt.add_argument("--gate", default="LOCK3_MASTER")
    vt.add_argument("--as", dest="as_", required=True)
    vt.add_argument("--note", default="")
    vt.set_defaults(fn=cmd_veto)

    rp = sub.add_parser("report", help="every episode's locks and posts, as HTML and JSON")
    rp.add_argument("--channel")
    rp.set_defaults(fn=cmd_report)

    mt = sub.add_parser("metrics", help="pull counts and recent comments from every platform")
    mt.set_defaults(fn=cmd_metrics)
