"""The autonomous channel (AUTONOMY-PLAN): policy, auto locks, veto, the policy and
quality checks, and a topic going from the backlog to every platform with no person.
Known-bad and known-good for each check."""

import json
import time

import pytest

from studio import __main__ as cli
from studio.checks import policy as pol
from studio.checks import quality as q
from studio.core.config import ChannelPolicy, Format
from studio.core.state import Store

ALL = ["youtube-long", "youtube_shorts", "instagram_reels", "facebook_reels", "tiktok", "linkedin"]


@pytest.fixture
def studio(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "DB", tmp_path / "studio.db")
    monkeypatch.setattr(cli, "ROOT", tmp_path)

    def call(*argv) -> tuple[int, dict]:
        code = cli.main(["--json", *argv])
        out = capsys.readouterr().out
        return code, json.loads(out) if out.strip().startswith("{") else {}

    return call


def _auto_channel(root, slug, **extra):
    d = root / "channels" / slug
    d.mkdir(parents=True, exist_ok=True)
    cfg = {"lock_policy": "auto", "platforms": ALL, "veto_hours": 0, "min_gap_minutes": 0,
           "daily_caps": {p: 50 for p in ALL}, **extra}
    (d / "channel.yaml").write_text(json.dumps(cfg))   # JSON is YAML
    return d


# -- policy file --------------------------------------------------------------

def test_no_channel_file_is_the_manual_studio(tmp_path):
    p = ChannelPolicy.load(tmp_path / "none")
    assert not p.auto and p.platforms == ("youtube-long",) and p.visibility == "unlisted"


def test_channel_file_rejects_unknown_values(tmp_path):
    for bad in ({"lock_policy": "yolo"}, {"platforms": ["myspace"]}, {"visibility": "everyone"}):
        (tmp_path / "channel.yaml").write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            ChannelPolicy.load(tmp_path)


# -- locks ------------------------------------------------------------------------

def test_a_gates_decision_counts_only_where_the_policy_allows_it(tmp_path):
    st = Store(tmp_path / "s.db")
    st.record_gate("ep", "LOCK3_MASTER", 1, {"total": 90}, decided_by="gates:studio-qc")
    assert st.gate_is_open("ep", "LOCK3_MASTER")
    assert not st.gate_is_open("ep", "LOCK3_MASTER", human_only=True)
    assert st.gate_is_open("ep", "LOCK3_MASTER", human_only=True, allow_gates=True)
    st.record_gate("ep", "LOCK1_SCRIPT", 1, {"total": 90}, decided_by="auto:dev")
    assert not st.gate_is_open("ep", "LOCK1_SCRIPT", human_only=True, allow_gates=True)


def test_a_veto_shuts_the_lock_and_only_a_person_reopens_it(tmp_path):
    st = Store(tmp_path / "s.db")
    st.record_gate("ep", "LOCK3_MASTER", 1, {"total": 90}, decided_by="gates:studio-qc")
    st.veto("ep", "LOCK3_MASTER", "pawan", "wrong tone")
    assert st.gate_vetoed("ep", "LOCK3_MASTER")
    assert not st.gate_is_open("ep", "LOCK3_MASTER", human_only=True, allow_gates=True)
    assert st.gate_decision("ep", "LOCK3_MASTER") is None
    st.record_gate("ep", "LOCK3_MASTER", 3, {"total": None}, decided_by="pawan")
    assert st.gate_is_open("ep", "LOCK3_MASTER", human_only=True)


# -- policy checks ----------------------------------------------------------------

def test_sensitive_topics_are_classified():
    assert pol.classify_topic("How to start investing in index funds") == ["finance"]
    assert "health" in pol.classify_topic("Diabetes symptoms explained")
    assert pol.classify_topic("Why the Roman roads were straight") == []


def test_a_monetised_host_channel_refuses_a_finance_topic_and_a_product_channel_does_not():
    fmt = Format.load("presenter")
    demand = {"topic": "Best stocks to buy", "angle": "returns", "sensitive_category": "none"}
    assert pol.check_topic_policy(demand, ChannelPolicy(slug="x"), fmt)
    assert pol.check_topic_policy({**demand, "sensitive_category": "finance"}, ChannelPolicy(slug="x"), fmt)
    assert not pol.check_topic_policy(demand, ChannelPolicy(slug="x", monetised=False), fmt)
    assert not pol.check_topic_policy({"topic": "How bridges stand", "angle": "a"}, ChannelPolicy(slug="x"), fmt)


