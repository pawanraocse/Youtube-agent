"""The pure measurements behind `scripts/video_quality_score.py`, on synthetic frames and
landmarks. numpy only, so they run in the studio's venv; the models the script also uses
(SyncNet, DWPose, s3fd) are exercised by running it in MuseTalk's venv."""
from __future__ import annotations

import numpy as np
import pytest

from scripts.video_quality_score import (blinks_per_minute, camera_kind, flicker, framing,
                                         identity_summary, laplacian_var, mouth_opening,
                                         noise_sigma, spread)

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
