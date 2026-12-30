"""Reference videos for the motion format (F3, docs/video-quality/15-REFERENCE-STYLE.md).

A reference is a public video whose style a channel wants to learn: its pacing, captions, type,
colour and sound. It is studied, never reused. No frame, clip, sound, font or logo of one ever
reaches a render, so its media is kept only for analysis, under `data/references/<slug>/`, which
is never committed or published.

Registry: `channels/<slug>/references.json`, a list of
{id, platform, url, file, source: link|file|search, analysis, added, note}.

How each platform's reference is studied:

- **YouTube:** never downloaded. R1 reads its storyboard frames and its transcript.
- **Instagram, Facebook, TikTok:** the public MP4 the platform serves for the post, fetched once
  for analysis. The CLI cannot search or read a page (no network reasoning in code), so the agent
  finds that MP4 address through its tools and passes it as `--media-url`.
- **A file the operator supplies:** copied into the media folder.

`refs find` writes the brief for studio-researcher, who searches the four platforms and writes
candidates; `refs ingest` validates and ranks them; the operator picks with `refs add --pick N`.
`refs measure`, `refs study`, `refs style` and `refs sample` are R1 and LOCK 0 (studio/style.py).
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

from pydantic import ValidationError

from studio.core.schemas import RefCandidates

#: Hosts each platform's posts live on; a reference URL is classified by its host.
HOSTS = {
    "youtube": ("youtube.com", "youtu.be"),
    "instagram": ("instagram.com",),
    "facebook": ("facebook.com", "fb.watch"),
    "tiktok": ("tiktok.com",),
}
#: Platforms whose reference is downloaded for analysis. YouTube's is not (its terms forbid it).
DOWNLOADED = ("instagram", "facebook", "tiktok")
#: A reel is a few MB; anything this large is not a reference video.
MAX_BYTES = 300 * 1024 * 1024
VIDEO_SUFFIXES = (".mp4", ".mov", ".webm", ".mkv", ".m4v")


def _cli():
    from studio import __main__ as cli   # read at call time: tests point ROOT elsewhere
    return cli


def registry_path(slug: str) -> Path:
    return _cli().ROOT / "channels" / slug / "references.json"


def candidates_path(slug: str) -> Path:
    return _cli().ROOT / "channels" / slug / "ref_candidates.json"


def media_dir(slug: str) -> Path:
    return _cli().ROOT / "data" / "references" / slug


def load(slug: str) -> list[dict]:
    p = registry_path(slug)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def _save(slug: str, refs: list[dict]) -> None:
    p = registry_path(slug)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(refs, indent=2, ensure_ascii=False), encoding="utf-8")


def platform_of(url: str) -> str | None:
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    for name, hosts in HOSTS.items():
        if any(host == h or host.endswith("." + h) for h in hosts):
            return name
    return None


def _next_id(refs: list[dict]) -> str:
    used = [int(r["id"][1:]) for r in refs if r["id"][1:].isdigit()]
    return f"R{max(used, default=0) + 1:02d}"


def _duration(path: Path) -> float:
    """Seconds of a video file; raises when ffprobe cannot read it as one."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "format=duration", "-of", "default=nw=1:nk=1", str(path)],
                         capture_output=True, text=True)
    try:
        return float(out.stdout.strip())
    except ValueError:
        raise ValueError(f"{path.name} is not a readable video: {out.stderr.strip()[:200]}") from None


def fetch(media_url: str, dest: Path, opener=urllib.request.urlopen) -> int:
    """Download one reference video, https only, capped at MAX_BYTES. Returns the bytes written."""
    if urllib.parse.urlparse(media_url).scheme != "https":
        raise ValueError("a reference's media URL must be https")
    req = urllib.request.Request(media_url, headers={"User-Agent": "studio-refs/1"})
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    written = 0
    with opener(req, timeout=60) as resp:
        kind = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if kind and not (kind.startswith("video/") or kind == "application/octet-stream"):
            raise ValueError(f"the media URL served {kind!r}, not a video")
        with part.open("wb") as f:
            while chunk := resp.read(1 << 20):
                written += len(chunk)
                if written > MAX_BYTES:
                    f.close()
                    part.unlink()
                    raise ValueError(f"the media URL is over {MAX_BYTES >> 20} MB; not a reference video")
                f.write(chunk)
    part.replace(dest)
    return written


