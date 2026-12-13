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
from studio.stages.growth import chapters, hook_findings, next_publish_at

#: Caption limits per platform; the disclosure always survives the cut.
CAPTION_LIMIT = {"youtube-long": 5000, "youtube_shorts": 5000, "instagram_reels": 2200,
                 "facebook_reels": 2200, "tiktok": 2200, "linkedin": 3000}
#: YouTube counts `snippet.tags` together: 500 characters, a tag with a space counted with its quotes.
TAGS_LIMIT = 500
#: A square or vertical upload up to three minutes long is a Short (YouTube Help 15424877).
SHORT_MAX_S = 180.0


def b11_distribute(ctx: Context) -> Path:
    """Publish once per (episode, platform, file). The posts table is checked before
    every upload and written only after a confirmed id, so a resumed or repeated run
    never double-publishes (REQ-046). A platform that fails does not stop the others;
    the step stays unfinished and the next walk retries only what is missing."""
    real = bool(ctx.providers.get("_publish_real"))
    _preflight(ctx, real)
    jobs, failed = publish_jobs(ctx, real)
    posted, waiting = [], {}
    channel = ctx.policy.slug or ctx.root.parents[1].name

    def once(platform: str, video: Path, meta: dict, publisher) -> None:
        sha = sha256_file(video)
        ext = ctx.store.posted_id(ctx.episode_id, platform, sha, real=real)
        earlier = None if ext else ctx.store.slot_post(ctx.episode_id, platform, video.name, real=real)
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
        posted.append({"platform": platform, "file": video.name, "external_id": ext, "sent": sent(meta)})

    for job in jobs:
        once(*job)
    ctx.write_json("posted.json", posted)
    if failed:
        raise GateBlocked(f"published {len(posted)}, {len(failed)} failed — run again to retry only those: "
                          + "; ".join(failed[:4]))
    if waiting:
        raise GateBlocked(f"scheduled: published {len(posted)}; waiting for the daily cap or spacing — "
                          + "; ".join(f"{p} {n} post(s), next slot {s}" for p, (n, s) in sorted(waiting.items()))
                          + " — a later run posts them")
    return ctx.path("posted.json")


def sent(meta: dict) -> dict:
    """What an upload asked the platform to hold, kept in posted.json for the readback."""
    keys = ("title", "description", "tags", "category_id", "language", "privacy", "synthetic",
            "made_for_kids", "thumbnail", "publish_at", "captions", "playlist")
    return {k: meta[k] for k in keys if k in meta}


def publish_jobs(ctx: Context, real: bool) -> tuple[list[tuple[str, Path, dict, object]], list[str]]:
    """Every (platform, file, metadata, publisher) this episode posts, and the reasons a wanted
    post cannot be made. Uploads nothing, so `studio publish --dry-run` shows the operator
    exactly what B11 would send."""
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
    wanted = set(ctx.policy.platforms) if ctx.policy.auto or ctx.policy.platforms_named else None

    jobs, failed = [], []
    # A vertical master has no long-form cut to post; it goes out as the verticals below.
    if ctx.fmt.master == "youtube-long" and (wanted is None or "youtube-long" in wanted):
        post = plan.get("youtube-long", {})
        marks, _ = chapters(ctx.read_json("vo_timeline.json", []), post.get("chapters", {}))
        meta = _meta(ctx, "youtube-long", post.get("title") or packaging["titles"][0],
                     post.get("caption") or f"{packaging['promise']}.", post.get("hashtags", []), notice,
                     post.get("tags"), marks)
        _extras(meta, ctx.root, ctx.root / "thumbnail.jpg", ctx.root / "picture_captioned.ass", post)
        jobs.append(("youtube-long", ctx.root / "master.mp4", meta, publishers.get("youtube-long", pub)))
    # A manual long-form channel that names its platforms posts only what a person watched: its
    # Short is the cut `studio short` made and the operator reviewed, never an auto-cut vertical.
    reviewed_short = (ctx.fmt.master == "youtube-long" and ctx.policy.platforms_named
                      and not ctx.policy.auto and "youtube_shorts" in (wanted or ()))
    if reviewed_short:
        short = ctx.root / "short" / "short.mp4"
        problem = short_problem(short)
        if problem:
            failed.append(f"youtube_shorts short.mp4: {problem}")
        else:
            post = plan.get("youtube_shorts", {})
            lines = ctx.read_json("short/short.json", {}).get("lines", [])
            title = post.get("title") or (lines[0] if lines else packaging["titles"][0])
            meta = _meta(ctx, "youtube_shorts", title, post.get("caption") or title,
                         post.get("hashtags", []), notice, post.get("tags"))
            _extras(meta, ctx.root, short.parent / "thumbnail.jpg", short.parent / "picture_captioned.ass", post)
            jobs.append(("youtube_shorts", short, meta, publishers.get("youtube_shorts", drop)))
    for v in ctx.read_json("verticals.json"):
        for target, hook in v["hooks"].items():
            if (wanted is not None and target not in wanted) or (reviewed_short and target == "youtube_shorts"):
                continue
            post = plan.get(target, {})
            meta = _meta(ctx, target, post.get("title") or hook[:100], post.get("caption") or hook,
                         post.get("hashtags", []), notice, post.get("tags"))
            meta["hook"] = hook
            jobs.append((target, Path(v["file"]), meta, publishers.get(target, drop)))
    return jobs, failed


