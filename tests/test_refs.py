"""Reference videos for the motion format (F3, P1): `studio refs add|list|remove|find|ingest`.
A known-bad case for every refusal, a known-good case for every path."""

import io
import json
import subprocess

import pytest

from studio import __main__ as cli
from studio import refs


@pytest.fixture
def studio(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "DB", tmp_path / "studio.db")
    monkeypatch.setattr(cli, "ROOT", tmp_path)

    def call(*argv) -> tuple[int, dict]:
        code = cli.main(["--json", *argv])
        out = capsys.readouterr().out
        return code, json.loads(out) if out.strip().startswith("{") else {}

    return call


@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    """A real two-second MP4, so the duration probe runs on a real file."""
    p = tmp_path_factory.mktemp("media") / "ref.mp4"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "testsrc=duration=2:size=320x240:rate=25", "-pix_fmt", "yuv420p", str(p)],
                   capture_output=True, check=True)
    return p


class _Resp:
    def __init__(self, body: bytes, kind: str):
        self._buf, self.headers = io.BytesIO(body), {"Content-Type": kind}

    def read(self, n=-1):
        return self._buf.read(n)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


# -- add -------------------------------------------------------------------------

def test_a_supplied_file_is_copied_out_of_the_repo_and_measured(studio, tmp_path, clip):
    code, out = studio("refs", "add", "--channel", "money", "--file", str(clip), "--note", "fast cuts")
    assert code == 0
    ref = out["reference"]
    assert ref["id"] == "R01" and ref["source"] == "file" and ref["note"] == "fast cuts"
    assert ref["file"] == "data/references/money/R01.mp4", "media lives under data/, never in channels/"
    assert (tmp_path / ref["file"]).exists() and abs(ref["seconds"] - 2.0) < 0.2
    assert refs.load("money")[0]["id"] == "R01"


def test_a_file_that_is_not_a_video_is_refused(studio, tmp_path):
    fake = tmp_path / "notes.txt"
    fake.write_text("not a video")
    with pytest.raises(SystemExit):
        studio("refs", "add", "--channel", "money", "--file", str(fake))
    disguised = tmp_path / "broken.mp4"
    disguised.write_bytes(b"\x00" * 64)
    with pytest.raises(SystemExit, match="not a readable video"):
        studio("refs", "add", "--channel", "money", "--file", str(disguised))
    assert not (tmp_path / "data" / "references" / "money" / "R01.mp4").exists(), "a rejected copy is removed"


def test_a_youtube_link_is_recorded_and_never_downloaded(studio):
    code, out = studio("refs", "add", "--channel", "money", "--url", "https://www.youtube.com/shorts/abc123")
    assert code == 0 and out["reference"]["platform"] == "youtube"
    assert out["reference"]["file"] is None and out["reference"]["analysis"] == "frames+transcript"
    with pytest.raises(SystemExit, match="never downloaded"):
        studio("refs", "add", "--channel", "money", "--url", "https://youtu.be/xyz",
               "--media-url", "https://example.com/v.mp4")


def test_an_unknown_site_and_a_repeated_link_are_refused(studio):
    with pytest.raises(SystemExit, match="is not a YouTube"):
        studio("refs", "add", "--channel", "money", "--url", "https://vimeo.com/1")
    studio("refs", "add", "--channel", "money", "--url", "https://www.instagram.com/reel/AAA/")
    with pytest.raises(SystemExit, match="already a reference"):
        studio("refs", "add", "--channel", "money", "--url", "https://www.instagram.com/reel/AAA/")


def test_add_takes_exactly_one_source(studio, clip):
    with pytest.raises(SystemExit, match="one of"):
        studio("refs", "add", "--channel", "money")
    with pytest.raises(SystemExit, match="one of"):
        studio("refs", "add", "--channel", "money", "--url", "https://www.tiktok.com/@a/video/1", "--file", str(clip))


def test_a_reel_is_fetched_from_its_media_url_for_analysis(studio, tmp_path, clip, monkeypatch):
    monkeypatch.setattr(refs, "fetch", lambda url, dest: dest.parent.mkdir(parents=True, exist_ok=True)
                        or dest.write_bytes(clip.read_bytes()))
    code, out = studio("refs", "add", "--channel", "money", "--url", "https://www.facebook.com/reel/2088613115180351",
                       "--media-url", "https://video.example.net/r.mp4")
    assert code == 0 and out["reference"]["platform"] == "facebook"
    assert out["reference"]["file"] == "data/references/money/R01.mp4" and out["reference"]["seconds"] > 1.5


# -- fetch -----------------------------------------------------------------------

