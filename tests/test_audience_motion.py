"""A channel's audience (general, family, kids) and its motion (mixed, full).

`audience: kids` is the operator's declaration that children are the series' audience
(YouTube Help 9528076). The studio then sends made-for-kids on every YouTube upload and
holds every post to YouTube's quality principles for kids content (YouTube Help 10774223).
`motion: full` means every picture shot moves: no still with a camera move stands in for one.
Nothing here touches the GPU."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from studio.checks import check_storyboard
from studio.checks.policy import check_kids_post, check_publish_plan
from studio.core.config import ChannelPolicy, Format, Pack
from studio.core.context import Context
from studio.core.state import Store
from studio.providers.youtube import YouTubePublish
from studio.stages.publish import publish_jobs, readback_findings


def _channel(tmp_path: Path, **yaml) -> Path:
    ch = tmp_path / "channels" / "c"
    ch.mkdir(parents=True, exist_ok=True)
    (ch / "channel.yaml").write_text(json.dumps(yaml))
    return ch


# --- audience -------------------------------------------------------------------------------

def test_audience_defaults_to_general_and_only_takes_the_three_values(tmp_path):
    assert ChannelPolicy.load(tmp_path / "none").audience == "general"
    assert ChannelPolicy.load(tmp_path / "none").made_for_kids is False
    for value in ("general", "family", "kids"):
        assert ChannelPolicy.load(_channel(tmp_path, audience=value)).audience == value
    assert ChannelPolicy.load(_channel(tmp_path, audience="kids")).made_for_kids is True
    assert ChannelPolicy.load(_channel(tmp_path, audience="family")).made_for_kids is False
    with pytest.raises(ValueError, match="audience"):
        ChannelPolicy.load(_channel(tmp_path, audience="children"))


def _episode(tmp_path: Path, audience: str, plan: dict | None = None):
    ch = _channel(tmp_path, platforms=["youtube-long"], audience=audience, visibility="unlisted")
    root = ch / "episodes" / "EP01"
    root.mkdir(parents=True)
    (root / "master.mp4").write_bytes(b"long cut")
    (root / "packaging.json").write_text(json.dumps({"titles": ["Bhima and the Hungry Ogre"],
                                                     "promise": "Kindness beats strength"}))
    (root / "disclosure.json").write_text(json.dumps({"models": ["wan-2.2-i2v-a14b"]}))
    (root / "verticals.json").write_text("[]")
    if plan:
        (root / "publish_plan.json").write_text(json.dumps({"posts": plan}))
    st = Store(tmp_path / "s.db")
    for g in ("LOCK1_SCRIPT", "LOCK2_PICTURE", "LOCK3_MASTER"):
        st.record_gate("ep", g, 1, {"total": None, "manual": True}, decided_by="operator")
    ctx = Context(episode_id="ep", topic="t", root=root, store=st, cas=None,
                  fmt=Format.load("character-narrative"), pack=Pack.load("mythology"),
                  policy=ChannelPolicy.load(ch), providers={"publish": None, "publishers": {}})
    return ctx


def test_a_kids_channel_declares_made_for_kids_on_youtube(tmp_path):
    jobs, failed = publish_jobs(_episode(tmp_path, "kids"), False)
    assert not failed
    assert [meta["made_for_kids"] for _, _, meta, _ in jobs] == [True]


def test_a_general_or_family_channel_declares_not_made_for_kids(tmp_path):
    for audience in ("general", "family"):
        jobs, _ = publish_jobs(_episode(tmp_path / audience, audience), False)
        assert [meta["made_for_kids"] for _, _, meta, _ in jobs] == [False]


class FakeYouTube:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __call__(self, method, url, headers, body=None):
        self.calls.append((method, url, headers, body))
        if "oauth2" in url or "token" in url:
            return 200, {}, json.dumps({"access_token": "at", "expires_in": 3600}).encode()
        if method == "POST":
            return 200, {"Location": "https://upload.example/session"}, b""
        return 200, {}, json.dumps({"id": "vid123"}).encode()


def _sent_status(tmp_path: Path, meta: dict) -> dict:
    cs = tmp_path / "client_secret.json"
    cs.write_text(json.dumps({"installed": {"client_id": "id", "client_secret": "s"}}))
    tok = tmp_path / "token.json"
    tok.write_text(json.dumps({"refresh_token": "rt"}))
    fake = FakeYouTube()
    video = tmp_path / "m.mp4"
    video.write_bytes(b"\0" * 16)
    YouTubePublish(cs, tok, transport=fake).publish(video, {"title": "T", **meta})
    return json.loads(next(c[3] for c in fake.calls if c[0] == "POST" and "videos" in c[1]))["status"]


def test_the_upload_carries_the_made_for_kids_declaration(tmp_path):
    assert _sent_status(tmp_path, {"made_for_kids": True})["selfDeclaredMadeForKids"] is True
    assert _sent_status(tmp_path, {"made_for_kids": False})["selfDeclaredMadeForKids"] is False
    assert _sent_status(tmp_path, {})["selfDeclaredMadeForKids"] is False    # no audience said: not for kids


def test_readback_names_a_made_for_kids_setting_that_differs_from_the_declaration():
    held = lambda **st: {"snippet": {"title": "T"}, "status": {"privacyStatus": "unlisted", **st}}
    assert readback_findings({"title": "T", "privacy": "unlisted", "made_for_kids": True},
                             held(selfDeclaredMadeForKids=True, madeForKids=True)) == []
    assert readback_findings({"title": "T", "privacy": "unlisted", "made_for_kids": False},
                             held(selfDeclaredMadeForKids=False, madeForKids=False)) == []
    # YouTube's own classifier can set madeForKids over the declaration; the operator must know.
    assert readback_findings({"title": "T", "privacy": "unlisted", "made_for_kids": False},
                             held(selfDeclaredMadeForKids=False, madeForKids=True)) == [
        "made for kids: sent False, YouTube holds True"]
    assert readback_findings({"title": "T", "privacy": "unlisted", "made_for_kids": True},
                             held(selfDeclaredMadeForKids=False, madeForKids=False)) == [
        "made for kids: sent True, YouTube holds False"]


def test_kids_posts_are_held_to_youtubes_kids_quality_principles():
    good = {"title": "Bhima and the Hungry Ogre | Mahabharata for Kids",
            "caption": "Young Bhima learns that sharing a meal can end a quarrel.",
            "hashtags": ["#Mahabharata", "#KidsStories"], "tags": ["Mahabharata for kids", "Bhima story"]}
    assert check_kids_post("youtube-long", good) == []
    bait = {**good, "caption": "Comment below which brother you like and hit the bell!"}
    assert any("comment" in str(f) for f in check_kids_post("youtube-long", bait))
    loud = {**good, "title": "SHOCKING!!! Bhima GONE WRONG"}
    found = " ".join(str(f) for f in check_kids_post("youtube-long", loud))
    assert "sensational" in found and "capitals" in found
    stuffed = {**good, "tags": ["kids", "kids video", "kids cartoon", "kids story", "kids songs", "for kids"]}
    assert any("keyword stuffing" in str(f) for f in check_kids_post("youtube-long", stuffed))


def test_the_b10p_plan_check_applies_the_kids_rules_only_on_a_kids_channel():
    plan = {"posts": {"youtube-long": {"title": "SHOCKING Bhima", "caption": "c", "hashtags": []}}}
    assert check_publish_plan(plan, ("youtube-long",)) == []
    assert check_publish_plan(plan, ("youtube-long",), audience="kids")


def test_a_kids_post_that_breaks_the_rules_is_not_uploaded(tmp_path):
    ctx = _episode(tmp_path, "kids", plan={"youtube-long": {"title": "SHOCKING Bhima GONE WRONG",
                                                            "caption": "Comment below!", "hashtags": []}})
    jobs, failed = publish_jobs(ctx, False)
    assert jobs == [] and failed and "youtube-long" in failed[0]


def test_kids_advice_names_the_platforms_without_a_kids_setting(tmp_path):
    from studio.stages.publish import advice
    ctx = _episode(tmp_path, "kids")
    ctx.policy = ChannelPolicy.load(_channel(tmp_path, platforms=["youtube-long", "tiktok"], audience="kids"))
    out = " ".join(advice(ctx, []))
    assert "13" in out and "tiktok" in out


def test_every_brief_carries_the_channel_audience_and_motion(tmp_path):
    from studio.core import briefs
    from studio.core.schemas import Stage
    ch = _channel(tmp_path, audience="kids", motion="full", language="en")
    root = ch / "episodes" / "EP01"
    root.mkdir(parents=True)
    packet = briefs.build(briefs.SPECS[Stage.B3_SCRIPT], topic="Mahabharata", root=root,
                          fmt=Format.load("character-narrative"), pack=Pack.load("mythology"))
    assert packet["channel"]["audience"] == "kids" and packet["channel"]["made_for_kids"] is True
    assert packet["channel"]["motion"] == "full" and packet["channel"]["language"] == "en"


# --- motion ---------------------------------------------------------------------------------

def test_motion_defaults_to_mixed_and_full_lifts_the_hero_budget(tmp_path):
    fmt = Format.load("character-narrative")
    assert ChannelPolicy.load(tmp_path / "none").motion == "mixed"
    assert ChannelPolicy.load(tmp_path / "none").apply(fmt) == fmt     # no channel.yaml: the format unchanged
    full = ChannelPolicy.load(_channel(tmp_path, motion="full")).apply(fmt)
    assert full.full_motion is True and full.hero_shot_budget >= 500
    capped = ChannelPolicy.load(_channel(tmp_path, motion="full", hero_shot_budget=40)).apply(fmt)
    assert capped.hero_shot_budget == 40                               # an explicit budget still wins
    with pytest.raises(ValueError, match="motion"):
        ChannelPolicy.load(_channel(tmp_path, motion="lots"))


def test_a_channel_can_state_its_measured_gpu_hours(tmp_path):
    fmt = Format.load("character-narrative")
    assert ChannelPolicy.load(_channel(tmp_path, gpu_budget_hours=16)).apply(fmt).gpu_budget_hours == 16.0
    with pytest.raises(ValueError, match="gpu_budget_hours"):
        ChannelPolicy.load(_channel(tmp_path, gpu_budget_hours=0))


def test_a_channel_can_shorten_the_episode_and_the_script_check_follows(tmp_path):
    from studio.checks.packaging import WPM, check_script_length
    fmt = Format.load("character-narrative")
    four_minutes = [{"text": " ".join(["word"] * (4 * WPM))}]
    assert check_script_length(four_minutes, fmt)                   # the format's 7-10 refuses it
    kids = ChannelPolicy.load(_channel(tmp_path, length_minutes=[3, 5])).apply(fmt)
    assert kids.length_minutes == (3, 5) and check_script_length(four_minutes, kids) == []
    assert ChannelPolicy.load(_channel(tmp_path, audience="kids")).apply(fmt).length_minutes == (7, 10)
    for bad in ([5, 3], [0, 4], [3], "3-5", [3.5, 5]):
        with pytest.raises(ValueError, match="length_minutes"):
            ChannelPolicy.load(_channel(tmp_path, length_minutes=bad))


def _board(*motions: str) -> dict:
    return {"style": "3D animated, warm light", "shots": [
        {"chunk": i, "prompt": "Bhima runs across the palace courtyard", "character_ids": ["bhima"],
         "motion": m, **({"drawn": {"page": "p.html"}} if m == "drawn" else {})}
        for i, m in enumerate(motions)]}


def test_a_full_motion_storyboard_refuses_a_still_shot():
    script = [{"text": f"line {i}"} for i in range(3)]
    fmt = Format.load("character-narrative")
    full = ChannelPolicy(slug="c", motion="full").apply(fmt)
    assert check_storyboard(_board("aivideo", "presenter", "aivideo"), script, {"bhima"}, full) == []
    found = check_storyboard(_board("aivideo", "kenburns", "aivideo"), script, {"bhima"}, full)
    assert [f.check for f in found] == ["motion"] and "shot 1" in found[0].detail
    # A mixed channel keeps the old rule: stills are fine, AI video stays inside the budget.
    assert check_storyboard(_board("kenburns", "kenburns", "aivideo"), script, {"bhima"}, fmt) == []


def test_full_motion_speaking_shots_need_a_talking_renderer(tmp_path):
    from studio.core.briefs import full_motion_findings
    board = _board("aivideo", "presenter")
    without = ChannelPolicy(slug="c", motion="full")
    assert [f.check for f in full_motion_findings(board, without)] == ["motion"]
    assert full_motion_findings(board, ChannelPolicy(slug="c", motion="full", presenter_render="cartoon-v2")) == []
    assert full_motion_findings(board, ChannelPolicy(slug="c")) == []      # a mixed channel is not asked