def test_the_host_never_speaks_as_the_expert():
    bad = [{"text": "As your doctor, I recommend taking this daily."}]
    good = [{"text": "Doctors in the 2019 trial reported fewer symptoms."}]
    assert pol.check_persona_claims(bad, ChannelPolicy(slug="x"))
    assert not pol.check_persona_claims(good, ChannelPolicy(slug="x"))


def test_variety_flags_a_repeated_title_and_opening():
    hist = [{"episode": "EP01", "title": "Why Rome built straight roads", "opening": "Rome built roads straight."}]
    same = pol.check_variety({"titles": ["Why Rome built straight roads"]},
                             [{"text": "Rome built roads straight."}], hist)
    assert len(same) == 2
    assert not pol.check_variety({"titles": ["How tides follow the moon"]}, [{"text": "The sea rises."}], hist)


def test_promise_must_be_said():
    pk = {"promise": "why volcanoes erupt under oceans"}
    assert pol.check_promise(pk, [{"text": "Let us talk about cats."}])
    assert not pol.check_promise(pk, [{"text": "Volcanoes erupt under oceans because of plates."}])


def test_word_error_rate_ignores_punctuation_and_counts_swaps():
    assert pol.word_error_rate("Hello, world!", "hello world") == 0.0
    assert pol.word_error_rate("one two three four", "one too three four") == 0.25


def test_publish_plan_needs_every_platform_and_distinct_captions():
    plan = {"posts": {"tiktok": {"caption": "same"}, "linkedin": {"caption": "same"}}}
    found = [f.check for f in pol.check_publish_plan(plan, ("tiktok", "linkedin", "youtube-long"))]
    assert found.count("plan") == 2


# -- quality ----------------------------------------------------------------------

def test_an_unmeasured_real_presenter_master_is_a_finding_not_a_pass():
    _, found = q.master_measurements({"wer": [None]}, [{"idx": 0, "confidence": None}],
                                     [{"idx": 0, "similarity": None}], presenter_shots=1, real=True,
                                     policy=ChannelPolicy(slug="x"))
    assert {f.check for f in found} == {"asr", "lipsync", "identity"}


def test_a_presenter_shot_too_short_for_syncnet_is_recorded_unmeasurable_and_does_not_block():
    # 1238 ms is 31 frames at 25 fps; SyncNet needs a 16-frame window with 8 frames of offset search either side.
    shots = [{"idx": 2, "start_ms": 6317, "end_ms": 7555}, {"idx": 3, "start_ms": 7555, "end_ms": 9935}]
    log = q.mark_unmeasurable([{"idx": 2, "confidence": None}, {"idx": 3, "confidence": 1.0}], shots)
    assert log[0]["measurable"] is False and "1238 ms" in log[0]["reason"]
    assert "reason" not in log[1]
    _, found = q.master_measurements({"wer": [0.0]}, log, [], presenter_shots=2, real=True,
                                     policy=ChannelPolicy(slug="x", require_identity_check=False))
    assert not [f for f in found if f.check == "lipsync"]


def test_a_long_enough_presenter_shot_with_no_lipsync_still_blocks():
    shots = [{"idx": 0, "start_ms": 0, "end_ms": q.SYNCNET_MIN_MS}]
    log = q.mark_unmeasurable([{"idx": 0, "confidence": None}], shots)
    assert "measurable" not in log[0]
    _, found = q.master_measurements({"wer": [0.0]}, log, [], presenter_shots=1, real=True,
                                     policy=ChannelPolicy(slug="x", require_identity_check=False))
    assert [f.check for f in found] == ["lipsync"]


def test_a_measured_good_master_scores_high_and_a_mispronounced_one_is_flagged():
    score, found = q.master_measurements({"wer": [0.02, 0.0]}, [], [], presenter_shots=0, real=True,
                                         policy=ChannelPolicy(slug="x"))
    assert not found and score >= 98
    _, found = q.master_measurements({"wer": [0.4]}, [], [], presenter_shots=0, real=True,
                                     policy=ChannelPolicy(slug="x"))
    assert [f.check for f in found] == ["asr"]