def _extras(meta: dict, root: Path, thumb: Path, captions: Path, post: dict) -> None:
    """What `studio youtube-check` adds once the video has processed: the thumbnail, the
    caption track and the playlist. Recorded in the metadata so the readback knows."""
    if thumb.exists():
        meta["thumbnail"] = str(thumb)
    if captions.exists() and meta.get("language"):
        meta["captions"] = str(captions)
    if post.get("playlist"):
        meta["playlist"] = post["playlist"]


def advice(ctx: Context, jobs: list) -> list[str]:
    """What would help each post find its audience, for the operator to weigh before uploading.
    Never a block: a video without chapters still publishes."""
    from studio.checks.packaging import TITLE_SEARCH
    out = [f"hook: {f.detail}" for f in hook_findings(ctx.read_json("vo_timeline.json", []), "long")]
    for platform, video, meta, _ in jobs:
        if platform not in YOUTUBE:
            continue
        name = f"{platform} {video.name}"
        if len(meta["title"]) > TITLE_SEARCH:
            out.append(f"{name}: title is {len(meta['title'])} characters; search and phones show about "
                       f"{TITLE_SEARCH}, so the hook must sit in the first {TITLE_SEARCH}")
        for key, why in (("thumbnail", "a custom thumbnail (`studio thumbnail`)"),
                         ("captions", "a caption track (needs `language` in channel.yaml and the .ass)"),
                         ("playlist", "a playlist in the publish plan, so the next episode is offered")):
            if key not in meta:
                out.append(f"{name}: no {why}")
        if not meta.get("tags"):
            out.append(f"{name}: no tags")
        if platform == "youtube-long":
            plan = ctx.read_json("publish_plan.json", {}).get("posts", {}).get(platform, {})
            _, problems = chapters(ctx.read_json("vo_timeline.json", []), plan.get("chapters", {}))
            out += [f"{name}: chapters: {p}" for p in problems]
    if ctx.policy.visibility != "public":
        out.append(f"visibility is {ctx.policy.visibility}: nobody is recommended an {ctx.policy.visibility} "
                   "video; set `visibility: public` (and `publish_time`) when the channel is ready")
    return out


YOUTUBE = ("youtube-long", "youtube_shorts")


def short_problem(video: Path) -> str | None:
    """Why `video` would not be a YouTube Short: missing, wider than tall, or over three minutes."""
    if not video.exists():
        return (f"no reviewed short at {video} — cut one with `studio short --episode <id> --chunks …`, "
                "watch it, then publish again")
    from studio.render.assemble import probe
    info = probe(video)
    v = next((x for x in info["streams"] if x.get("codec_type") == "video"), None)
    if v is None:
        return f"{video.name} has no video stream"
    if v["width"] > v["height"]:
        return f"{video.name} is {v['width']}x{v['height']}; a Short is square or vertical"
    seconds = float(info["format"]["duration"])
    if seconds > SHORT_MAX_S:
        return f"{video.name} runs {seconds:.1f} s; a Short is at most {SHORT_MAX_S:.0f} s"
    return None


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


#: Source tiers that are the product's own private material (its repository, its internal
#: docs, the operator's own runs): research may stand on them, a public description never lists them.
PRIVATE_TIERS = ("product_source", "product_docs")


