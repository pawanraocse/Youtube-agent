"""The pure measurements behind `scripts/video_quality_score.py`, on synthetic frames and
landmarks. numpy only, so they run in the studio's venv; the models the script also uses
(SyncNet, DWPose, s3fd) are exercised by running it in MuseTalk's venv."""
from __future__ import annotations

import numpy as np
import pytest

from scripts.video_quality_score import (blinks_per_minute, camera_kind, flicker, framing,
                                         identity_summary, laplacian_var, mouth_detail_summary,
                                         mouth_interior, mouth_opening, noise_sigma, polygon_mask,
                                         spread)

RNG = np.random.default_rng(7)


def test_laplacian_variance_is_zero_on_flat_and_falls_with_blur():
    board = np.kron((np.indices((16, 16)).sum(0) % 2) * 255, np.ones((8, 8)))
    soft = (board + np.roll(board, 1, 0) + np.roll(board, 1, 1) + np.roll(board, (1, 1), (0, 1))) / 4
    assert laplacian_var(np.full((64, 64), 128)) == 0
    assert laplacian_var(board) > laplacian_var(soft) > 0


def test_noise_sigma_finds_added_grain_and_ignores_a_ramp():
    ramp = np.tile(np.linspace(0, 255, 200), (200, 1))
    assert noise_sigma(ramp) == pytest.approx(0, abs=1e-6)
    assert noise_sigma(128 + RNG.normal(0, 5, (200, 200))) == pytest.approx(5, rel=0.1)


def test_flicker_is_the_luma_change_of_still_pixels_only():
    a = np.full((10, 10), 100.0)
    still = np.zeros((10, 10), bool)
    still[:, :5] = True
    b = a.copy()
    b[:, :5] += 3
    b[:, 5:] += 50                                         # moving pixels do not count
    assert flicker(a, b, still) == pytest.approx(3)
    assert flicker(a, a, still) == 0
    assert flicker(a, b, np.zeros((10, 10), bool)) is None


def test_spread_is_the_5_to_95_percentile_range_and_skips_missing():
    assert spread(list(range(101)) + [None]) == 90
    assert spread([None]) is None


def test_camera_kind_tells_static_pan_and_handheld_apart():
    assert camera_kind(np.zeros((20, 2))) == "static"
    assert camera_kind(np.tile([20.0, 1.0], (20, 1))) == "pan"
    assert camera_kind(np.array([[15.0, 0], [-15.0, 0], [0, 15.0], [0, -15.0]] * 5)) == "handheld"
    assert camera_kind(np.zeros((0, 2))) == "unknown"


@pytest.mark.parametrize("ratio, name", [(0.51, "close-up"), (0.30, "medium close-up"),
                                         (0.25, "medium"), (0.05, "wide"), (None, "no face")])
def test_framing_from_face_height(ratio, name):
    assert framing(ratio) == name


def test_blinks_are_short_dips_and_a_long_closure_is_not_one():
    fps, ear = 25, [0.3] * 250                             # 10 s of open eyes
    for start in (30, 120, 200):
        ear[start:start + 3] = [0.1] * 3
    assert blinks_per_minute(ear, fps) == 18.0
    ear[60:100] = [0.1] * 40                               # 1.6 s with the eyes down
    assert blinks_per_minute(ear, fps) == 18.0
    assert blinks_per_minute([0.3] * 10 + [None] * 100, fps) is None


def test_mouth_opening_is_the_inner_lip_gap_in_face_heights():
    lm = np.zeros((68, 2))
    lm[[61, 62, 63], 1] = 50
    lm[[67, 66, 65], 1] = 60
    assert mouth_opening(lm, 100) == pytest.approx(0.1)


def test_identity_summary_skips_frames_without_a_face():
    assert identity_summary([0.6, None, 0.4]) == {"cosine_mean": 0.5, "cosine_min": 0.4,
                                                  "frames_sampled": 3, "frames_without_face": 1}
    assert identity_summary([None])["cosine_mean"] is None