def test_picture_score_falls_with_slideshow_share_and_the_editor_caps_it():
    assert q.picture_score(0.0, None) == 100.0
    assert q.picture_score(0.6, None) == 70.0
    assert q.picture_score(0.0, {"score": 75}) == 75.0


# -- the CLI levers -------------------------------------------------------------

def test_backlog_runs_one_item_at_a_time(studio):
    assert studio("backlog", "add", "How tides work", "--channel", "sea")[0] == 0
    studio("backlog", "add", "Why the sea is salty", "--channel", "sea")
    _, first = studio("backlog", "next", "--channel", "sea")
    assert first["item"]["topic"] == "How tides work" and first["item"]["episode"] == 1
    assert first["make"][:3] == ["studio", "make", "How tides work"]
    _, again = studio("backlog", "next", "--channel", "sea")
    assert again["item"]["id"] == first["item"]["id"], "a running item resumes, it is not skipped"
    studio("backlog", "done", "--channel", "sea", "--id", first["item"]["id"])
    _, second = studio("backlog", "next", "--channel", "sea")
    assert second["item"]["topic"] == "Why the sea is salty" and second["item"]["episode"] == 2


def test_backlog_refuses_an_unknown_kind(studio):
    with pytest.raises(SystemExit):
        studio("backlog", "add", "x", "--channel", "c", "--kind", "opera")


def test_pause_needs_a_channel_that_exists(studio):
    assert studio("pause", "ghost")[0] == 1


# -- end to end ------------------------------------------------------------------

def test_a_topic_reaches_every_platform_with_no_person(studio, tmp_path):
    """The operator's decision of 2026-11-18: topic in, result out. A mock walk on an
    auto channel opens every lock on the gates' own decision and posts to all six."""
    _auto_channel(tmp_path, "talk")
    code, out = studio("make", "How tides work", "--kind", "talk", "--channel", "talk", "--providers", "mock")
    assert code == 0, out
    root = tmp_path / "channels" / "talk" / "episodes" / "EP01"
    posted = json.loads((root / "posted.json").read_text())
    assert {p["platform"] for p in posted} == set(ALL)
    st = Store(cli.DB)
    decided = {g: st.gate_decision("talk-EP01", g)[0] for g in ("LOCK1_SCRIPT", "LOCK2_PICTURE", "LOCK3_MASTER")}
    st.close()
    assert all(d.startswith("gates:") for d in decided.values()), decided
    # The host format re-drew the presenter shots' mouths and recorded the measurement.
    assert json.loads((root / "lipsync.json").read_text())
    assert (root / "review" / "master_sheet.jpg").exists()
    captions = [json.loads(p.read_text()) for p in (root / "drop").glob("*.caption.txt")]
    assert captions and all("Made with AI" in c["caption"] for c in captions)
    _, rep = studio("report", "--channel", "talk")
    assert rep["episodes"] == 1 and (tmp_path / "data" / "reports" / "talk.html").exists()


def test_a_sensitive_topic_is_refused_before_anything_is_made(studio, tmp_path):
    _auto_channel(tmp_path, "money")
    code, out = studio("make", "Best stocks to invest in", "--kind", "talk", "--channel", "money",
                       "--providers", "mock")
    assert code == 2 and "A1 refused" in out["blocked"]
    assert not (tmp_path / "channels" / "money" / "episodes" / "EP01" / "script.json").exists()


@pytest.mark.slow
def test_the_veto_window_holds_the_publish_and_a_veto_stops_it(studio, tmp_path):
    _auto_channel(tmp_path, "win", veto_hours=6, platforms=["youtube-long"])
    code, out = studio("run", "--topic", "How tides work", "--channel", "win", "--providers", "mock",
                       "--format", "data-explainer", "--pack", "geography-economics")
    assert code == 2 and "scheduled" in out["blocked"]
    assert studio("veto", "win-EP01", "--as", "pawan")[0] == 0
    code, out = studio("run", "--topic", "How tides work", "--channel", "win", "--providers", "mock",
                       "--format", "data-explainer", "--pack", "geography-economics")
    assert code == 2 and "vetoed: LOCK3_MASTER" in out["blocked"]
    root = tmp_path / "channels" / "win" / "episodes" / "EP01"
    assert not (root / "posted.json").exists()