def test_fetch_writes_a_video_and_refuses_anything_else(tmp_path, clip, monkeypatch):
    body = clip.read_bytes()
    n = refs.fetch("https://cdn.example/r.mp4", tmp_path / "a.mp4", opener=lambda req, timeout: _Resp(body, "video/mp4"))
    assert n == len(body) and (tmp_path / "a.mp4").read_bytes() == body
    with pytest.raises(ValueError, match="https"):
        refs.fetch("http://cdn.example/r.mp4", tmp_path / "b.mp4")
    with pytest.raises(ValueError, match="not a video"):
        refs.fetch("https://cdn.example/page", tmp_path / "c.mp4", opener=lambda req, timeout: _Resp(b"<html>", "text/html"))
    monkeypatch.setattr(refs, "MAX_BYTES", 10)
    with pytest.raises(ValueError, match="over"):
        refs.fetch("https://cdn.example/r.mp4", tmp_path / "d.mp4", opener=lambda req, timeout: _Resp(body, "video/mp4"))
    assert not (tmp_path / "d.mp4").exists() and not (tmp_path / "d.mp4.part").exists()


# -- remove ----------------------------------------------------------------------

def test_remove_drops_the_entry_and_its_media(studio, tmp_path, clip):
    _, out = studio("refs", "add", "--channel", "money", "--file", str(clip))
    media = tmp_path / out["reference"]["file"]
    assert studio("refs", "remove", "--channel", "money", "--id", "R01")[0] == 0
    assert not media.exists() and refs.load("money") == []
    with pytest.raises(SystemExit, match="no reference"):
        studio("refs", "remove", "--channel", "money", "--id", "R09")


# -- find and ingest -------------------------------------------------------------

def _candidates(**over):
    rows = [
        {"platform": "instagram", "url": "https://www.instagram.com/reel/A1/", "creator": "a", "views": 50_000,
         "followers": 10_000, "why": "Bold kinetic captions, one idea per cut."},
        {"platform": "youtube", "url": "https://www.youtube.com/shorts/B2", "creator": "b", "views": 900_000,
         "followers": 2_000_000, "why": "Clean number reveals with a soft whoosh."},
        {"platform": "tiktok", "url": "https://www.tiktok.com/@c/video/3", "creator": "c", "views": 300_000,
         "why": "Fast split-screen comparisons every two seconds."},
    ]
    return {"theme": "personal finance in Hindi", "candidates": rows, **over}


def test_find_writes_a_brief_for_the_researcher(studio):
    code, out = studio("refs", "find", "--channel", "money", "--theme", "personal finance", "--platforms",
                       "youtube", "instagram")
    brief = out["brief"]
    assert code == 0 and brief["agent"] == "studio-researcher" and brief["platforms"] == ["youtube", "instagram"]
    assert brief["write_to"].endswith("ref_candidates.input.json") and brief["then"][:3] == ["studio", "refs", "ingest"]
    assert "candidates" in brief["schema"]["properties"]
    with pytest.raises(SystemExit, match="--theme"):
        studio("refs", "find", "--channel", "money")


def test_ingest_ranks_by_reach_for_the_creators_size_and_pick_adds_one(studio, tmp_path):
    src = tmp_path / "found.json"
    src.write_text(json.dumps(_candidates()))
    code, out = studio("refs", "ingest", "--channel", "money", "--input", str(src))
    ranked = out["candidates"]
    assert code == 0 and [r["creator"] for r in ranked] == ["a", "b", "c"], "5x beats 0.45x; unknown size last"
    assert ranked[0]["views_per_follower"] == 5.0 and ranked[2]["views_per_follower"] is None
    _, added = studio("refs", "add", "--channel", "money", "--pick", "2")
    assert added["reference"]["url"] == "https://www.youtube.com/shorts/B2" and added["reference"]["source"] == "search"
    assert added["reference"]["note"].startswith("Clean number reveals")
    with pytest.raises(SystemExit, match="--pick must be"):
        studio("refs", "add", "--channel", "money", "--pick", "9")


def test_ingest_refuses_bad_candidates(studio, tmp_path):
    src = tmp_path / "found.json"
    bad = _candidates()
    bad["candidates"][0]["platform"] = "facebook"
    src.write_text(json.dumps(bad))
    with pytest.raises(SystemExit, match="not a facebook link"):
        studio("refs", "ingest", "--channel", "money", "--input", str(src))
    dup = _candidates()
    dup["candidates"].append(dict(dup["candidates"][0]))
    src.write_text(json.dumps(dup))
    with pytest.raises(SystemExit, match="different post"):
        studio("refs", "ingest", "--channel", "money", "--input", str(src))
    media = _candidates()
    media["candidates"][0]["url"] = "http://www.instagram.com/reel/A1/"
    src.write_text(json.dumps(media))
    with pytest.raises(SystemExit, match="rejected"):
        studio("refs", "ingest", "--channel", "money", "--input", str(src))


def test_pick_needs_ingested_candidates(studio):
    with pytest.raises(SystemExit, match="no candidates"):
        studio("refs", "add", "--channel", "money", "--pick", "1")