def _add(a: argparse.Namespace, refs: list[dict]) -> dict:
    cli = _cli()
    if a.pick is not None:
        if a.url or a.file:
            raise SystemExit("refs add takes one of --url, --file or --pick")
        path = candidates_path(a.channel)
        if not path.exists():
            raise SystemExit(f"no candidates for {a.channel}: run `studio refs find` and `refs ingest` first")
        ranked = json.loads(path.read_text(encoding="utf-8"))["candidates"]
        if not 1 <= a.pick <= len(ranked):
            raise SystemExit(f"--pick must be 1 to {len(ranked)}")
        a.url, source, note = ranked[a.pick - 1]["url"], "search", a.note or ranked[a.pick - 1]["why"]
    else:
        source, note = ("file" if a.file else "link"), a.note
    if bool(a.url) == bool(a.file):
        raise SystemExit("refs add takes one of --url, --file or --pick")

    rid = _next_id(refs)
    if a.file:
        src = Path(a.file).expanduser()
        if not src.is_file() or src.suffix.lower() not in VIDEO_SUFFIXES:
            raise SystemExit(f"{src} is not a video file ({', '.join(VIDEO_SUFFIXES)})")
        dest = media_dir(a.channel) / f"{rid}{src.suffix.lower()}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        entry = {"platform": None, "url": None, "file": dest, "analysis": "video"}
    else:
        platform = platform_of(a.url)
        if platform is None:
            raise SystemExit(f"{a.url} is not a YouTube, Instagram, Facebook or TikTok link")
        if any(r["url"] == a.url for r in refs):
            raise SystemExit(f"{a.url} is already a reference of {a.channel}")
        entry = {"platform": platform, "url": a.url, "file": None,
                 "analysis": "frames+transcript" if platform == "youtube" else "video"}
        if a.media_url:
            if platform not in DOWNLOADED:
                raise SystemExit("a YouTube reference is never downloaded; R1 reads its frames and transcript")
            dest = media_dir(a.channel) / f"{rid}.mp4"
            fetch(a.media_url, dest)
            entry["file"] = dest
    if entry["file"] is not None:
        try:
            entry["seconds"] = round(_duration(entry["file"]), 1)
        except ValueError as exc:
            entry["file"].unlink()
            raise SystemExit(str(exc)) from None
        entry["file"] = str(entry["file"].relative_to(cli.ROOT))
    item = {"id": rid, **entry, "source": source, "note": note or "",
            "added": time.strftime("%Y-%m-%dT%H:%M:%S")}
    refs.append(item)
    return item


def _find_brief(a: argparse.Namespace) -> dict:
    write_to = candidates_path(a.channel).with_name("ref_candidates.input.json")
    return {
        "agent": "studio-researcher",
        "task": "Find public videos whose style this channel should learn from.",
        "channel": a.channel,
        "theme": a.theme,
        "platforms": list(a.platforms),
        "count": "5 to 8 candidates, at least one per platform where the theme has any",
        "rules": [
            "Public posts only. Record each one's numbers as the platform shows them today.",
            "Prefer posts that did well for their creator's size: views against followers, not views alone.",
            "Judge style, not topic: pacing, captions, type, colour, motion and sound worth copying in spirit.",
            "Never download anything. The operator picks; `refs add --pick` fetches only what is picked.",
            "url is the post's own page (a reel, a watch page), never a media file address.",
            "why names what in its style is worth studying, in one or two sentences.",
        ],
        "schema": RefCandidates.model_json_schema(),
        "write_to": str(write_to),
        "then": ["studio", "refs", "ingest", "--channel", a.channel, "--input", str(write_to)],
    }