@pytest.mark.slow
def test_a_paused_channel_renders_but_does_not_publish(studio, tmp_path):
    _auto_channel(tmp_path, "hold", platforms=["youtube-long"])
    args = ("run", "--topic", "How tides work", "--channel", "hold", "--providers", "mock",
            "--format", "data-explainer", "--pack", "geography-economics")
    # The first run creates the channel; pause it, then the walk must stop at B11.
    st = Store(cli.DB)
    st.upsert_channel(id="hold", name="hold", pack="geography-economics", format="data-explainer", status="live")
    st.close()
    assert studio("pause", "hold")[0] == 0
    code, out = studio(*args)
    assert code == 2 and "paused" in out["blocked"]
    assert (tmp_path / "channels" / "hold" / "episodes" / "EP01" / "master.mp4").exists()
    studio("resume", "hold")
    assert studio(*args)[0] == 0


def test_a_failing_platform_does_not_cost_the_others_their_post(tmp_path):
    """One platform's outage is retried on the next walk; the rest are posted once."""
    from studio.core.context import Context
    from studio.core.config import Pack
    from studio.core.errors import GateBlocked
    from studio.stages.publish import b11_distribute
    from studio.providers.mock import MockPublish
    root = tmp_path / "channels" / "c" / "episodes" / "EP01"
    root.mkdir(parents=True)
    (root / "master.mp4").write_bytes(b"m")
    (root / "v00.mp4").write_bytes(b"v")
    (root / "packaging.json").write_text(json.dumps({"titles": ["T"], "promise": "p"}))
    (root / "verticals.json").write_text(json.dumps([{"file": str(root / "v00.mp4"),
                                                      "hooks": {"tiktok": "h", "linkedin": "h2"}}]))
    st = Store(tmp_path / "s.db")
    for g in ("LOCK1_SCRIPT", "LOCK2_PICTURE", "LOCK3_MASTER"):
        st.record_gate("ep", g, 1, {"total": 90}, decided_by="gates:x")

    class Down:
        def publish(self, *a):
            raise RuntimeError("503")

    policy = ChannelPolicy(slug="c", lock_policy="auto", platforms=("youtube-long", "tiktok", "linkedin"))
    ctx = Context(episode_id="ep", topic="t", root=root, store=st, cas=None, fmt=Format.load("data-explainer"),
                  pack=Pack.load("geography-economics"), policy=policy,
                  providers={"publish": MockPublish(root / "drop"), "publishers": {"tiktok": Down()}})
    with pytest.raises(GateBlocked, match="1 failed"):
        b11_distribute(ctx)
    posted = {r[0] for r in st.conn.execute("SELECT platform FROM posts")}
    assert posted == {"youtube-long", "linkedin"}
    ctx.providers["publishers"] = {}
    b11_distribute(ctx)
    assert {r[0] for r in st.conn.execute("SELECT platform FROM posts")} == {"youtube-long", "linkedin", "tiktok"}
    assert st.conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0] == 3


def test_metrics_reads_every_platform_and_keeps_going_when_one_fails(studio, tmp_path):
    from studio.autopilot import cmd_metrics
    import argparse
    st = Store(cli.DB)
    st.record_post("ep", "youtube-long", "sha", "VID1")
    st.record_post("ep", "instagram_reels", "sha3", "IG1")
    st.record_post("ep", "linkedin", "sha4", "urn:li:share:1")
    st.record_post("ep", "tiktok", "sha2", "mock://x")
    st.close()

    class Pub:
        def __init__(self, stats, comments=()):
            self.stats, self.said = stats, list(comments)

        def insights(self, ids):
            if self.stats is None:
                raise RuntimeError("token expired")
            return {i: self.stats for i in ids}

        def comments(self, post_id, limit=50):
            return self.said

    pubs = {"youtube": Pub({"views": 42}, [{"text": "great", "at": "x"}]), "instagram_reels": Pub({"views": 7}),
            "linkedin": Pub(None)}
    assert cmd_metrics(argparse.Namespace(json=True), publishers=pubs) == 1
    st = Store(cli.DB)
    views = dict(st.conn.execute("SELECT external_id, views FROM posts").fetchall())
    st.close()
    assert views == {"VID1": 42, "IG1": 7, "urn:li:share:1": None, "mock://x": None}
    saved = json.loads((tmp_path / "data" / "metrics" / "latest.json").read_text())
    assert saved["errors"] == {"linkedin": "token expired"}
    yt = next(p for p in saved["posts"] if p["external_id"] == "VID1")
    assert yt["comments"] == [{"text": "great", "at": "x"}]


