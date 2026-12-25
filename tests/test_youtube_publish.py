"""The full YouTube publish (studio-publish skill): API tags, language and category, the
reviewed Short through the same idempotent B11 path, the custom thumbnail and the readback.
Every YouTube call goes through a fake transport; nothing here touches the GPU."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from studio.core.config import ChannelPolicy, Format, Pack
from studio.core.context import Context
from studio.core.errors import GateBlocked
from studio.core.state import Store
from studio.providers.youtube import PublishError, YouTubePublish
from studio.stages.publish import api_tags, b11_distribute, readback_findings


def _clip(path: Path, w: int, h: int, seconds: float = 1.0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    f"color=c=black:s={w}x{h}:d={seconds}", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    str(path)], check=True, capture_output=True)
    return path


class Capture:
    """A publisher that records each upload's file and metadata."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    def publish(self, video: Path, meta: dict) -> str:
        self.calls.append((Path(video).name, meta))
        return f"vid{len(self.calls)}"


def _episode(tmp_path: Path, platforms: list[str], *, short: tuple[int, int] | None = (90, 160),
             plan: dict | None = None):
    ch = tmp_path / "channels" / "c"
    root = ch / "episodes" / "S02EP01"
    root.mkdir(parents=True)
    (ch / "channel.yaml").write_text(json.dumps({"platforms": platforms, "language": "hi",
                                                 "category_id": "27", "visibility": "unlisted"}))
    (root / "master.mp4").write_bytes(b"long cut")
    (root / "packaging.json").write_text(json.dumps({"titles": ["लंबा शीर्षक"], "promise": "वादा"}))
    (root / "disclosure.json").write_text(json.dumps({"models": ["flux2-klein-4b"], "voices": ["kokoro-82m:hf_alpha"]}))
    (root / "verticals.json").write_text(json.dumps([{"file": str(root / "v00.mp4"),
                                                      "hooks": {"youtube_shorts": "auto hook"}}]))
    (root / "v00.mp4").write_bytes(b"unreviewed vertical")
    if short:
        _clip(root / "short" / "short.mp4", *short)
        (root / "short" / "short.json").write_text(json.dumps({"lines": ["पहली पंक्ति"]}))
    if plan:
        (root / "publish_plan.json").write_text(json.dumps({"posts": plan}))
    st = Store(tmp_path / "s.db")
    for g in ("LOCK1_SCRIPT", "LOCK2_PICTURE", "LOCK3_MASTER"):
        st.record_gate("ep", g, 1, {"total": None, "manual": True}, decided_by="operator")
    pub = Capture()
    ctx = Context(episode_id="ep", topic="t", root=root, store=st, cas=None, fmt=Format.load("data-explainer"),
                  pack=Pack.load("geography-economics"), policy=ChannelPolicy.load(ch),
                  providers={"publish": pub, "publishers": {"youtube-long": pub, "youtube_shorts": pub},
                             "_publish_real": True})
    return ctx, pub


def test_a_channel_with_ai_notice_off_posts_no_notice_but_keeps_the_synthetic_flag(tmp_path):
    from studio.stages.publish import publish_jobs
    ctx, _ = _episode(tmp_path, ["youtube-long", "youtube_shorts"])
    yaml_path = ctx.root.parents[1] / "channel.yaml"
    yaml_path.write_text(json.dumps({**json.loads(yaml_path.read_text()), "ai_notice": False}))
    ctx.policy = ChannelPolicy.load(ctx.root.parents[1])
    (ctx.root / "music.json").write_text(json.dumps({"credit": "Track by Someone (CC BY 4.0)"}))
    jobs, failed = publish_jobs(ctx, True)
    assert not failed and [j[0] for j in jobs] == ["youtube-long", "youtube_shorts"]
    for _, _, meta, _ in jobs:
        assert "Made with AI" not in meta["description"] and "flux2" not in meta["description"]
        assert meta["synthetic"] is True                       # the platform's own AI label stays on
        assert meta["description"].endswith("Music: Track by Someone (CC BY 4.0)")   # a licence credit stays
    (ctx.root / "music.json").unlink()
    for _, _, meta, _ in publish_jobs(ctx, True)[0]:
        assert not meta["description"].endswith("\n")          # nothing after the body, not even a blank line