def _ingest(a: argparse.Namespace) -> dict:
    try:
        found = RefCandidates.model_validate_json(Path(a.input).read_text(encoding="utf-8"))
    except (OSError, ValidationError) as exc:
        raise SystemExit(f"candidates rejected: {exc}") from None
    ranked = []
    for c in found.candidates:
        row = c.model_dump()
        if platform_of(c.url) != c.platform:
            raise SystemExit(f"{c.url} is not a {c.platform} link")
        row["views_per_follower"] = round(c.views / c.followers, 2) if c.followers else None
        ranked.append(row)
    # Reach for the creator's size first; posts whose creator's following is unknown rank by views after them.
    ranked.sort(key=lambda r: (r["views_per_follower"] is None, -(r["views_per_follower"] or 0), -r["views"]))
    for n, row in enumerate(ranked, 1):
        row["rank"] = n
    out = {"theme": found.theme, "candidates": ranked, "ingested": time.strftime("%Y-%m-%dT%H:%M:%S")}
    p = candidates_path(a.channel)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def cmd_refs(a: argparse.Namespace) -> int:
    cli = _cli()
    refs = load(a.channel)
    if a.action == "add":
        item = _add(a, refs)
        _save(a.channel, refs)
        cli._emit(a, {"ok": True, "channel": a.channel, "reference": item})
        return 0
    if a.action == "remove":
        item = next((r for r in refs if r["id"] == a.id), None)
        if item is None:
            raise SystemExit(f"no reference {a.id!r} on {a.channel}")
        if item.get("file"):
            (cli.ROOT / item["file"]).unlink(missing_ok=True)
        refs.remove(item)
        _save(a.channel, refs)
        cli._emit(a, {"ok": True, "channel": a.channel, "removed": item})
        return 0
    if a.action in ("measure", "study", "style", "sample"):
        return _style_action(a, refs)
    if a.action == "find":
        if not a.theme:
            raise SystemExit("refs find needs --theme")
        cli._emit(a, {"ok": True, "brief": _find_brief(a)})
        return 0
    if a.action == "ingest":
        if not a.input:
            raise SystemExit("refs ingest needs --input")
        out = _ingest(a)
        cli._emit(a, {"ok": True, "channel": a.channel, **out,
                      "pick": ["studio", "refs", "add", "--channel", a.channel, "--pick", "<rank>"]})
        return 0
    from studio import style
    cli._emit(a, {"ok": True, "channel": a.channel, "references": refs, "style": style.style_status(a.channel)})
    return 0


def _style_action(a: argparse.Namespace, refs: list[dict]) -> int:
    """R1 and LOCK 0 (studio/style.py): measure, the director's brief, the style, and its sample."""
    from studio import style
    cli = _cli()
    if a.action == "measure":
        todo = [r for r in refs if r["id"] == a.id] if a.id else [r for r in refs if r.get("file")]
        if not todo:
            raise SystemExit(f"no reference {a.id!r} on {a.channel}" if a.id else f"{a.channel} has no reference videos")
        done = [style.measure_ref(a, r) for r in todo]
        _save(a.channel, refs)
        cli._emit(a, {"ok": True, "channel": a.channel, "measured": done, "combined": style.combine(refs)})
        return 0
    if a.action == "study":
        cli._emit(a, {"ok": True, "brief": style.study_brief(a.channel, refs)})
        return 0
    if a.action == "style":
        if not a.input:
            raise SystemExit("refs style needs --input")
        doc = style.write_style(a.channel, refs, a.input)
        cli._emit(a, {"ok": True, "channel": a.channel, "style": doc, "status": style.style_status(a.channel),
                      "next": ["studio", "refs", "sample", "--channel", a.channel]})
        return 0
    out = style.render_sample(a.channel, a.hi, a.en)
    cli._emit(a, {"ok": True, "channel": a.channel, **out, "status": style.style_status(a.channel)})
    return 0


def register(sub) -> None:
    rf = sub.add_parser("refs", help="reference videos whose style a motion channel learns from")
    rf.add_argument("action", choices=("add", "list", "remove", "find", "ingest",
                                           "measure", "study", "style", "sample"))
    rf.add_argument("--channel", required=True)
    rf.add_argument("--url", help="for add: a YouTube, Instagram, Facebook or TikTok post")
    rf.add_argument("--media-url", help="for add: the post's public MP4 (not for YouTube), fetched for analysis")
    rf.add_argument("--file", help="for add: a video file you supply")
    rf.add_argument("--pick", type=int, help="for add: a candidate's rank from `refs ingest`")
    rf.add_argument("--note", default="")
    rf.add_argument("--id", help="for remove: the reference id (its media file is deleted too); for measure: one reference")
    rf.add_argument("--theme", help="for find: what the channel is about, in a few words")
    rf.add_argument("--platforms", nargs="+", default=list(HOSTS), choices=list(HOSTS),
                    help="for find: where to search (default: all four)")
    rf.add_argument("--input", help="for ingest: the candidates file studio-researcher wrote; "
                                    "for style: the StyleRef studio-director wrote")
    rf.add_argument("--transcript", help="for measure of a YouTube reference: its transcript, as text")
    rf.add_argument("--seconds", type=float, help="for measure of a YouTube reference: its length")
    rf.add_argument("--sheet", help="for measure of a YouTube reference: an image of its storyboard frames")
    rf.add_argument("--hi", default="एक अंदाज़, हर वीडियो में", help="for sample: the Hindi line")
    rf.add_argument("--en", default="one style, every video", help="for sample: the English line")
    rf.set_defaults(fn=cmd_refs)