def test_an_auto_channel_spaces_its_posts_and_keeps_to_the_daily_cap(tmp_path):
    st = Store(tmp_path / "s.db")
    st.upsert_channel(id="c", name="c", status="live")
    st.conn.execute("INSERT INTO series(id, channel_id) VALUES ('s', 'c')")
    st.conn.execute("INSERT INTO episodes(id, series_id) VALUES ('c-EP01', 's')")
    assert st.next_post_slot("c", "tiktok", 2, 60) is None
    st.record_post("c-EP01", "tiktok", "a", "T1")
    assert st.next_post_slot("c", "tiktok", 2, 60) is not None      # spacing
    assert st.next_post_slot("c", "tiktok", 2, 0) is None
    st.record_post("c-EP01", "tiktok", "b", "T2")
    slot = st.next_post_slot("c", "tiktok", 2, 0)                     # the cap
    assert slot and slot > time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() + 86000))
    assert st.next_post_slot("c", "linkedin", 1, 0) is None           # per platform
    assert st.next_post_slot("other", "tiktok", 2, 0) is None         # per channel
    st.close()


def test_a_burst_of_verticals_is_held_for_later_slots(studio, tmp_path):
    _auto_channel(tmp_path, "slow", daily_caps={p: 1 for p in ALL}, min_gap_minutes=60)
    code, out = studio("make", "How tides work", "--kind", "talk", "--channel", "slow", "--providers", "mock")
    assert code == 2 and "scheduled:" in out["blocked"] and "next slot" in out["blocked"], out
    posted = json.loads((tmp_path / "channels" / "slow" / "episodes" / "EP01" / "posted.json").read_text())
    assert sorted(p["platform"] for p in posted) == sorted(ALL)        # one each, the rest wait
    code, out = studio("make", "How tides work", "--kind", "talk", "--channel", "slow", "--providers", "mock")
    assert code == 2 and "scheduled:" in out["blocked"]                  # a re-run posts nothing early


def test_daily_caps_must_name_known_platforms(tmp_path):
    _auto_channel(tmp_path, "bad", daily_caps={"myspace": 1})
    with pytest.raises(ValueError, match="daily_caps"):
        ChannelPolicy.load(tmp_path / "channels" / "bad")


# -- review ingest ----------------------------------------------------------------

def test_a_review_of_an_old_master_is_refused_and_a_passed_flag_is_recomputed(tmp_path):
    from studio.core.briefs import SPECS, target_sha, validate
    from studio.core.config import Pack
    from studio.core.schemas import Stage
    root = tmp_path / "channels" / "c" / "episodes" / "EP01"
    root.mkdir(parents=True)
    (root / "master.mp4").write_bytes(b"new master")
    fmt, pack = Format.load("presenter"), Pack.load("general")
    stale = {"target_sha": "0" * 16, "score": 95, "issues": [], "passed": True, "worst": WORST,
             "dimensions": {"promise": 9, "host": 9, "artefacts": 9, "voice": 9}}
    _, found = validate(SPECS[Stage.B9Q_QC_REVIEW], stale, root=root, fmt=fmt, pack=pack)
    assert [f.check for f in found] == ["stale"]
    low = {**stale, "target_sha": target_sha(Stage.B9Q_QC_REVIEW, root), "score": 50}
    data, found = validate(SPECS[Stage.B9Q_QC_REVIEW], low, root=root, fmt=fmt, pack=pack)
    assert data["passed"] is False, "an agent may judge, but not pass a review its own score fails"