def test_ai_notice_is_on_unless_a_channel_says_false(tmp_path):
    assert ChannelPolicy.load(tmp_path).ai_notice is True
    (tmp_path / "channel.yaml").write_text(json.dumps({"ai_notice": "no"}))
    with pytest.raises(ValueError, match="ai_notice"):
        ChannelPolicy.load(tmp_path)


def test_api_tags_are_youtubes_tags_not_hashtags():
    assert api_tags(["#Budget", "Budget", "#बचत योजना", "x", "a,b", "<Savings>"]) == ["Budget", "बचत योजना", "a b", "Savings"]
    many = api_tags([f"tag{i:03d}word" for i in range(100)])
    assert sum(len(t) for t in many) + len(many) - 1 <= 500 and len(many) < 100


def test_metadata_carries_tags_category_language_and_the_kids_flag(tmp_path):
    ctx, pub = _episode(tmp_path, ["youtube-long"], short=None,
                        plan={"youtube-long": {"title": "T", "caption": "c", "hashtags": ["#Budget"],
                                               "tags": ["Budget", "Chapter 3", "Savings"]}})
    b11_distribute(ctx)
    (name, meta), = pub.calls
    assert name == "master.mp4"
    assert meta["tags"] == ["Budget", "Chapter 3", "Savings"] and meta["category_id"] == "27"
    assert meta["language"] == "hi" and meta["made_for_kids"] is False and meta["synthetic"] is True
    posted = json.loads((ctx.root / "posted.json").read_text())
    assert posted[0]["sent"]["tags"] == ["Budget", "Chapter 3", "Savings"] and posted[0]["sent"]["language"] == "hi"


def test_tags_fall_back_to_the_hashtags(tmp_path):
    ctx, pub = _episode(tmp_path, ["youtube-long"], short=None,
                        plan={"youtube-long": {"title": "T", "caption": "c", "hashtags": ["#Budget", "#Savings"]}})
    b11_distribute(ctx)
    assert pub.calls[0][1]["tags"] == ["Budget", "Savings"]


def test_the_reviewed_short_posts_as_a_short_and_the_vertical_never_does(tmp_path):
    ctx, pub = _episode(tmp_path, ["youtube-long", "youtube_shorts"])
    (ctx.root / "short" / "thumbnail.jpg").write_bytes(b"jpg")
    b11_distribute(ctx)
    assert [n for n, _ in pub.calls] == ["master.mp4", "short.mp4"]
    short = pub.calls[1][1]
    assert short["title"] == "पहली पंक्ति" and "#Shorts" in short["description"]
    assert short["thumbnail"].endswith("short/thumbnail.jpg")
    b11_distribute(ctx)                       # a second run finds both posts and uploads nothing
    assert len(pub.calls) == 2
    assert ctx.store.slot_post("ep", "youtube_shorts", "short.mp4", real=True) == "vid2"


def test_a_landscape_short_is_refused_but_the_long_video_still_posts(tmp_path):
    ctx, pub = _episode(tmp_path, ["youtube-long", "youtube_shorts"], short=(160, 90))
    with pytest.raises(GateBlocked, match="a Short is square or vertical"):
        b11_distribute(ctx)
    assert [n for n, _ in pub.calls] == ["master.mp4"]


def test_a_missing_short_names_the_command_that_cuts_it(tmp_path):
    ctx, pub = _episode(tmp_path, ["youtube-long", "youtube_shorts"], short=None)
    with pytest.raises(GateBlocked, match="studio short --episode"):
        b11_distribute(ctx)
    assert [n for n, _ in pub.calls] == ["master.mp4"]


class FakeYouTube:
    def __init__(self, thumb_status: int = 200, items: list | None = None) -> None:
        self.calls: list[tuple[str, str, dict, bytes | None]] = []
        self.thumb_status, self.items = thumb_status, items or []

    def __call__(self, method, url, headers, body):
        body = body.read() if hasattr(body, "read") else body
        self.calls.append((method, url, headers, body))
        if "oauth2" in url:
            return 200, {}, json.dumps({"access_token": "at", "expires_in": 3600}).encode()
        if "thumbnails/set" in url:
            return self.thumb_status, {}, b'{"items": []}'
        if method == "GET":
            return 200, {}, json.dumps({"items": self.items}).encode()
        if method == "POST":
            return 200, {"Location": "https://upload.example/session"}, b""
        return 200, {}, json.dumps({"id": "vid123"}).encode()


