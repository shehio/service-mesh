"""Elo rating computation (Phase 4 ANLYT-01).

Implements standard Elo with K=32, initial rating 1500 per CONTEXT.md D-06.
Formula is identical to elote.competitors.elo.EloCompetitor.beat/tied, verified
at https://github.com/wdm0006/elote/blob/master/elote/competitors/elo.py.

We inline the math (rather than pull elote as a dep) because:
  1. Glicko-2 is explicitly out of scope (REQUIREMENTS.md §Out of Scope), so
     elote's competitor hierarchy is dead weight.
  2. Pure functions over an explicit dataclass are more testable than mocking
     a BaseCompetitor subclass.
  3. The formula is ~30 lines and completely stable (no ongoing maintenance).
"""
from __future__ import annotations

from dataclasses import dataclass


K_FACTOR: int = 32
"""Rating sensitivity. K=32 gives fast convergence (~30 games to visible spread)
per D-06 dev-experience preference."""

INITIAL_RATING: int = 1500
"""Default rating for a previously-unseen engine per D-06."""

BASE_DIVISOR: int = 400
"""Standard Elo scale: transformed rating = 10^(rating/400)."""


@dataclass(frozen=True)
class EloUpdate:
    """Result of a single pairwise Elo update.

    Rounded integers (not floats) per D-07 (engine_ratings.rating is INTEGER).
    """

    white_new: int
    black_new: int
    white_delta: int
    black_delta: int


def expected_score(rating_a: float, rating_b: float) -> float:
    """Expected score of A vs B under standard Elo. Returns a value in [0, 1].

    expected_score(a, b) + expected_score(b, a) == 1 (zero-sum).
    expected_score(r, r) == 0.5 (equal ratings = even match).
    """
    ra = 10 ** (rating_a / BASE_DIVISOR)
    rb = 10 ** (rating_b / BASE_DIVISOR)
    return ra / (ra + rb)


def compute_update(
    white_rating: int,
    black_rating: int,
    result: str,
    k: float = K_FACTOR,
) -> EloUpdate:
    """Compute new ratings for a single completed game.

    Args:
        white_rating: White's current rating (int per D-07).
        black_rating: Black's current rating (int per D-07).
        result: Game result string. Legal values (from GameModel.result):
            "1-0"     — white wins
            "0-1"     — black wins
            "1/2-1/2" — draw
        k: K-factor. Defaults to K_FACTOR (32). Parameterized for testability.

    Returns:
        EloUpdate with rounded integer ratings and deltas.

    Raises:
        ValueError: If `result` is not one of the three legal values. This
            defends against unfinished games (result='*') and corrupt data.
    """
    if result == "1-0":
        white_actual, black_actual = 1.0, 0.0
    elif result == "0-1":
        white_actual, black_actual = 0.0, 1.0
    elif result == "1/2-1/2":
        white_actual, black_actual = 0.5, 0.5
    else:
        raise ValueError(
            f"Unknown game result {result!r}; expected '1-0', '0-1', or '1/2-1/2'"
        )

    white_expected = expected_score(white_rating, black_rating)
    black_expected = 1.0 - white_expected  # zero-sum

    white_new_f = white_rating + k * (white_actual - white_expected)
    black_new_f = black_rating + k * (black_actual - black_expected)

    # Round to int (engine_ratings.rating is INTEGER per D-07)
    white_new = round(white_new_f)
    black_new = round(black_new_f)

    return EloUpdate(
        white_new=white_new,
        black_new=black_new,
        white_delta=white_new - white_rating,
        black_delta=black_new - black_rating,
    )