def _source_list(sources: list[dict]) -> str:
    """The long-form description cites what the video stands on. Written in code, so a
    caption that says "sources below" is never left pointing at nothing. Only public web
    sources are listed: a local file path or a private tier would publish what is not public."""
    lines = [f"- {x.get('publisher', '')}, {x.get('title', '')} ({x.get('year', 'n.d.')}): {x['url']}"
             for x in sources if str(x.get("url", "")).startswith(("https://", "http://"))
             and x.get("tier") not in PRIVATE_TIERS]
    return "\n\nSources:\n" + "\n".join(lines) if lines else ""


def api_tags(words: list[str]) -> list[str]:
    """YouTube's `snippet.tags` from plan tags or hashtags: no '#', no duplicates, none of the ones
    YouTube drops silently (one character, over 100) and at most 500 characters in all."""
    out, used, seen = [], 0, set()
    for w in words:
        tag = " ".join(str(w).lstrip("#").replace(",", " ").replace("<", " ").replace(">", " ").split())
        if not 2 <= len(tag) <= 100 or tag.lower() in seen:
            continue
        cost = len(tag) + (2 if " " in tag else 0) + (1 if out else 0)
        if used + cost > TAGS_LIMIT:
            break
        out.append(tag)
        seen.add(tag.lower())
        used += cost
    return out


def _meta(ctx: Context, platform: str, title: str, caption: str, hashtags: list[str], notice: str,
          api: list[str] | None = None, marks: str = "") -> dict:
    tags = " ".join(h if h.startswith("#") else f"#{h}" for h in hashtags)
    if platform == "youtube_shorts" and "#shorts" not in tags.lower():
        tags = f"{tags} #Shorts".strip()
    body = f"{caption}\n\n{marks}" if marks else caption
    body = f"{body}\n\n{tags}" if tags else body
    if platform == "youtube-long":
        body += _source_list(ctx.read_json("sources.json", []))
    limit = CAPTION_LIMIT.get(platform, 2200) - len(notice) - 2
    text = f"{body[:limit]}\n\n{notice}"
    meta = {"title": title[:100], "description": text, "caption": text, "hashtags": hashtags,
            "privacy": ctx.policy.visibility, "synthetic": True, "made_for_kids": False,
            "tags": api_tags(api or hashtags), "category_id": ctx.policy.category_id}
    if ctx.policy.language:
        meta["language"] = ctx.policy.language
    if ctx.policy.publish_time and platform in YOUTUBE:
        meta["publish_at"] = next_publish_at(ctx.policy.publish_time, ctx.policy.timezone)
    return meta


def readback_findings(sent: dict, item: dict) -> list[str]:
    """Where what YouTube holds differs from what B11 sent, one line each. Empty when it all
    stuck. containsSyntheticMedia is not here: videos.list does not return it."""
    sn, st = item.get("snippet", {}), item.get("status", {})
    norm = lambda x: "\n".join(line.rstrip() for line in str(x or "").replace("\r\n", "\n").strip().split("\n"))
    out = []
    pairs = [("title", sent.get("title"), sn.get("title")),
             ("description", norm(sent.get("description")), norm(sn.get("description"))),
             ("categoryId", sent.get("category_id"), sn.get("categoryId")),
             ("privacyStatus", sent.get("privacy"), st.get("privacyStatus"))]
    if sent.get("publish_at") and st.get("privacyStatus") == "private":
        # Scheduled: private until publishAt, then public with publishAt cleared.
        held = str(st.get("publishAt", "")).replace(".000Z", "Z")
        pairs.append(("publishAt", sent["publish_at"], held))
    if sent.get("language"):
        pairs += [("defaultLanguage", sent["language"], sn.get("defaultLanguage")),
                  ("defaultAudioLanguage", sent["language"], sn.get("defaultAudioLanguage"))]
    for name, want, got in pairs:
        if name == "privacyStatus" and sent.get("publish_at") and got in ("private", "public"):
            continue
        if want is not None and want != got:
            out.append(f"{name}: sent {want!r:.120}, YouTube holds {got!r:.120}")
    lost = [t for t in sent.get("tags", []) if t not in sn.get("tags", [])]
    if lost:
        out.append(f"tags YouTube dropped: {lost}")
    if st.get("selfDeclaredMadeForKids") or st.get("madeForKids"):
        out.append("made for kids is set; it was sent false")
    if st.get("uploadStatus") in ("failed", "rejected", "deleted"):
        out.append(f"upload {st['uploadStatus']}: {st.get('failureReason') or st.get('rejectionReason')}")
    return out
