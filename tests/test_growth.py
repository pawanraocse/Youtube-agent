"""What helps a video find its audience (studio/stages/growth.py and its wiring): chapters,
the hook, scheduling, the caption track, playlists, analytics and the lessons loop. Pure
functions and fake transports only; nothing here touches the GPU or the network."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from studio import __main__ as cli
from studio.checks.packaging import check_opening
from studio.core.config import ChannelPolicy, Format, Pack
from studio.core.context import Context
from studio.core.state import Store
from studio.providers.youtube import YouTubePublish
from studio.stages.growth import (ass_cues, ass_to_srt, chapters, clock, hook_findings, next_publish_at,
                                  retention_summary)
from studio.stages.publish import advice, b11_distribute, readback_findings

TIMELINE = [{"beat_id": "b1", "start_ms": 0, "end_ms": 5000, "text": "सप्लायर का बिल 180 दिन पार!"},
            {"beat_id": "b1", "start_ms": 5300, "end_ms": 9000, "text": "ये क्रेडिट रिवर्स करना है।"},
            {"beat_id": "b2", "start_ms": 12000, "end_ms": 30000, "text": "घड़ी इनवॉइस से चलती है।"},
            {"beat_id": "b3", "start_ms": 31000, "end_ms": 36000, "text": "ब्याज भी।"},
            {"beat_id": "b4", "start_ms": 45000, "end_ms": 70000, "text": "भुगतान के बाद क्रेडिट दोबारा।"}]
TITLES = {"b1": "पोर्टल चुप क्यों", "b2": "180 दिन की घड़ी", "b3": "ब्याज", "b4": "क्रेडिट वापस"}


# -- chapters ---------------------------------------------------------------

def test_chapters_follow_youtubes_rules():
    text, problems = chapters(TIMELINE, TITLES)
    assert text.splitlines() == ["00:00 पोर्टल चुप क्यों", "00:12 180 दिन की घड़ी", "00:31 ब्याज",
                                 "00:45 क्रेडिट वापस"]
    assert problems == []


def test_a_chapter_under_ten_seconds_is_folded_into_the_one_before():
    tl = [dict(x) for x in TIMELINE]
    tl[3]["start_ms"] = 15000                  # b3 starts 3 s after b2
    text, problems = chapters(tl, TITLES)
    assert "ब्याज" not in text and "folded" in problems[0]


def test_the_first_titled_chapter_starts_at_zero():
    text, _ = chapters(TIMELINE, {k: v for k, v in TITLES.items() if k != "b1"})
    assert text.startswith("00:00 180 दिन की घड़ी")


def test_too_few_chapters_publish_none():
    text, problems = chapters(TIMELINE, {"b1": "a", "b2": "b"})
    assert text == "" and "at least 3" in problems[-1]
    assert chapters(TIMELINE, {})[0] == ""


def test_clock_shows_hours_only_when_needed():
    assert (clock(65), clock(3725)) == ("01:05", "1:02:05")


# -- the hook ---------------------------------------------------------------

def test_hook_flags_a_late_start_and_a_greeting():
    late = [{"beat_id": "b1", "start_ms": 2500, "end_ms": 4000, "text": "नमस्ते दोस्तों, आज बात करेंगे"}]
    found = [f.detail for f in hook_findings(late, "long")]
    assert any("2.5 s" in d for d in found) and any("greeting" in d for d in found)
    assert all(f.warn for f in hook_findings(late, "long"))
    assert hook_findings(TIMELINE, "short") == []


def test_script_opening_check_knows_hindi_greetings():
    assert check_opening([{"text": "नमस्ते दोस्तों! आज के वीडियो में बजट"}])
    assert check_opening([{"text": TIMELINE[0]["text"]}]) == []


# -- scheduling -------------------------------------------------------------

def test_next_publish_at_is_the_next_slot_in_the_channels_zone():
    morning = datetime(2026, 12, 12, 3, 0, tzinfo=timezone.utc)        # 08:30 IST
    assert next_publish_at("19:00", "Asia/Kolkata", morning) == "2026-12-12T13:30:00Z"
    evening = datetime(2026, 12, 12, 13, 15, tzinfo=timezone.utc)      # 18:45 IST: inside the lead
    assert next_publish_at("19:00", "Asia/Kolkata", evening) == "2026-12-13T13:30:00Z"


def test_publish_time_needs_a_public_channel_and_a_real_zone(tmp_path):
    (tmp_path / "channel.yaml").write_text("visibility: unlisted\npublish_time: '19:00'\n")
    with pytest.raises(ValueError, match="visibility: public"):
        ChannelPolicy.load(tmp_path)
    (tmp_path / "channel.yaml").write_text("visibility: public\npublish_time: '7pm'\n")
    with pytest.raises(ValueError, match="HH:MM"):
        ChannelPolicy.load(tmp_path)
    (tmp_path / "channel.yaml").write_text("visibility: public\npublish_time: '19:00'\ntimezone: Mars/Base\n")
    with pytest.raises(ValueError, match="IANA"):
        ChannelPolicy.load(tmp_path)
    (tmp_path / "channel.yaml").write_text("visibility: public\npublish_time: '19:00'\n")
    assert ChannelPolicy.load(tmp_path).publish_time == "19:00"


# -- captions ---------------------------------------------------------------

ASS = """[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:00.58,Cap,,0,0,0,,{\\c&H00D7FF&}सप्लायर{\\r} का बिल\\N180 दिन पार,
Dialogue: 0,0:00:00.58,0:00:03.16,Cap,,0,0,0,,सप्लायर {\\c&H00D7FF&}का{\\r} बिल\\N180 दिन पार,
Dialogue: 0,0:00:03.28,0:00:05.00,Cap,,0,0,0,,पोर्टल ने कुछ\\Nकहा तक नहीं!
"""


def test_word_by_word_captions_merge_into_one_cue_per_line():
    assert ass_cues(ASS) == [(0.0, 3.16, "सप्लायर का बिल\n180 दिन पार,"), (3.28, 5.0, "पोर्टल ने कुछ\nकहा तक नहीं!")]
    assert ass_to_srt(ASS).splitlines()[:4] == ["1", "00:00:00,000 --> 00:00:03,160", "सप्लायर का बिल", "180 दिन पार,"]


# -- retention --------------------------------------------------------------

def test_retention_names_the_steepest_drops_and_what_was_on_screen():
    curve = [(i / 100, 1.0 - 0.002 * i) for i in range(101)]
    curve[40] = (0.40, curve[39][1] - 0.15)           # a cliff between 39 % and 40 %
    curve[41:] = [(r, w - 0.15) for r, w in curve[41:]]
    cues = [(0.0, 10.0, "पहली बात"), (30.0, 33.0, "कानूनी धारा"), (33.0, 60.0, "बाकी")]
    out = retention_summary(curve, 80.0, "long", cues, top=1)
    assert out["drops"] == [{"at": "00:31", "lost": 0.15, "on_screen": "कानूनी धारा"}]
    assert out["hook_at"] == "00:30" and 0.92 < out["kept_at_hook"] < 0.94
    assert retention_summary([], 80.0, "short", cues) == {"points": 0}


# -- B11 wiring -------------------------------------------------------------

class Capture:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    def publish(self, video: Path, meta: dict) -> str:
        self.calls.append((Path(video).name, meta))
        return f"vid{len(self.calls)}"


def _episode(tmp_path: Path, yaml: dict, post: dict):
    ch = tmp_path / "channels" / "c"
    root = ch / "episodes" / "EP01"
    root.mkdir(parents=True)
    (ch / "channel.yaml").write_text(json.dumps({"platforms": ["youtube-long"], "language": "hi", **yaml}))
    (root / "master.mp4").write_bytes(b"long")
    (root / "picture_captioned.ass").write_text(ASS, encoding="utf-8")
    (root / "vo_timeline.json").write_text(json.dumps(TIMELINE))
    (root / "packaging.json").write_text(json.dumps({"titles": ["शीर्षक"], "promise": "वादा"}))
    (root / "verticals.json").write_text("[]")
    (root / "publish_plan.json").write_text(json.dumps({"posts": {"youtube-long": post}}))
    st = Store(tmp_path / "s.db")
    for g in ("LOCK1_SCRIPT", "LOCK2_PICTURE", "LOCK3_MASTER"):
        st.record_gate("ep", g, 1, {"total": None, "manual": True}, decided_by="operator")
    pub = Capture()
    ctx = Context(episode_id="ep", topic="t", root=root, store=st, cas=None, fmt=Format.load("data-explainer"),
                  pack=Pack.load("geography-economics"), policy=ChannelPolicy.load(ch),
                  providers={"publish": pub, "publishers": {"youtube-long": pub}})
    return ctx, pub


def test_the_long_description_carries_chapters_and_the_post_its_extras(tmp_path):
    ctx, pub = _episode(tmp_path, {"visibility": "public", "publish_time": "19:00"},
                        {"title": "T", "caption": "कैप्शन", "hashtags": ["#Budget"], "chapters": TITLES,
                         "playlist": "Rule 37 सीरीज़"})
    b11_distribute(ctx)
    meta = pub.calls[0][1]
    assert "कैप्शन\n\n00:00 पोर्टल चुप क्यों\n00:12" in meta["description"]
    assert meta["description"].index("00:45") < meta["description"].index("#Budget")
    assert meta["publish_at"].endswith(":30:00Z") and meta["playlist"] == "Rule 37 सीरीज़"
    assert meta["captions"].endswith("picture_captioned.ass")
    sent = json.loads((ctx.root / "posted.json").read_text())[0]["sent"]
    assert {"publish_at", "captions", "playlist"} <= set(sent)


def test_advice_names_what_would_help_and_never_blocks(tmp_path):
    ctx, pub = _episode(tmp_path, {"visibility": "unlisted"}, {"title": "T" * 70, "caption": "c"})
    from studio.stages.publish import publish_jobs
    jobs, problems = publish_jobs(ctx, False)
    notes = advice(ctx, jobs)
    assert problems == []
    for want in ("title is 70 characters", "no custom thumbnail", "no playlist in the publish plan", "no tags",
                 "chapters: no chapter titles", "nobody is recommended an unlisted video"):
        assert any(want in n for n in notes), want


# -- the YouTube calls --------------------------------------------------------

class FakeYouTube:
    def __init__(self, reply: dict | None = None) -> None:
        self.calls: list[tuple[str, str, dict, bytes | None]] = []
        self.reply = reply or {}

    def __call__(self, method, url, headers, body):
        body = body.read() if hasattr(body, "read") else body
        self.calls.append((method, url, headers, body))
        if "oauth2" in url:
            return 200, {}, json.dumps({"access_token": "at", "expires_in": 3600}).encode()
        if method == "POST" and "upload/youtube/v3/videos" in url:
            return 200, {"Location": "https://upload.example/s"}, b""
        if method == "PUT":
            return 200, {}, b'{"id": "vid123"}'
        return 200, {}, json.dumps(self.reply).encode()


@pytest.fixture
def yt(tmp_path: Path):
    cs = tmp_path / "client_secret.json"
    cs.write_text(json.dumps({"installed": {"client_id": "id", "client_secret": "s"}}))
    tok = tmp_path / "token.json"
    tok.write_text(json.dumps({"refresh_token": "rt"}))
    return lambda fake: YouTubePublish(cs, tok, transport=fake)


def test_a_scheduled_upload_goes_up_private_with_publish_at(tmp_path, yt):
    fake = FakeYouTube()
    video = tmp_path / "m.mp4"
    video.write_bytes(b"\0" * 8)
    yt(fake).publish(video, {"title": "T", "privacy": "public", "publish_at": "2026-12-12T13:30:00Z"})
    status = json.loads(next(c[3] for c in fake.calls if "upload/youtube/v3/videos" in c[1]))["status"]
    assert status["privacyStatus"] == "private" and status["publishAt"] == "2026-12-12T13:30:00Z"


def test_the_caption_track_is_one_multipart_upload(yt):
    fake = FakeYouTube({"id": "cap1"})
    assert yt(fake).add_captions("vid123", "1\n00:00:00,000 --> 00:00:01,000\nनमस्ते\n", "hi", "hi") == "cap1"
    method, url, headers, body = fake.calls[-1]
    assert url.endswith("captions?uploadType=multipart&part=snippet")
    assert headers["Content-Type"].startswith("multipart/related; boundary=")
    text = body.decode()
    assert '"videoId": "vid123"' in text and '"language": "hi"' in text and "नमस्ते" in text


def test_a_known_playlist_is_reused_and_a_new_one_created(yt):
    fake = FakeYouTube({"id": "PL1"})
    pub = yt(fake)
    assert pub.playlist("S1", "public", {"S1": "PL0"}) == "PL0" and fake.calls == []
    assert pub.playlist("S2", "unlisted", {}) == "PL1"
    body = json.loads(fake.calls[-1][3])
    assert body == {"snippet": {"title": "S2"}, "status": {"privacyStatus": "unlisted"}}
    pub.add_to_playlist("PL1", "vid123")
    assert json.loads(fake.calls[-1][3])["snippet"]["resourceId"] == {"kind": "youtube#video", "videoId": "vid123"}


def test_analytics_and_retention_read_youtube_analytics(yt):
    fake = FakeYouTube({"columnHeaders": [{"name": "video"}, {"name": "views"}, {"name": "averageViewPercentage"}],
                        "rows": [["vid123", 40, 61.5]]})
    pub = yt(fake)
    assert pub.analytics(["vid123"], "2026-12-01", "2026-12-12") == {"vid123": {"views": 40, "averageViewPercentage": 61.5}}
    assert "filters=video%3D%3Dvid123" in fake.calls[-1][1] and "ids=channel%3D%3DMINE" in fake.calls[-1][1]
    fake.reply = {"columnHeaders": [{"name": "elapsedVideoTimeRatio"}, {"name": "audienceWatchRatio"},
                                    {"name": "relativeRetentionPerformance"}], "rows": [[0.01, 1.0, 0.5], [0.02, 0.9, 0.5]]}
    assert pub.retention("vid123", "2026-12-01", "2026-12-12") == [(0.01, 1.0), (0.02, 0.9)]
    assert "dimensions=elapsedVideoTimeRatio" in fake.calls[-1][1]


def test_the_scopes_cover_captions_playlists_and_analytics():
    from studio.providers.youtube import SCOPE
    assert {"youtube.upload", "youtube.readonly", "youtube.force-ssl", "yt-analytics.readonly"} == {
        s.rsplit("/", 1)[1] for s in SCOPE.split()}


def test_a_scheduled_video_reads_back_clean_before_and_after_it_goes_live():
    sent = {"title": "T", "privacy": "public", "publish_at": "2026-12-12T13:30:00Z"}
    waiting = {"snippet": {"title": "T"}, "status": {"privacyStatus": "private", "publishAt": "2026-12-12T13:30:00.000Z"}}
    assert readback_findings(sent, waiting) == []
    assert readback_findings(sent, {"snippet": {"title": "T"}, "status": {"privacyStatus": "public"}}) == []
    waiting["status"]["publishAt"] = "2026-12-13T13:30:00.000Z"
    assert readback_findings(sent, waiting)[0].startswith("publishAt")


class FakePub:
    def __init__(self) -> None:
        self.done: list[str] = []

    def add_captions(self, vid, srt, language, name):
        assert "00:00:00,000 --> 00:00:03,160" in srt
        self.done.append("captions")
        return "cap1"

    def playlist(self, title, privacy, known):
        return known.get(title, "PL1")

    def add_to_playlist(self, pid, vid):
        self.done.append("playlist")
        return "item1"


def test_captions_and_playlist_wait_for_processing_then_happen_once(tmp_path):
    ass = tmp_path / "picture_captioned.ass"
    ass.write_text(ASS, encoding="utf-8")
    sent = {"captions": str(ass), "language": "hi", "playlist": "S1", "privacy": "public"}
    pub, entry, playlists = FakePub(), {}, {}
    cli._after_processing(pub, tmp_path, "vid1", sent, "processing", entry, playlists)
    assert "pending" in entry["captions"] and "pending" in entry["playlist"] and pub.done == []
    cli._after_processing(pub, tmp_path, "vid1", sent, "succeeded", entry, playlists)
    assert entry["captions"] == {"id": "cap1"} and entry["playlist"]["item"] == "item1"
    assert playlists == {"S1": "PL1"}
    cli._after_processing(pub, tmp_path, "vid1", sent, "succeeded", entry, playlists)
    assert pub.done == ["captions", "playlist"], "a rerun repeats nothing that is done"


# -- the lessons loop -------------------------------------------------------

def test_learn_records_performance_lessons_that_packaging_briefs_read(tmp_path, monkeypatch):
    from studio.core import lessons
    from studio.core.briefs import READS_PERF_LESSONS
    from studio.core.schemas import Stage
    root = tmp_path / "channels" / "c" / "episodes" / "EP01"
    root.mkdir(parents=True)
    monkeypatch.setattr(cli, "_resolve", lambda ep: (Store(tmp_path / "s.db"), {}, None, None, root))
    good = tmp_path / "good.json"
    good.write_text(json.dumps({"worst": [{"where": "0:31", "problem": "15% left during the legal citation",
                                           "fix": "Say the rule in plain words; put the section number on screen"}]}))
    assert cli.main(["--json", "learn", "--episode", "ep", "--input", str(good)]) == 0
    assert lessons.recent(root)[-1]["stage"] == "PERF"
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"worst": [{"where": "x", "problem": "p", "fix": "f"}]}))
    assert cli.main(["--json", "learn", "--episode", "ep", "--input", str(bad)]) == 4
    assert Stage.B1_PACKAGE in READS_PERF_LESSONS
    lessons.record(root, "B9Q", [{"where": "shot 1", "problem": "a picture problem", "fix": "a picture fix"}])
    assert [e["stage"] for e in lessons.recent(root)] == ["PERF", "B9Q"]
    from studio.core.briefs import SPECS, build
    brief = build(SPECS[Stage.B1_PACKAGE], topic="t", root=root, fmt=Format.load("data-explainer"),
                  pack=Pack.load("geography-economics"))
    assert [e["stage"] for e in brief["lessons"]] == ["PERF"], "packaging hears viewers, not shot notes"


def test_a_thumbnail_variant_is_written_beside_the_main_one(tmp_path, monkeypatch):
    from studio.render import thumbnail
    root = tmp_path / "EP01"
    root.mkdir()
    (root / "packaging.json").write_text(json.dumps({"thumbnail_text": "180 दिन पार?"}))
    store = Store(tmp_path / "s.db")
    monkeypatch.setattr(cli, "_resolve", lambda ep: (store, {}, None, None, root))
    made = []
    monkeypatch.setattr(thumbnail, "render_thumbnail",
                        lambda image, out, **k: made.append(out) or out.write_bytes(b"jpg") or out)
    assert cli.main(["--json", "thumbnail", "--episode", "ep", "--image", "x.png", "--variant", "b"]) == 0
    assert made == [root / "thumbnail-b.jpg"]
