"""Agents cannot be trusted to remember constraints, so the schema enforces them."""

import pytest
from pydantic import ValidationError

from studio.core.schemas import Character, Packaging, ScriptChunk


def test_promise_capped_at_eight_words():
    with pytest.raises(ValidationError):
        Packaging(titles=["t"], thumbnail_concept="c",
                  promise="one two three four five six seven eight nine")


def test_character_id_must_be_a_slug():
    with pytest.raises(ValidationError):
        Character(id="not a slug!", name="X", role="host")


def test_pause_is_bounded():
    with pytest.raises(ValidationError):
        ScriptChunk(beat_id="b", text="t", pause_ms=99_000)
