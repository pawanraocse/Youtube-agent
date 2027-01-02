"""The operator's likeness sign-off: tied to one portrait's bytes, read by compliance."""
import argparse
from pathlib import Path
import json

from PIL import Image

from studio.core import likeness


def _portrait(path, colour):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (8, 8), colour).save(path)
    return path


def test_a_signed_portrait_is_attested_and_a_new_portrait_is_not(tmp_path):
    ref = _portrait(tmp_path / "host-01" / "ref-v1-aaa.png", "red")
    assert likeness.status({"host-01": ref})[0]["attested"] is None

    likeness.attest(ref, "operator", "looked at it")
    row = likeness.status({"host-01": ref})[0]
    assert row["attested"]["by"] == "operator" and row["attested"]["ref"] == "ref-v1-aaa.png"

    new = _portrait(tmp_path / "host-01" / "ref-v2-bbb.png", "blue")
    assert likeness.status({"host-01": new})[0]["attested"] is None   # a new face needs a new look


def test_cast_attest_signs_the_newest_portrait_and_refuses_without_one(tmp_path, monkeypatch, capsys):
    import studio.__main__ as cli
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    ns = argparse.Namespace(channel="c", character="host-01", as_="op", ref=None, note="", json=True)
    assert cli.cmd_cast_attest(ns) == 1

    ref = _portrait(tmp_path / "channels" / "c" / "characters" / "host-01" / "ref-v1-x.png", "red")
    capsys.readouterr()
    assert cli.cmd_cast_attest(ns) == 0
    assert json.loads(capsys.readouterr().out)["ref"] == str(ref)
    assert likeness.status({"host-01": ref})[0]["attested"]["by"] == "op"


def test_the_master_compliance_brief_needs_the_likeness_file():
    from studio.core.briefs import SPECS
    from studio.core.schemas import Stage
    assert "likeness.json" in SPECS[Stage.B9C_COMPLIANCE].needs


HOST = {"id": "host-01", "version": 1, "canon": {"look": "woman, round glasses", "wardrobe": "teal sweater"}}
SERIES = "editorial illustration, 35mm lens"


def test_the_portrait_prompt_is_pinned_so_no_existing_face_moves(tmp_path):
    from studio.core.cas import hash_inputs
    from studio.render.shotplan import NO_TEXT
    legacy = (f"{SERIES}. Character reference portrait: woman, round glasses, teal sweater. Front view, "
              f"head and shoulders, even soft light, plain neutral background, sharp focus. {NO_TEXT}.")
    assert likeness.portrait_path(tmp_path, HOST, SERIES).name == f"ref-v1-{hash_inputs(legacy)[:12]}.png"


def _signed_portrait(char_dir, style):
    ref = _portrait(likeness.portrait_path(char_dir, HOST, style), "red")
    likeness.record_style(ref, style)
    likeness.attest(ref, "op")


def test_a_signed_face_holds_the_series_style_until_the_version_is_bumped(tmp_path):
    from studio.checks import check_series_look
    chars = tmp_path / "characters"
    assert check_series_look("painterly", [HOST], chars) == []      # nothing signed: any look

    _signed_portrait(chars / "host-01", SERIES)
    assert check_series_look(SERIES, [HOST], chars) == []

    found = check_series_look("painterly", [HOST], chars)
    assert [f.check for f in found] == ["look"] and repr(SERIES) in found[0].detail

    assert check_series_look("painterly", [{**HOST, "version": 2}], chars) == []


def test_storyboard_ingest_refuses_a_style_that_recasts_a_signed_face(tmp_path):
    from studio.core.briefs import _checks
    from studio.core.config import Format, Pack
    from studio.core.schemas import Stage
    ch = tmp_path / "channels" / "c"
    ep = ch / "episodes" / "EP02"
    ep.mkdir(parents=True)
    (ep / "cast.json").write_text(json.dumps([HOST]))
    (ep / "script.json").write_text(json.dumps([{"text": "Hello."}]))
    _signed_portrait(ch / "characters" / "host-01", SERIES)
    board = {"style": "painterly", "shots": [{"chunk": 0, "prompt": "a map room", "character_ids": ["host-01"]}]}
    found = _checks(Stage.B4S_STORYBOARD, board, root=ep, fmt=Format.load("product-story"), pack=Pack.load("general"))
    assert any(f.check == "look" and repr(SERIES) in f.detail for f in found)


def test_a_setting_is_where_a_shot_stands_not_part_of_the_face():
    from studio.render.shotplan import compose
    host = {**HOST, "canon": {**HOST["canon"], "setting": "beside a large wall map"}}
    assert "wall map" not in compose(SERIES, {"prompt": "a bare wall", "character_ids": ["host-01"]},
                                     {"host-01": host})


def test_a_redrawn_portrait_at_the_same_version_is_drawn_from_the_signed_one(tmp_path):
    from types import SimpleNamespace
    from studio.stages.media import _ensure_references
    chars = tmp_path / "channels" / "c" / "characters"
    likeness.attest(_portrait(chars / "host-01" / "ref-v1-old.png", "red"), "op")
    calls = []
    image = SimpleNamespace(generate=lambda p, out, **kw: (calls.append(kw), _portrait(out, "blue")))
    ctx = SimpleNamespace(providers={"image": image}, root=tmp_path / "channels" / "c" / "episodes" / "EP01")
    _ensure_references(ctx, SERIES, [HOST])
    assert calls[0]["reference"] == [chars / "host-01" / "ref-v1-old.png"]
    assert likeness.style_of(likeness.portrait_path(chars / "host-01", HOST, SERIES)) == SERIES
    _ensure_references(ctx, SERIES, [{**HOST, "version": 2}])          # a version bump is a new look
    assert calls[1]["reference"] is None


def test_shots_are_conditioned_on_the_plate_and_the_plate_on_the_signed_portrait(tmp_path):
    from types import SimpleNamespace
    from studio.stages.media import _plates
    ref = _portrait(tmp_path / "host-01" / "ref-v1-abc.png", "red")
    calls = []
    image = SimpleNamespace(generate=lambda p, out, **kw: (calls.append((p, kw)), _portrait(out, "blue")))
    plates = _plates(image, {"host-01": ref})
    assert plates["host-01"] == likeness.plate_path(ref) and plates["host-01"].exists()
    assert calls == [(likeness.PLATE_PROMPT, {"width": 1280, "height": 720, "reference": [ref]})]
    _plates(image, {"host-01": ref})
    assert len(calls) == 1                                    # drawn once, then reused
