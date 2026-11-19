"""F-5: slideshow risk is the share of runtime that is a flat still."""

from studio.render.shotplan import slideshow_risk


def _shot(ms: int, motion: str) -> dict:
    return {"start_ms": 0, "end_ms": ms, "motion": motion}


def test_moving_shots_carry_no_risk():
    assert slideshow_risk([_shot(3000, "kenburns"), _shot(2000, "parallax"), _shot(2000, "aivideo")]) == 0.0


def test_flat_assets_are_counted_by_runtime():
    shots = [_shot(3000, "kenburns"), _shot(1000, "asset")]
    assert abs(slideshow_risk(shots) - 0.25) < 1e-9


def test_an_empty_plan_is_not_a_risk():
    assert slideshow_risk([]) == 0.0
