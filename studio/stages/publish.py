"""B11: publish once per (episode, platform, file).

On an `auto` channel nothing here waits for a person, so every stop that a person used
to supply is a check instead: a paused channel, a vetoed or unopened lock, the veto
window after LOCK 3, and the publisher's plan (B10P). The AI disclosure is appended to
every caption in code, so no plan can leave it out.
"""

from __future__ import annotations

import time
from pathlib import Path

from studio.checks import check_real_media
from studio.core.cas import sha256_file
from studio.core.context import Context
from studio.core.errors import AwaitingAgent, GateBlocked
from studio.core.schemas import GATES, Stage

#: Caption limits per platform; the disclosure always survives the cut.
CAPTION_LIMIT = {"youtube-long": 5000, "youtube_shorts": 5000, "instagram_reels": 2200,
                 "facebook_reels": 2200, "tiktok": 2200, "linkedin": 3000}


def b11_distribute(ctx: Context) -> Path:
    """Publish once per (episode, platform, file). The posts table is checked before
    every upload and written only after a confirmed id, so a resumed or repeated run
    never double-publishes (REQ-046). A platform that fails does not stop the others;
    the step stays unfinished and the next walk retries only what is missing."""
    real = bool(ctx.providers.get("_publish_real"))
    _preflight(ctx, real)
    packaging = ctx.read_json("packaging.json")
    disclosure = ctx.read_json("disclosure.json", {})
    music = ctx.read_json("music.json", None)
    credit = f"\n\nMusic: {music['credit']}" if music and music.get("credit") else ""
    notice = ("Made with AI: picture and voice are generated "
              f"({', '.join(disclosure.get('models', []))}).{credit}")
    plan = _plan(ctx, packaging)

    pub = ctx.providers["publish"]
    publishers = ctx.providers.get("publishers", {})
    from studio.providers.mock import MockPublish
    drop = MockPublish(ctx.root / "drop") if real else pub
    wanted = set(ctx.policy.platforms) if ctx.policy.auto else None

    posted, failed, waiting = [], [], {}
    channel = ctx.policy.slug or ctx.root.parents[1].name

    def once(platform: str, video: Path, meta: dict, publisher) -> None:
        sha = sha256_file(video)
        ext = ctx.store.posted_id(ctx.episode_id, platform, sha)
        earlier = None if ext else ctx.store.slot_post(ctx.episode_id, platform, video.name)
        if earlier:
            # A re-cut never posts twice: the cut already live stands, and replacing it is
            # the operator's call on the platform itself.
            posted.append({"platform": platform, "file": video.name, "external_id": earlier,
                           "earlier_cut": True})
            return
        if not ext:
            if ctx.policy.auto:   # cadence: an unattended channel never posts in a burst
                slot = ctx.store.next_post_slot(channel, platform, ctx.policy.daily_caps.get(platform, 1),
                                                ctx.policy.min_gap_minutes)
                if slot:
                    waiting.setdefault(platform, [0, slot])[0] += 1
                    return
            try:
                ext = publisher.publish(video, meta)
            except Exception as exc:  # one platform's outage must not cost the others their post
                failed.append(f"{platform} {video.name}: {exc}")
                return
            ctx.store.record_post(ctx.episode_id, platform, sha, ext, slot=video.name)
        posted.append({"platform": platform, "file": video.name, "external_id": ext})

    # A vertical master has no long-form cut to post; it goes out as the verticals below.
    if ctx.fmt.master == "youtube-long" and (wanted is None or "youtube-long" in wanted):
        post = plan.get("youtube-long", {})
        once("youtube-long", ctx.path("master.mp4"),
             _meta(ctx, "youtube-long", post.get("title") or packaging["titles"][0],
                   post.get("caption") or f"{packaging['promise']}.", post.get("hashtags", []), notice),
             publishers.get("youtube-long", pub))
    for v in ctx.read_json("verticals.json"):
        for target, hook in v["hooks"].items():
            if wanted is not None and target not in wanted:
                continue
            post = plan.get(target, {})
            meta = _meta(ctx, target, post.get("title") or hook[:100], post.get("caption") or hook,
                         post.get("hashtags", []), notice)
            meta["hook"] = hook
            once(target, Path(v["file"]), meta, publishers.get(target, drop))
    ctx.write_json("posted.json", posted)
    if failed:
        raise GateBlocked(f"published {len(posted)}, {len(failed)} failed — run again to retry only those: "
                          + "; ".join(failed[:4]))
    if waiting:
        raise GateBlocked(f"scheduled: published {len(posted)}; waiting for the daily cap or spacing — "
                          + "; ".join(f"{p} {n} post(s), next slot {s}" for p, (n, s) in sorted(waiting.items()))
                          + " — a later run posts them")
    return ctx.path("posted.json")


