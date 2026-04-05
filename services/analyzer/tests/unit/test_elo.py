"""Unit tests for Elo math (ANLYT-01).

Phase 4 D-06: K=32, initial=1500, standard Elo.
Phase 4 D-07: rating stored as INTEGER — no float leaks.
Phase 4 D-08: per-game update from result string "1-0"/"0-1"/"1/2-1/2".
"""
from __future__ import annotations

import pytest

from src.elo import (
    EloUpdate,
    INITIAL_RATING,
    K_FACTOR,
    compute_update,
    expected_score,
)


def test_constants():
    assert K_FACTOR == 32
    assert INITIAL_RATING == 1500


def test_equal_ratings_white_wins():
    """Two 1500-rated engines, white wins -> +16/-16 exactly (standard Elo K=32)."""
    result = compute_update(1500, 1500, "1-0")
    assert result == EloUpdate(
        white_new=1516, black_new=1484, white_delta=16, black_delta=-16
    )


def test_equal_ratings_black_wins():
    result = compute_update(1500, 1500, "0-1")
    assert result == EloUpdate(
        white_new=1484, black_new=1516, white_delta=-16, black_delta=16
    )


def test_equal_ratings_draw():
    """Draw between equal ratings -> no change (expected=actual=0.5)."""
    result = compute_update(1500, 1500, "1/2-1/2")
    assert result.white_delta == 0
    assert result.black_delta == 0
    assert result.white_new == 1500
    assert result.black_new == 1500


def test_underdog_win_larger_delta():
    """1400 beats 1600 -> underdog gains more than 16 (expected ~24)."""
    result = compute_update(1400, 1600, "1-0")
    assert result.white_delta > 16
    assert result.white_delta == -result.black_delta  # zero-sum (equal ratings case)


def test_favored_win_smaller_delta():
    """1600 beats 1400 -> favored gains less than 16 (expected ~8)."""
    result = compute_update(1600, 1400, "1-0")
    assert 0 < result.white_delta < 16


def test_underdog_loss_larger_negative_delta():
    """1600 loses to 1400 -> favored loses more than 16."""
    result = compute_update(1600, 1400, "0-1")
    assert result.white_delta < -16


@pytest.mark.parametrize("bad_result", ["", "*", "foo", "win", "1-1", "1/2"])
def test_invalid_result_raises(bad_result):
    with pytest.raises(ValueError):
        compute_update(1500, 1500, bad_result)


@pytest.mark.parametrize(
    "a,b",
    [(1500, 1500), (1400, 1600), (2200, 1100), (1000, 1000), (1500, 1501)],
)
def test_expected_score_symmetry(a, b):
    """Zero-sum: expected_score(a, b) + expected_score(b, a) == 1."""
    assert expected_score(a, b) + expected_score(b, a) == pytest.approx(1.0)


def test_expected_score_equal_ratings():
    assert expected_score(1500, 1500) == pytest.approx(0.5)


def test_expected_score_monotonic():
    """Higher rating -> higher expected score vs fixed opponent."""
    assert expected_score(1600, 1500) > expected_score(1500, 1500) > expected_score(1400, 1500)


def test_ratings_are_integers():
    """Per D-07 the DB column is INTEGER — compute_update must return ints."""
    result = compute_update(1500, 1500, "1-0")
    assert isinstance(result.white_new, int)
    assert isinstance(result.black_new, int)
    assert isinstance(result.white_delta, int)
    assert isinstance(result.black_delta, int)


@pytest.mark.parametrize(
    "white,black,result",
    [
        (1500, 1500, "1-0"),
        (1500, 1500, "1/2-1/2"),
        (1400, 1600, "1-0"),
        (1600, 1400, "0-1"),
        (2500, 800, "1/2-1/2"),
    ],
)
def test_zero_sum_delta(white, black, result):
    """Rounding may produce ±1 discrepancy but total rating transfer is conserved within 1."""
    update = compute_update(white, black, result)
    assert abs(update.white_delta + update.black_delta) <= 1


def test_underdog_draw_gains_rating():
    """A draw from the underdog's side is a net gain."""
    update = compute_update(1400, 1600, "1/2-1/2")
    assert update.white_delta > 0
    assert update.black_delta < 0


def test_custom_k_factor():
    """compute_update accepts a k= override for testability."""
    update_default = compute_update(1500, 1500, "1-0")
    update_high_k = compute_update(1500, 1500, "1-0", k=64)
    assert update_high_k.white_delta > update_default.white_delta
