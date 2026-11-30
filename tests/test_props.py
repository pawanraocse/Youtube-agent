"""Recurring props: a story's one constant object is locked to a reference like a face is.

EP01 of faceless-stories failed B7E three times because the 1919 molasses tank, named only in
prose, came out as a cone, a silo, a squat drum and a harbour tower in successive shots."""
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

from studio.checks import check_cast, check_storyboard
from studio.core import likeness
from studio.core.config import Format
from studio.core.schemas import Character
from studio.render.shotplan import NO_FACES, compose

FMT = Format.load("faceless")
ENZO = {"id": "enzo", "name": "Enzo", "role": "cast", "canon": {"look": "stocky dockworker, flat cap"},
        "voice_id": "am_adam"}
TANK = {"id": "tank", "name": "The molasses tank", "role": "prop", "version": 1,
        "canon": {"look": "squat riveted brown steel drum, wider than it is tall, flat conical roof",
                  "setting": "a street-side lot beside the elevated trestle"}}
CAST = {c["id"]: c for c in (ENZO, TANK)}
SCRIPT = [{"text": "One."}, {"text": "Two."}]
STYLE = "photographic, 35mm lens"


def _png(path: Path, colour: str = "red") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (8, 8), colour).save(path)
    return path


def test_a_prop_is_a_valid_cast_entry_with_no_voice():
    assert Character(**TANK).role == "prop"
    assert check_cast([ENZO, TANK], FMT, {"am_adam"}) == []


def test_a_prop_with_a_voice_or_no_look_is_refused():
    found = check_cast([ENZO, {**TANK, "voice_id": "am_adam"}, {**TANK, "id": "ship", "canon": {}}],
                       FMT, {"am_adam"})
    assert any(f.check == "voice" and "tank" in str(f) for f in found)
    assert any(f.check == "canon" and "ship" in str(f) for f in found)


def test_a_prop_alone_does_not_satisfy_a_format_that_needs_a_character():
    assert any("recurring cast" in str(f) for f in check_cast([TANK], FMT, {"am_adam"}))


def test_a_registered_prop_must_be_named_by_a_shot():
    unnamed = {"shots": [{"chunk": 0, "prompt": "a wide street", "motion": "aivideo", "character_ids": ["enzo"]},
                         {"chunk": 1, "prompt": "a tall brown tank", "motion": "kenburns", "character_ids": []}]}
    named = {"shots": [unnamed["shots"][0], {**unnamed["shots"][1], "prompt": "the tank at dusk",
                                             "character_ids": ["tank"]}]}
    assert any(f.check == "prop" for f in check_storyboard(unnamed, SCRIPT, set(CAST), FMT, props={"tank"}))
    assert not any(f.check == "prop" for f in check_storyboard(named, SCRIPT, set(CAST), FMT, props={"tank"}))


def test_a_presenter_shot_naming_only_a_prop_has_no_host():
    board = {"shots": [{"chunk": 0, "prompt": "x", "motion": "presenter", "character_ids": ["tank"]},
                       {"chunk": 1, "prompt": "y", "motion": "kenburns", "character_ids": []}]}
    assert any(f.check == "presenter" for f in check_storyboard(board, SCRIPT, set(CAST), FMT, props={"tank"}))


def test_the_prop_canon_reaches_the_prompt_from_the_registry_not_the_storyboard():
    shot = {"prompt": "the tank at dusk between tenements", "framing": "wide", "character_ids": ["tank"]}
    prompt = compose(STYLE, shot, CAST)
    assert TANK["canon"]["look"] in prompt
    assert "trestle" not in prompt                  # a setting is where a shot stands, not the object
    assert NO_FACES in prompt and "full figures" not in prompt     # an object, not a person
    with_enzo = compose(STYLE, {**shot, "character_ids": ["enzo", "tank"]}, CAST)
    assert TANK["canon"]["look"] in with_enzo and "On screen — stocky dockworker" in with_enzo


def test_a_shot_of_a_prop_alone_takes_the_cutaway_style():
    from studio.stages.media import _still_style
    board = {"style": "episode"}
    assert _still_style("host", "cutaway", board, {"character_ids": ["tank"]}, CAST) == "cutaway"
    assert _still_style("host", "cutaway", board, {"character_ids": ["enzo", "tank"]}, CAST) == "host"


def test_the_prop_reference_is_an_object_on_a_plain_ground_and_the_portrait_prompt_is_unchanged():
    prompt = likeness.reference_prompt(STYLE, TANK)
    assert prompt.startswith(f"{STYLE}. Object reference: {TANK['canon']['look']}.")
    assert "no people" in prompt and "trestle" not in prompt and "portrait" not in prompt.lower()
    assert likeness.reference_prompt(STYLE, ENZO) == likeness.portrait_prompt(STYLE, ENZO)


def test_the_prop_reference_is_drawn_once_from_its_canon(tmp_path):
    from studio.stages.media import _ensure_references
    calls = []
    image = SimpleNamespace(generate=lambda p, out, **kw: (calls.append(p), _png(out)))
    ctx = SimpleNamespace(providers={"image": image}, root=tmp_path / "channels" / "c" / "episodes" / "EP01")
    refs = _ensure_references(ctx, STYLE, [TANK])
    assert calls == [likeness.prop_prompt(STYLE, TANK)]
    assert refs["tank"] == likeness.portrait_path(tmp_path / "channels" / "c" / "characters" / "tank", TANK, STYLE)
    _ensure_references(ctx, STYLE, [TANK])
    assert len(calls) == 1                                    # drawn once, then reused


def test_stills_are_conditioned_on_the_prop_reference_with_no_plate_and_no_sign_off(tmp_path):
    from studio.stages.media import _conditioning
    face, thing = _png(tmp_path / "enzo" / "ref-v1-a.png"), _png(tmp_path / "tank" / "ref-v1-b.png")
    calls = []
    image = SimpleNamespace(generate=lambda p, out, **kw: (calls.append(kw["reference"]), _png(out)))
    faces, conditioning = _conditioning(image, {"enzo": face, "tank": thing}, CAST)
    assert faces == {"enzo": face}                             # only faces go to likeness.json
    assert conditioning == {"enzo": likeness.plate_path(face), "tank": thing}
    assert calls == [[face]]                                   # a plate for the face, none for the prop