WORST = [{"where": f"shot {i}", "problem": f"problem number {i}", "fix": f"the fix for {i}"} for i in range(3)]


def test_the_critique_loop_fails_a_review_with_any_dimension_under_8_and_keeps_its_lessons(tmp_path):
    """Task 10: a high total cannot carry one weak dimension; the review must score exactly the
    brief's dimensions and name three problems; and what it found reaches the next script and
    storyboard briefs through the channel's lessons file."""
    from studio.core import lessons
    from studio.core.briefs import SPECS, build, target_sha, validate
    from studio.core.config import Pack
    from studio.core.schemas import Stage
    root = tmp_path / "channels" / "c" / "episodes" / "EP01"
    root.mkdir(parents=True)
    (root / "master.mp4").write_bytes(b"master")
    fmt, pack, spec = Format.load("presenter"), Pack.load("general"), SPECS[Stage.B9Q_QC_REVIEW]
    good = {"target_sha": target_sha(Stage.B9Q_QC_REVIEW, root), "score": 95, "passed": False, "worst": WORST,
            "dimensions": {"promise": 9, "host": 8, "artefacts": 10, "voice": 8}}
    data, found = validate(spec, good, root=root, fmt=fmt, pack=pack)
    assert found == [] and data["passed"] is True
    weak = {**good, "passed": True, "dimensions": {**good["dimensions"], "host": 7}}
    data, found = validate(spec, weak, root=root, fmt=fmt, pack=pack)
    assert found == [] and data["passed"] is False
    renamed = {**good, "dimensions": {"promise": 9, "host": 9, "artefacts": 9, "sound": 9}}
    assert [f.check for f in validate(spec, renamed, root=root, fmt=fmt, pack=pack)[1]] == ["dimensions"]
    assert validate(spec, {**good, "worst": WORST[:2]}, root=root, fmt=fmt, pack=pack)[1]
    assert validate(spec, {**good, "dimensions": {**good["dimensions"], "voice": 11}},
                    root=root, fmt=fmt, pack=pack)[1]

    lessons.record(root, "B9Q", WORST)
    lessons.record(root, "B9Q", WORST[1:] + WORST[:1])          # a re-review replaces its entry
    ep2 = root.parent / "EP02"
    ep2.mkdir()
    script_brief = build(SPECS[Stage.B3_SCRIPT], topic="t", root=ep2, fmt=fmt, pack=pack)
    assert [e["worst"][0]["where"] for e in script_brief["lessons"]] == ["shot 1"]
    assert build(SPECS[Stage.B1_PACKAGE], topic="t", root=ep2, fmt=fmt, pack=pack)["lessons"] == []
    qc_brief = build(spec, topic="t", root=ep2, fmt=fmt, pack=pack)
    assert qc_brief["review_dimensions"] == ["promise", "host", "artefacts", "voice"]
    assert qc_brief["critique_floor"] == 8


def test_an_agent_walk_on_an_auto_channel_waits_for_the_fact_checker(studio, tmp_path):
    """After the critic, LOCK 1 on an auto channel needs the fact-check and compliance
    reviews of the current script; a missing one names its agent."""
    from studio.core.schemas import Stage
    from studio.core.state import Store as S
    from studio.pipeline import AwaitingAgent, Context, b4_script_review
    from studio.core.config import Pack
    from studio.core.briefs import script_sha
    root = _auto_channel(tmp_path, "af") / "episodes" / "EP01"
    root.mkdir(parents=True)
    (root / "script.json").write_text(json.dumps([{"text": "Tides follow the moon.", "source_ids": ["s0"]}]))
    (root / "packaging.json").write_text(json.dumps({"titles": ["Tides"], "promise": "why tides follow the moon"}))
    (root / "sources.json").write_text(json.dumps([{"id": "s0", "tier": "academic", "title": "t", "url": "u"}]))
    (root / "critique.json").write_text(json.dumps({"total": 90, "script_sha": script_sha(root)}))
    ctx = Context(episode_id="af-EP01", topic="t", root=root, store=S(tmp_path / "x.db"), cas=None,
                  fmt=Format.load("presenter"), pack=Pack.load("general"), providers={},
                  text_mode="agent", policy=ChannelPolicy.load(root.parents[1]))
    with pytest.raises(AwaitingAgent) as e:
        b4_script_review(ctx)
    assert e.value.stage is Stage.B4F_FACTCHECK and e.value.agent == "studio-factcheck"