@pytest.fixture
def yt(tmp_path: Path):
    cs = tmp_path / "client_secret.json"
    cs.write_text(json.dumps({"installed": {"client_id": "id", "client_secret": "s"}}))
    tok = tmp_path / "token.json"
    tok.write_text(json.dumps({"refresh_token": "rt"}))
    return lambda fake: YouTubePublish(cs, tok, transport=fake)


def test_the_upload_sends_language_tags_and_category(tmp_path, yt):
    fake = FakeYouTube()
    video = tmp_path / "m.mp4"
    video.write_bytes(b"\0" * 16)
    yt(fake).publish(video, {"title": "T", "tags": ["Budget"], "category_id": "27", "language": "hi"})
    resource = json.loads(next(c[3] for c in fake.calls if c[0] == "POST" and "videos" in c[1]))
    assert resource["snippet"]["tags"] == ["Budget"] and resource["snippet"]["categoryId"] == "27"
    assert resource["snippet"]["defaultLanguage"] == resource["snippet"]["defaultAudioLanguage"] == "hi"
    assert resource["status"]["selfDeclaredMadeForKids"] is False
    assert resource["status"]["containsSyntheticMedia"] is True


def test_no_language_sends_no_language_fields(tmp_path, yt):
    fake = FakeYouTube()
    video = tmp_path / "m.mp4"
    video.write_bytes(b"\0" * 16)
    yt(fake).publish(video, {"title": "T"})
    snippet = json.loads(next(c[3] for c in fake.calls if c[0] == "POST" and "videos" in c[1]))["snippet"]
    assert "defaultLanguage" not in snippet and "defaultAudioLanguage" not in snippet


def test_set_thumbnail_uploads_the_image_to_the_video(tmp_path, yt):
    fake = FakeYouTube()
    img = tmp_path / "thumbnail.jpg"
    img.write_bytes(b"\xff\xd8jpeg")
    yt(fake).set_thumbnail("vid123", img)
    method, url, headers, body = fake.calls[-1]
    assert method == "POST" and url.endswith("thumbnails/set?uploadType=media&videoId=vid123")
    assert headers["Content-Type"] == "image/jpeg" and body == b"\xff\xd8jpeg"


def test_a_refused_thumbnail_says_the_channel_needs_phone_verification(tmp_path, yt):
    img = tmp_path / "thumbnail.jpg"
    img.write_bytes(b"\xff\xd8jpeg")
    with pytest.raises(PublishError, match="verified by phone"):
        yt(FakeYouTube(thumb_status=403)).set_thumbnail("vid123", img)


def test_an_oversized_thumbnail_is_refused_before_any_call(tmp_path, yt):
    fake = FakeYouTube()
    img = tmp_path / "thumbnail.jpg"
    img.write_bytes(b"\0" * (2 * 1024 * 1024 + 1))
    with pytest.raises(PublishError, match="under"):
        yt(fake).set_thumbnail("vid123", img)
    assert fake.calls == []


def test_readback_reads_what_youtube_holds(tmp_path, yt):
    item = {"id": "vid123", "snippet": {"title": "T"}, "status": {"privacyStatus": "unlisted"}}
    fake = FakeYouTube(items=[item])
    assert yt(fake).readback(["vid123"]) == {"vid123": item}
    assert "part=snippet,status,contentDetails,processingDetails&id=vid123" in fake.calls[-1][1]


def test_readback_findings_name_only_what_did_not_stick():
    sent = {"title": "T", "description": "d\n\nMade with AI", "tags": ["Budget", "Savings"], "category_id": "27",
            "privacy": "unlisted", "language": "hi"}
    held = {"snippet": {"title": "T", "description": "d\r\n\r\nMade with AI", "tags": ["Budget", "Savings"],
                        "categoryId": "27", "defaultLanguage": "hi", "defaultAudioLanguage": "hi"},
            "status": {"privacyStatus": "unlisted", "selfDeclaredMadeForKids": False, "uploadStatus": "processed"}}
    assert readback_findings(sent, held) == []
    held["status"]["privacyStatus"] = "private"
    held["snippet"]["tags"] = ["Budget"]
    assert readback_findings(sent, held) == ["privacyStatus: sent 'unlisted', YouTube holds 'private'",
                                             "tags YouTube dropped: ['Savings']"]