def _mouth_scene(interior: np.ndarray, skin: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """A 256x256 lower face: skin at 150 with fine grain (or `skin`), an inner-lip octagon 60 px
    wide and 20 px tall filled with `interior` (20x60), and 68 points placed around it."""
    g = (150 + np.random.default_rng(3).normal(0, 2, (256, 256))) if skin is None else skin.copy()
    g[118:138, 98:158] = interior
    lm = np.zeros((68, 2))
    lm[3:14] = np.c_[np.linspace(20, 236, 11), 200 - 60 * np.abs(np.linspace(-1, 1, 11))]    # jaw
    lm[31:36] = np.c_[np.linspace(110, 146, 5), np.full(5, 60.0)]                            # nose base
    ring = np.array([(98, 128), (110, 118), (128, 118), (146, 118), (158, 128), (146, 138), (128, 138), (110, 138)])
    lm[60:68] = ring                                                                         # inner lips
    t = np.linspace(0, 2 * np.pi, 12, endpoint=False)
    lm[48:60] = np.c_[128 - 36 * np.cos(t), 128 - 16 * np.sin(t)]                           # outer lips
    return g, lm


def test_polygon_mask_fills_a_square_by_pixel_centres():
    m = polygon_mask((10, 10), np.array([(2, 2), (6, 2), (6, 5), (2, 5)]))
    assert m.sum() == 12 and m[2:5, 2:6].all()


def test_mouth_detail_scores_separate_teeth_above_a_flat_blob():
    teeth = np.full((20, 60), 220.0)
    teeth[:, ::6] = 90                                     # a dark gap between every tooth
    flat = np.full((20, 60), 200.0)
    with_teeth, blob = mouth_interior(*_mouth_scene(teeth)), mouth_interior(*_mouth_scene(flat))
    assert with_teeth["detail"] > 5 * blob["detail"] and with_teeth["rel"] > 5 * blob["rel"]
    assert blob["dark"] == 0
    # exposure-independent: the same mouth at half the light scores the same
    g, lm = _mouth_scene(teeth)
    assert mouth_interior(g / 2, lm)["detail"] == pytest.approx(with_teeth["detail"], rel=0.02)
    assert mouth_interior(g / 2, lm)["rel"] == pytest.approx(with_teeth["rel"], rel=1e-6)


def test_sharpening_everything_raises_detail_but_barely_moves_the_skin_relative_check():
    pores = 150 + 4 * np.cos(np.arange(256) * np.pi / 3)[None, :].repeat(256, 0)  # skin texture as fine as the gaps
    g, lm = _mouth_scene(np.tile([220.0, 220, 200, 180, 200, 220], (20, 10)), pores)  # soft tooth gaps
    blur = (np.roll(g, 1, 1) + g + np.roll(g, -1, 1)) / 3
    sharp = g + 1.0 * (g - blur)                                                    # an unsharp mask
    before, after = mouth_interior(g, lm), mouth_interior(sharp, lm)
    assert after["detail"] > 1.3 * before["detail"]
    assert after["rel"] == pytest.approx(before["rel"], rel=0.1)


def test_mouth_interior_reports_an_open_oral_gap_as_dark():
    assert mouth_interior(*_mouth_scene(np.full((20, 60), 20.0)))["dark"] > 0.9


def test_mouth_detail_summary_scores_open_lit_frames_only():
    rows = [{"detail": 4.0, "rel": 1.0, "dark": 0.1}, {"detail": 8.0, "rel": 2.0, "dark": 0.2},
            {"detail": 1.0, "rel": 0.1, "dark": 0.9}, {"detail": 9.0, "rel": 3.0, "dark": 0.0}, None]
    s = mouth_detail_summary(rows, [0.06, 0.08, 0.07, 0.02, 0.09], open_from=0.05)
    assert s == {"open_from": 0.05, "open_frames": 3, "dark_gap_frames": 1, "frames": 2, "mean": 6.0,
                 "p10": 4.4, "rel_mean": 1.5}
    assert mouth_detail_summary([None], [None])["mean"] is None