def test_doctor_names_each_missing_platform_token(tmp_path):
    from studio.doctor import platform_checks
    (tmp_path / "meta").mkdir()
    (tmp_path / "meta" / "token.json").write_text("{}")
    got = {c.name: c.ok for c in platform_checks(("youtube-long", "instagram_reels", "tiktok"), tmp_path)}
    assert got == {"instagram_reels token": True, "tiktok token": False}


def test_a_re_cut_never_posts_the_same_episode_twice(tmp_path):
    from studio.core.context import Context
    from studio.core.config import Pack
    from studio.stages.publish import b11_distribute
    root = tmp_path / "channels" / "c" / "episodes" / "EP01"
    root.mkdir(parents=True)
    (root / "master.mp4").write_bytes(b"first cut")
    (root / "packaging.json").write_text(json.dumps({"titles": ["T"], "promise": "p"}))
    (root / "verticals.json").write_text("[]")
    st = Store(tmp_path / "s.db")
    for g in ("LOCK1_SCRIPT", "LOCK2_PICTURE", "LOCK3_MASTER"):
        st.record_gate("ep", g, 1, {"total": 90}, decided_by="gates:x")

    class Pub:
        calls = []

        def publish(self, video, meta):
            self.calls.append(video.read_bytes())
            return f"id{len(self.calls)}"

    pub = Pub()
    ctx = Context(episode_id="ep", topic="t", root=root, store=st, cas=None, fmt=Format.load("data-explainer"),
                  pack=Pack.load("geography-economics"),
                  policy=ChannelPolicy(slug="c", platforms=("youtube-long",)),
                  providers={"publish": pub, "publishers": {}})
    b11_distribute(ctx)
    (root / "master.mp4").write_bytes(b"re-cut")
    b11_distribute(ctx)
    assert pub.calls == [b"first cut"]
    assert st.slot_post("ep", "youtube-long", "master.mp4") == "id1"


DEMO = {"structure": "question_answer", "opening": "host", "ending": "summary",
        "host_share": "mostly_host", "cutaway": "data", "rhythm": "steady"}


def test_a_storyboard_must_tell_its_episode_differently_from_the_channel_demo(tmp_path):
    """Task 10 (09-LANDSCAPE item 15): the look rules reach the director in full, the demo only
    by path; a channel with a demo refuses a treatment that changes fewer than four of its six
    aspects, or one that names an opening shot 0 does not have."""
    from studio.core.briefs import SPECS, _checks, build
    from studio.core.config import Pack
    from studio.core.schemas import Stage
    ch = tmp_path / "channels" / "c"
    ep = ch / "episodes" / "EP02"
    ep.mkdir(parents=True)
    (ep / "cast.json").write_text("[]")
    (ep / "script.json").write_text(json.dumps([{"text": "Hello."}]))
    fmt, pack = Format.load("presenter"), Pack.load("general")
    board = {"style": "35mm lens", "shots": [{"chunk": 0, "prompt": "a quiet harbour at dawn"}]}
    check = lambda b: [f.detail for f in _checks(Stage.B4S_STORYBOARD, b, root=ep, fmt=fmt, pack=pack)
                       if f.check == "treatment"]
    assert check(board) == [], "a channel without a demo asks for no treatment"
    brief = build(SPECS[Stage.B4S_STORYBOARD], topic="t", root=ep, fmt=fmt, pack=pack)
    assert brief["style_rules"] is None and brief["demo"] is None

    (ch / "STYLE.md").write_text("Warm 35mm daylight. Drawn pages use the channel's two inks.")
    (ch / "demo.json").write_text(json.dumps({"episode": "EP01", "treatment": DEMO}))
    brief = build(SPECS[Stage.B4S_STORYBOARD], topic="t", root=ep, fmt=fmt, pack=pack)
    assert "two inks" in brief["style_rules"] and brief["demo"].endswith("demo.json")
    assert "EP01" not in json.dumps(brief), "the demo is not inlined in the brief"
    assert build(SPECS[Stage.B3_SCRIPT], topic="t", root=ep, fmt=fmt, pack=pack)["style_rules"] is None

    assert "must carry a treatment" in check(board)[0]
    three = {**DEMO, "structure": "countdown", "ending": "twist", "rhythm": "punchy", "opening": "picture"}
    assert check({**board, "treatment": three}) == []
    near = {**three, "rhythm": "steady"}
    assert check({**board, "treatment": near}) == [
        "the treatment matches the demo (EP01) in host_share, cutaway, rhythm; change at least 1 of them"]
    host = {**three, "opening": "host", "cutaway": "map"}
    assert check({**board, "treatment": host}) == ["the treatment opens on 'host' but shot 0 is 'picture'"]
    demo_ep = ch / "episodes" / "EP01"
    demo_ep.mkdir()
    for name in ("cast.json", "script.json"):
        (demo_ep / name).write_text((ep / name).read_text())
    assert [f for f in _checks(Stage.B4S_STORYBOARD, {**board, "treatment": DEMO}, root=demo_ep, fmt=fmt,
                               pack=pack) if f.check == "treatment"] == [], "the demo matches itself"


