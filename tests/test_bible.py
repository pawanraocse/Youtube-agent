"""`studio bible`: the whole series in one document the operator can read before a lock —
why it is worth making, the research, every season and episode, the cast and their voices,
the look, every script line by speaker, and how long the picture will take to render.
It is written from the artefacts alone, so it never says anything the stages did not."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from studio.render.bible import render_bible


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


def _series(tmp_path: Path) -> Path:
    ch = tmp_path / "channels" / "mahabharata-kids"
    ep = ch / "episodes" / "EP01"
    _write(ch / "channel.yaml", json.dumps({"audience": "kids", "motion": "full", "language": "en",
                                            "platforms": ["youtube-long", "youtube_shorts"]}))
    _write(ch / "STYLE.md", "# Look\n\nWarm 3D animation, soft daylight, no blood ever.\n")
    _write(ep / "demand.json", {"topic": "Mahabharata for kids", "rights_verdict": "clear",
                                "rights_notes": "Vyasa's epic is public domain; original designs only.",
                                "angle": "Each episode is one childhood story with one lesson.",
                                "demand_volume": 12000, "projected_rpm": 0.6, "competition_density": 0.7,
                                "competitors": ["Channel A", "Channel B"], "revenue_per_gpu_hour": 0.4})
    _write(ep / "sources.json", [{"id": "s1", "tier": "primary_text", "title": "The Mahabharata (Ganguli)",
                                  "url": "https://example.org/ganguli", "publisher": "Sacred Texts",
                                  "year": "1896", "supports": "Bhima's strength as a boy"}])
    _write(ep / "research.md", "# Research\n")
    _write(ep / "series.json", {"topic": "Mahabharata for kids", "episodes": [
        {"season": 1, "number": 1, "title": "Bhima and the River", "promise": "Strength needs kindness",
         "arc_position": "establishes", "cliffhanger": "Who pushed Bhima in?"},
        {"season": 1, "number": 2, "title": "The Bird's Eye", "promise": "Arjuna learns to focus",
         "arc_position": "complicates", "cliffhanger": "A stranger beats Arjuna"},
        {"season": 2, "number": 1, "title": "Ekalavya's Gift", "promise": "A teacher's price",
         "arc_position": "reverses", "cliffhanger": "Karna arrives"}]})
    _write(ep / "cast.json", [
        {"id": "narrator", "name": "Dadi", "role": "host", "canon": {"look": "a kind grandmother"},
         "voice_id": "af_heart"},
        {"id": "bhima", "name": "Bhima", "role": "cast", "canon": {"age": "ten", "wardrobe": "orange dhoti"},
         "voice_id": "am_puck"}])
    _write(ch / "characters" / "bhima" / "likeness.json", {"attested_by": "op", "at": "2026-12-25"})
    _write(ep / "packaging.json", {"titles": ["Bhima and the River", "The Strongest Boy"],
                                   "thumbnail_concept": "Bhima laughing in the river", "thumbnail_text": "Too strong?",
                                   "promise": "Strength needs kindness"})
    _write(ep / "script.json", [{"beat_id": "b1", "text": "Long ago, in Hastinapura...", "speaker": None},
                                {"beat_id": "b1", "text": "I can lift the whole tree!", "speaker": "bhima"}])
    _write(ep / "storyboard.json", {"style": "3D animated", "shots": [
        {"chunk": 0, "prompt": "a palace by a river", "motion": "aivideo"},
        {"chunk": 1, "prompt": "Bhima lifts a tree", "character_ids": ["bhima"], "motion": "presenter"},
        {"chunk": 1, "prompt": "the tree rises", "motion": "aivideo"}]})
    return ch


def test_the_bible_holds_the_whole_series(tmp_path):
    ch = _series(tmp_path)
    states = {"EP01": {"id": "mahabharata-kids-EP01", "state": "SCRIPTED", "locks": {"LOCK1_SCRIPT": ("Pawan", "2026-12-25")}}}
    md = render_bible(ch, states, format_name="character-narrative", pack_name="mythology")
    assert md.startswith("# Mahabharata for kids — series bible")
    assert "kids (made for kids on YouTube)" in md and "full" in md
    assert "Each episode is one childhood story with one lesson." in md and "clear" in md
    assert "The Mahabharata (Ganguli)" in md and "Bhima's strength as a boy" in md
    for title in ("Bhima and the River", "The Bird's Eye", "Ekalavya's Gift"):
        assert title in md
    assert "## Season 1" in md or "### Season 1" in md
    assert "### Season 2" in md
    assert "Dadi" in md and "af_heart" in md and "am_puck" in md and "orange dhoti" in md
    assert "signed off" in md and "not signed off" in md       # bhima is attested, the narrator is not
    assert "Warm 3D animation, soft daylight, no blood ever." in md
    assert "**Narrator:** Long ago, in Hastinapura..." in md and "**Bhima:** I can lift the whole tree!" in md
    assert "LOCK1_SCRIPT by Pawan" in md
    assert "3 shots" in md and "aivideo 2" in md and "presenter 1" in md and "GPU" in md
    assert "Script not written yet" in md                       # EP02 has no script.json


def test_a_series_that_has_only_started_says_what_is_missing(tmp_path):
    ch = tmp_path / "channels" / "new"
    _write(ch / "episodes" / "EP01" / "demand.json", {"topic": "Panchatantra", "rights_verdict": "clear"})
    md = render_bible(ch, {}, format_name="character-narrative", pack_name="mythology")
    assert "# Panchatantra — series bible" in md
    assert "A2" in md and "A3" in md and "A4" in md and "not done yet" in md


def test_a1_under_the_floor_names_the_commission_until_the_operator_gives_it(tmp_path):
    ch = _series(tmp_path)                    # 12000 views at $0.6 over 6 GPU hours: $1.2, under $4.0
    md = render_bible(ch, {}, format_name="character-narrative", pack_name="mythology")
    assert "| 1.2 |" in md and "under the mythology floor of $4.0" in md
    assert "`studio approve mahabharata-kids-EP01 A1_COMMISSION --as <name>`" in md
    given = {"EP01": {"id": "mahabharata-kids-EP01", "state": "NEW",
                      "locks": {"A1_COMMISSION": ("Pawan", "2026-12-25")}}}
    md = render_bible(ch, given, format_name="character-narrative", pack_name="mythology")
    assert "Commissioned anyway by Pawan on 2026-12-25." in md and "studio approve" not in md
    assert "Commission." not in render_bible(ch, {}, format_name="unknown", pack_name="unknown")


def test_no_artefacts_at_all_is_refused(tmp_path):
    with pytest.raises(FileNotFoundError, match="studio make"):
        render_bible(tmp_path / "channels" / "empty", {}, format_name="f", pack_name="p")


def test_the_cli_writes_bible_md(tmp_path, monkeypatch, capsys):
    from studio import __main__ as cli
    monkeypatch.setattr(cli, "DB", tmp_path / "studio.db")
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    _series(tmp_path)
    code = cli.main(["--json", "bible", "--channel", "mahabharata-kids"])
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and out["ok"] is True
    path = Path(out["bible"])
    assert path == tmp_path / "channels" / "mahabharata-kids" / "BIBLE.md" and path.exists()
    assert out["episodes"] == 3 and out["scripts"] == 1
    assert cli.main(["--json", "bible", "--channel", "nope"]) == 2