def test_channel_language_and_category_are_validated(tmp_path):
    (tmp_path / "channel.yaml").write_text("language: Hindi\n")
    with pytest.raises(ValueError, match="BCP-47"):
        ChannelPolicy.load(tmp_path)
    (tmp_path / "channel.yaml").write_text("category_id: education\n")
    with pytest.raises(ValueError, match="numeric"):
        ChannelPolicy.load(tmp_path)
    assert ChannelPolicy.load(tmp_path / "none").category_id == "27"


def _have_chrome() -> bool:
    from studio.render import drawn
    try:
        drawn.chrome_binary()
        return True
    except RuntimeError:
        return False


@pytest.mark.skipif(not _have_chrome(), reason="no headless Chrome on this machine")
@pytest.mark.parametrize("kind,size", [("video", (1280, 720)), ("short", (1080, 1920))])
def test_the_thumbnail_is_drawn_at_youtubes_size(tmp_path, kind, size):
    from studio.render.assemble import probe
    from studio.render.thumbnail import render_thumbnail
    src = tmp_path / "still.png"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "color=c=orange:s=640x360", "-frames:v", "1", str(src)], check=True, capture_output=True)
    out = render_thumbnail(src, tmp_path / "thumbnail.jpg", text="180 दिन पार?", kind=kind, crop=(0, 0, 320, 360))
    v = probe(out)["streams"][0]
    assert (v["width"], v["height"]) == size and out.stat().st_size < 2 * 1024 * 1024
    assert not list(tmp_path.glob("thumbnail.*.png")), "the intermediate files are removed"


# --- the description fits what YouTube accepts ------------------------------------------------

def test_a_hindi_description_fits_youtubes_5000_bytes_with_whole_source_lines():
    from studio.stages.publish import YOUTUBE_DESCRIPTION_BYTES, _fit
    body = "कहानी का पहला हिस्सा और उसका असली मतलब। " * 40     # ~1,500 letters, ~3,900 bytes
    sources = [f"- Ministry, Notice {i}/2026 (2026): https://example.gov.in/n/{i:04d}"
               for i in range(40)]
    notice = "This video uses AI-generated voices and pictures."
    text = _fit(body, sources, notice, "youtube-long")
    assert len(body + "".join(sources)) < 5000 < len((body + "\n".join(sources)).encode())   # chars pass, bytes do not
    assert len(text.encode()) <= YOUTUBE_DESCRIPTION_BYTES and text.endswith(notice)
    listed = [line for line in text.split("\n") if line.startswith("- ")]
    assert listed and all(line in sources for line in listed)             # no line cut in half
    assert listed == sources[:len(listed)] and len(listed) < len(sources)  # in order, the rest left out
    # The other platforms keep their character limits, and a short description is untouched.
    assert _fit("short", ["- a: https://a"], "", "youtube-long") == "short\n\nSources:\n- a: https://a"
    assert len(_fit("x" * 3000, [], "", "instagram_reels")) == 2200


def test_youtube_text_has_no_angle_brackets_and_sources_lose_the_researchers_notes():
    from studio.stages.publish import _fit, _source_lines
    assert "<" not in _fit("turnover < ₹1.5 crore > ₹5 crore", [], "", "youtube-long")
    assert "<" in _fit("a < b", [], "", "instagram_reels")                 # only YouTube refuses them
    lines = _source_lines([
        {"publisher": "Ministry (laws.example.gov), fetched 2026-12-09 over an unverified TLS connection",
         "title": "Section 12, Example Act 2017", "year": "2017", "url": "https://laws.example/s12"},
        {"publisher": "Ministry; text read on mirror.com because the official copy did not open",
         "title": "Notice 20/2021", "year": "2021", "url": "https://mirror.example/n20"},
        {"publisher": "Ministry", "title": "Section 12 again", "url": "https://laws.example/s12"},
        {"publisher": "Our repo", "title": "code", "url": "file:///home/x/repo/a.py"},
        {"publisher": "Our docs", "title": "spec", "url": "https://docs.example/p", "tier": "product_docs"}])
    assert lines == ["- Ministry (laws.example.gov), Section 12, Example Act 2017 (2017): https://laws.example/s12",
                     "- Ministry, Notice 20/2021 (2021): https://mirror.example/n20"]