def test_a_manual_channel_that_names_its_platforms_posts_only_there(tmp_path):
    """A long-form product channel naming only youtube-long never posts its auto-cut verticals."""
    from studio.core.context import Context
    from studio.core.config import Pack
    from studio.stages.publish import b11_distribute
    from studio.providers.mock import MockPublish
    root = tmp_path / "channels" / "c" / "episodes" / "EP01"
    root.mkdir(parents=True)
    (root / "master.mp4").write_bytes(b"m")
    (root / "v00.mp4").write_bytes(b"v")
    (root / "packaging.json").write_text(json.dumps({"titles": ["T"], "promise": "p"}))
    (root / "verticals.json").write_text(json.dumps([{"file": str(root / "v00.mp4"),
                                                      "hooks": {"youtube_shorts": "h", "tiktok": "h2"}}]))
    (tmp_path / "channels" / "c" / "channel.yaml").write_text(json.dumps({"platforms": ["youtube-long"]}))
    st = Store(tmp_path / "s.db")
    for g in ("LOCK1_SCRIPT", "LOCK2_PICTURE", "LOCK3_MASTER"):
        st.record_gate("ep", g, 1, {"total": None, "manual": True}, decided_by="operator")
    policy = ChannelPolicy.load(tmp_path / "channels" / "c")
    assert not policy.auto and policy.platforms_named
    ctx = Context(episode_id="ep", topic="t", root=root, store=st, cas=None, fmt=Format.load("data-explainer"),
                  pack=Pack.load("geography-economics"), policy=policy,
                  providers={"publish": MockPublish(root / "drop"), "publishers": {}})
    b11_distribute(ctx)
    assert {r[0] for r in st.conn.execute("SELECT platform FROM posts")} == {"youtube-long"}
    assert not ChannelPolicy.load(tmp_path / "nothing").platforms_named


def test_a_local_dry_run_post_never_stands_in_for_a_real_upload(tmp_path):
    """A `--providers local` walk records mock:// ids; a later real publish must still upload,
    and a real id, once recorded, still stops a second upload."""
    st = Store(tmp_path / "s.db")
    st.record_post("ep", "youtube-long", "sha1", "mock:///tmp/drop/master.mp4", slot="master.mp4")
    assert st.posted_id("ep", "youtube-long", "sha1") == "mock:///tmp/drop/master.mp4"     # dry runs: as before
    assert st.posted_id("ep", "youtube-long", "sha1", real=True) is None
    assert st.slot_post("ep", "youtube-long", "master.mp4", real=True) is None
    st.record_post("ep", "youtube-long", "sha1", "yt:abc", slot="master.mp4")
    assert st.posted_id("ep", "youtube-long", "sha1", real=True) == "yt:abc"
    assert st.slot_post("ep", "youtube-long", "master.mp4", real=True) == "yt:abc"
