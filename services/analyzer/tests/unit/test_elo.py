"""Unit tests for Elo math (ANLYT-01).

STUB — test bodies filled in by Plan 04-02.
"""
import pytest


pytestmark = pytest.mark.skip(reason="Wave 0 stub — implemented in Plan 04-02")


def test_equal_ratings_white_wins():
    # Plan 04-02: assert compute_update(1500, 1500, "1-0") == EloUpdate(1516, 1484, +16, -16)
    pass


def test_equal_ratings_draw():
    # Plan 04-02: assert compute_update(1500, 1500, "1/2-1/2") has delta 0
    pass


def test_underdog_win_larger_delta():
    # Plan 04-02: assert compute_update(1400, 1600, "1-0") delta > 16
    pass


def test_black_wins():
    # Plan 04-02
    pass


def test_invalid_result_raises():
    # Plan 04-02: ValueError on "*", "foo", ""
    pass


def test_rounding_half_even():
    # Plan 04-02: exact integer output, no float drift
    pass


def test_expected_score_symmetry():
    # Plan 04-02: expected_score(a, b) + expected_score(b, a) == 1.0
    pass
