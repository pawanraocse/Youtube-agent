"""A product channel's end card: its name, its address and the pack's disclaimer, drawn in
code after the story so a viewer knows where to go. Opt-in per channel."""

import json
import subprocess

import pytest

from studio.checks import _freeze_spans
from studio.core.config import FFMPEG, ChannelPolicy
from studio.render.assemble import probe
from studio.render.endcard import render_end_card


def _duration(p):
    return float(probe(p)["format"]["duration"])


def test_a_channel_without_an_end_card_has_none(tmp_path):
    assert ChannelPolicy.load(tmp_path).end_card is None


def test_a_channel_end_card_is_read_and_defaults_its_length(tmp_path):
    (tmp_path / "channel.yaml").write_text(json.dumps({"end_card": {"title": "GSTBuddies",
                                                                    "url": "gstbuddies.com"}}))
    card = ChannelPolicy.load(tmp_path).end_card
    assert card == {"title": "GSTBuddies", "url": "gstbuddies.com", "seconds": 3.0}


@pytest.mark.parametrize("bad", [{"url": "x.com"}, {"title": "X", "seconds": 0.5},
                                 {"title": "X", "seconds": 9}, {"title": "X", "colour": "red"}])
def test_a_malformed_end_card_is_refused(tmp_path, bad):
    (tmp_path / "channel.yaml").write_text(json.dumps({"end_card": bad}))
    with pytest.raises(ValueError):
        ChannelPolicy.load(tmp_path)


def test_the_card_is_the_picture_size_and_length_and_never_reads_as_a_still(tmp_path):
    picture = tmp_path / "picture.mp4"
    subprocess.run([*FFMPEG, "-f", "lavfi", "-i", "testsrc2=size=540x960:rate=30", "-t", "2",
                    "-pix_fmt", "yuv420p", str(picture)], check=True, capture_output=True)
    out = render_end_card(picture, tmp_path / "end_card.mp4", title="GSTBuddies",
                          url="gstbuddies.com", note="Illustrative story: not tax or legal advice. 100%",
                          seconds=3.0)
    video = next(s for s in probe(out)["streams"] if s["codec_type"] == "video")
    assert (video["width"], video["height"]) == (540, 960)
    assert abs(_duration(out) - 3.0) < 0.1
    # B9 fails a master with any frame held over 2.5 s; the card must move under its text.
    assert _freeze_spans(out, threshold_s=2.5) == []


@pytest.fixture
def studio(tmp_path, monkeypatch, capsys):
    from studio import __main__ as cli
    monkeypatch.setattr(cli, "DB", tmp_path / "studio.db")
    monkeypatch.setattr(cli, "ROOT", tmp_path)

    def call(*argv):
        code = cli.main(["--json", *argv])
        return code, json.loads(capsys.readouterr().out)

    return call


@pytest.mark.slow
def test_a_channel_with_an_end_card_ends_its_master_on_it(studio, tmp_path):
    channel = tmp_path / "channels" / "fe"
    channel.mkdir(parents=True)
    (channel / "channel.yaml").write_text(json.dumps({"end_card": {"title": "GSTBuddies",
                                                                   "url": "gstbuddies.com", "seconds": 2}}))
    code, out = studio("run", "--topic", "Unpaid bills", "--channel", "fe", "--format", "faceless",
                       "--pack", "product", "--providers", "mock", "--auto-approve", "test")
    assert code == 0, out
    root = channel / "episodes" / "EP01"
    assert (root / "end_card.mp4").exists()
    master, story = _duration(root / "master.mp4"), _duration(root / "picture.mp4")
    assert abs(master - (story + 2.0)) < 0.15, (master, story)
