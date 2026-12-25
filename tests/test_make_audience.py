"""`studio make --audience kids`: the operator's topic line ("Mahabharat — kids entertainment") sets the
channel up in the same command, so A1's brief already says made for kids and full motion. An existing
channel.yaml is the operator's: a flag that disagrees with it is refused, never written over."""

from __future__ import annotations

import json

import pytest

from studio import __main__ as cli
from studio.core.config import ChannelPolicy


@pytest.fixture
def studio(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "DB", tmp_path / "studio.db")
    monkeypatch.setattr(cli, "ROOT", tmp_path)

    def call(*argv):
        code = cli.main(["--json", *argv])
        return code, json.loads(capsys.readouterr().out)
    return call


def test_a_new_kids_channel_gets_the_kids_template(studio, tmp_path):
    code, out = studio("make", "Mahabharata", "--kind", "epic", "--channel", "maha-kids",
                       "--audience", "kids", "--providers", "mock")
    assert code in (0, 2, 4), out
    path = tmp_path / "channels" / "maha-kids" / "channel.yaml"
    policy = ChannelPolicy.load(path.parent)
    assert policy.made_for_kids and policy.motion == "full" and policy.presenter_render == "cartoon-v2-wide"
    assert policy.art_style == "animated-3d" and policy.gpu_budget_hours == 16
    lo, hi = policy.length_minutes          # 3-5 minutes, so the 16 hours buy a whole episode
    assert (lo, hi) == (3, 5) and policy.gpu_budget_hours / ((lo + hi) / 2) <= 4.0
    assert "Mahabharata" in path.read_text()


def test_motion_mixed_on_a_new_kids_channel_is_kept(studio, tmp_path):
    studio("make", "Panchatantra", "--kind", "epic", "--channel", "tales", "--audience", "kids",
           "--motion", "mixed", "--providers", "mock")
    policy = ChannelPolicy.load(tmp_path / "channels" / "tales")
    assert policy.made_for_kids and policy.motion == "mixed"


def test_a_new_general_full_motion_channel_names_the_renderers(studio, tmp_path):
    studio("make", "The Odyssey", "--kind", "epic", "--channel", "odyssey", "--motion", "full", "--providers", "mock")
    policy = ChannelPolicy.load(tmp_path / "channels" / "odyssey")
    assert policy.audience == "general" and policy.motion == "full"
    assert policy.hero_video == "wan-2.2-i2v-a14b" and policy.presenter_render is None


def test_a_flag_that_disagrees_with_channel_yaml_is_refused_and_nothing_is_written(studio, tmp_path):
    ch = tmp_path / "channels" / "ramayana"
    ch.mkdir(parents=True)
    (ch / "channel.yaml").write_text("audience: general\n")
    code, out = studio("make", "Ramayana", "--kind", "epic", "--channel", "ramayana", "--audience", "kids",
                       "--providers", "mock")
    assert code == 2 and "audience: general" in out["error"] and "channel.yaml" in out["error"]
    assert (ch / "channel.yaml").read_text() == "audience: general\n"
    assert not (ch / "episodes").exists()


def test_a_flag_that_agrees_runs_on(studio, tmp_path):
    ch = tmp_path / "channels" / "kids2"
    ch.mkdir(parents=True)
    (ch / "channel.yaml").write_text("audience: kids\nmotion: full\n")
    code, out = studio("make", "Jataka tales", "--kind", "epic", "--channel", "kids2", "--audience", "kids",
                       "--motion", "full", "--providers", "mock")
    assert code in (0, 2, 4) and "error" not in out
    assert (ch / "channel.yaml").read_text() == "audience: kids\nmotion: full\n"


def test_no_flags_writes_no_channel_yaml(studio, tmp_path):
    studio("make", "Ramayana", "--kind", "epic", "--channel", "plain", "--providers", "mock")
    assert not (tmp_path / "channels" / "plain" / "channel.yaml").exists()


@pytest.mark.slow          # a mock render of a whole episode: about two minutes
def test_a_kids_full_motion_series_walks_from_topic_to_posts(studio, tmp_path):
    """The operator's flow as a dry run (mock models): topic, research, series, cast and voices,
    script, a storyboard where every shot moves, render, mix, and posts declared made for kids,
    with tags. Then the bible holds it all. An auto channel opens its locks on the gates' own
    decision, so no person is needed in the walk; the real kids channel stays manual."""
    ch = tmp_path / "channels" / "maha"
    ch.mkdir(parents=True)
    cfg = (cli.KIDS_TEMPLATE.read_text().replace("lock_policy: manual", "lock_policy: auto")
           .replace("presenter_render: cartoon-v2-wide", ""))
    (ch / "channel.yaml").write_text(cfg + "veto_hours: 0\nmin_gap_minutes: 0\n"
                                     "daily_caps: {youtube-long: 50, youtube_shorts: 50}\n")
    argv = ("make", "Mahabharata", "--kind", "epic", "--channel", "maha", "--audience", "kids", "--providers", "mock")
    code, out = studio(*argv)
    if code == 2 and "A1_COMMISSION" in json.dumps(out):     # made-for-kids RPM at 16 GPU hours is under the floor
        assert studio("approve", "maha-EP01", "A1_COMMISSION", "--as", "operator")[0] == 0
        code, out = studio(*argv)
    assert code == 0, out
    root = ch / "episodes" / "EP01"
    shots = json.loads((root / "storyboard.json").read_text())["shots"]
    assert shots and not [s for s in shots if s["motion"] == "kenburns"]
    metas = [json.loads(p.read_text()) for p in (root / "drop").glob("*.caption.txt")]
    assert metas and all(m["made_for_kids"] is True for m in metas)
    assert (root / "master.mp4").exists()
    code, out = studio("bible", "--channel", "maha")
    assert code == 0 and "made for kids" in (ch / "BIBLE.md").read_text()