def _preflight(ctx: Context, real: bool) -> None:
    channel = ctx.policy.slug or ctx.root.parents[1].name
    if ctx.store.channel_status(channel) == "paused":
        raise GateBlocked(f"channel {channel} is paused — `studio resume {channel}` to publish again")
    if real and ctx.auto_approve_as:
        raise GateBlocked("refusing a real publish on an --auto-approve run (CONSTITUTION §4)")
    # A real upload needs every lock opened by a person, or by the gates on a channel
    # whose policy lets them; a dev run's `auto:` decision never counts for one.
    shut = [GATES[s] for s in ctx.fmt.stages if s in GATES
            and not ctx.store.gate_is_open(ctx.episode_id, GATES[s], human_only=real,
                                           allow_gates=ctx.policy.auto)]
    if shut:
        vetoed = [g for g in shut if ctx.store.gate_vetoed(ctx.episode_id, g)]
        why = f"vetoed: {', '.join(vetoed)}; " if vetoed else ""
        raise GateBlocked(f"{why}{', '.join(shut)} not opened by a person"
                          + (" or the channel's gates" if ctx.policy.auto else "")
                          + (" (a decision made by --auto-approve does not count)" if real else "")
                          + f" — run `studio approve {ctx.episode_id} <gate> --as <name>` before publishing")
    if real:
        # F-4: a lock opened on a mock master still must not publish.
        placeholder = check_real_media(ctx.read_json("disclosure.json", None))
        if placeholder:
            raise GateBlocked("; ".join(str(f) for f in placeholder))
    if ctx.policy.auto and ctx.policy.veto_hours > 0:
        decision = ctx.store.gate_decision(ctx.episode_id, "LOCK3_MASTER")
        if decision and decision[0].startswith("gates:"):
            due = time.mktime(time.strptime(decision[1], "%Y-%m-%dT%H:%M:%S")) + ctx.policy.veto_hours * 3600
            if time.time() < due:
                raise GateBlocked(f"scheduled: publishes after {time.strftime('%Y-%m-%d %H:%M', time.localtime(due))}"
                                  f" — `studio veto {ctx.episode_id} --as <name>` stops it")


def _plan(ctx: Context, packaging: dict) -> dict:
    """The publisher's words per platform. A mock walk writes a stand-in; an agent
    walk on an `auto` channel waits for studio-publisher. A manual channel keeps the
    original captions and needs no plan."""
    if not ctx.policy.auto:
        return ctx.read_json("publish_plan.json", {}).get("posts", {})
    if ctx.text_mode != "agent":
        posts = {p: {"title": packaging["titles"][0][:100], "hashtags": [],
                     "caption": f"{packaging['promise']}. ({p.replace('_', ' ')})"}
                 for p in ctx.policy.platforms}
        ctx.write_json("publish_plan.json", {"posts": posts})
        return posts
    plan = ctx.read_json("publish_plan.json", None)
    if not plan:
        raise AwaitingAgent(Stage.B10P_PUBLISH_PLAN, "studio-publisher", ctx.episode_id)
    return plan["posts"]


def _source_list(sources: list[dict]) -> str:
    """The long-form description cites what the video stands on. Written in code, so a
    caption that says "sources below" is never left pointing at nothing."""
    lines = [f"- {x.get('publisher', '')}, {x.get('title', '')} ({x.get('year', 'n.d.')}): {x['url']}"
             for x in sources if x.get("url")]
    return "\n\nSources:\n" + "\n".join(lines) if lines else ""


def _meta(ctx: Context, platform: str, title: str, caption: str, hashtags: list[str], notice: str) -> dict:
    tags = " ".join(h if h.startswith("#") else f"#{h}" for h in hashtags)
    if platform == "youtube_shorts" and "#shorts" not in tags.lower():
        tags = f"{tags} #Shorts".strip()
    body = f"{caption}\n\n{tags}" if tags else caption
    if platform == "youtube-long":
        body += _source_list(ctx.read_json("sources.json", []))
    limit = CAPTION_LIMIT.get(platform, 2200) - len(notice) - 2
    text = f"{body[:limit]}\n\n{notice}"
    return {"title": title[:100], "description": text, "caption": text, "hashtags": hashtags,
            "privacy": ctx.policy.visibility, "synthetic": True}
