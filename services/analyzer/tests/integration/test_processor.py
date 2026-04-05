"""Integration tests for process_game (ANLYT-01 + ANLYT-03).

Uses mocked AsyncSession with duck-typed game/rating rows (SimpleNamespace).
Pattern established in services/matchmaker/tests/test_persistence.py.

These are "integration" in the sense that they wire real Elo + ECO + processor
together, but do not touch a real Postgres instance.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.eco.classifier import ECOClassifier
from src.elo import INITIAL_RATING
from src.processor import process_game


@pytest.fixture(scope="module")
def classifier() -> ECOClassifier:
    return ECOClassifier.from_bundled_data()


def _make_game(
    *,
    game_id: uuid.UUID | None = None,
    white: str = "stockfish",
    black: str = "ethereal",
    result: str = "1-0",
    pgn: str = "1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 1-0",
    processed_at: datetime | None = None,
    opening_eco: str | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        id=game_id or uuid.UUID("00000000-0000-0000-0000-000000000001"),
        white=white,
        black=black,
        result=result,
        termination="checkmate",
        pgn=pgn,
        move_count=6,
        opening_eco=opening_eco,
        processed_at=processed_at,
        started_at=datetime(2026, 4, 4, 12, 0, 0, tzinfo=timezone.utc),
        completed_at=datetime(2026, 4, 4, 12, 5, 0, tzinfo=timezone.utc),
    )


def _make_rating(name: str, rating: int = INITIAL_RATING) -> SimpleNamespace:
    return SimpleNamespace(
        name=name,
        rating=rating,
        games_played=0,
        wins=0,
        draws=0,
        losses=0,
        updated_at=datetime.now(timezone.utc),
    )


def _make_session_with_rows(game, ratings: dict[str, SimpleNamespace]):
    """Build a mock session whose execute() returns the right row per query.

    Our processor issues three queries in order:
      1. SELECT games WHERE id = ? FOR UPDATE   -> game row
      2. SELECT engine_ratings WHERE name = sorted_names[0] FOR UPDATE -> row or None
      3. SELECT engine_ratings WHERE name = sorted_names[1] FOR UPDATE -> row or None
    """
    session = MagicMock()
    session.commit = AsyncMock()
    session.flush = AsyncMock()
    session.add = MagicMock()

    call_sequence = [game]  # first query returns the game
    if game is not None:
        # After the game, the processor calls _get_or_create_rating for each sorted engine name
        sorted_names = sorted([game.white, game.black])
        for name in sorted_names:
            call_sequence.append(ratings.get(name))

    async def execute(stmt):
        row = call_sequence.pop(0) if call_sequence else None
        mock_result = MagicMock()
        mock_result.scalar_one_or_none = MagicMock(return_value=row)
        return mock_result

    session.execute = AsyncMock(side_effect=execute)
    return session


async def test_process_game_updates_ratings(classifier):
    game = _make_game(result="1-0", white="stockfish", black="ethereal")
    white_rating = _make_rating("stockfish", 1500)
    black_rating = _make_rating("ethereal", 1500)
    session = _make_session_with_rows(
        game, {"ethereal": black_rating, "stockfish": white_rating}
    )

    await process_game(session, game.id, classifier)

    # Equal ratings, white wins -> +16 / -16 per Elo K=32
    assert white_rating.rating == 1516
    assert black_rating.rating == 1484
    assert white_rating.wins == 1
    assert black_rating.losses == 1
    assert white_rating.games_played == 1
    assert black_rating.games_played == 1
    assert game.processed_at is not None
    session.commit.assert_awaited_once()


async def test_process_game_idempotent_on_processed(classifier):
    already_processed_at = datetime(2026, 4, 4, 10, 0, 0, tzinfo=timezone.utc)
    game = _make_game(processed_at=already_processed_at)
    session = _make_session_with_rows(game, {})

    await process_game(session, game.id, classifier)

    # No rating rows loaded, no commit — processed_at early-exit fires
    assert session.commit.await_count == 0


async def test_process_game_missing_game_returns(classifier):
    session = _make_session_with_rows(None, {})  # type: ignore[arg-type]
    await process_game(
        session, uuid.UUID("00000000-0000-0000-0000-000000000099"), classifier
    )
    assert session.commit.await_count == 0


async def test_process_game_writes_eco(classifier):
    game = _make_game(pgn="1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 1-0")
    ratings = {"stockfish": _make_rating("stockfish"), "ethereal": _make_rating("ethereal")}
    session = _make_session_with_rows(game, ratings)

    await process_game(session, game.id, classifier)

    # Ruy Lopez -> some C-code
    assert game.opening_eco is not None
    assert game.opening_eco.startswith("C")


async def test_process_game_draw_counters(classifier):
    game = _make_game(result="1/2-1/2")
    ratings = {"stockfish": _make_rating("stockfish"), "ethereal": _make_rating("ethereal")}
    session = _make_session_with_rows(game, ratings)

    await process_game(session, game.id, classifier)

    assert ratings["stockfish"].draws == 1
    assert ratings["ethereal"].draws == 1
    assert ratings["stockfish"].wins == 0
    assert ratings["stockfish"].losses == 0


async def test_process_game_black_wins_counters(classifier):
    game = _make_game(result="0-1")
    ratings = {"stockfish": _make_rating("stockfish"), "ethereal": _make_rating("ethereal")}
    session = _make_session_with_rows(game, ratings)

    await process_game(session, game.id, classifier)

    assert ratings["stockfish"].losses == 1
    assert ratings["ethereal"].wins == 1
    assert ratings["stockfish"].rating < 1500
    assert ratings["ethereal"].rating > 1500


async def test_new_engine_creates_rating_row(classifier):
    """Engine with no existing rating row gets one via _get_or_create_rating."""
    game = _make_game(white="newbie", black="ethereal")
    # Only ethereal has an existing row; newbie is missing -> None
    ratings = {"ethereal": _make_rating("ethereal")}
    session = _make_session_with_rows(game, ratings)

    await process_game(session, game.id, classifier)

    # session.add should have been called at least once (for newbie)
    assert session.add.call_count >= 1


async def test_process_game_sets_processed_at_exactly_once(classifier):
    game = _make_game()
    ratings = {"stockfish": _make_rating("stockfish"), "ethereal": _make_rating("ethereal")}
    session = _make_session_with_rows(game, ratings)

    assert game.processed_at is None
    await process_game(session, game.id, classifier)
    first_mark = game.processed_at
    assert first_mark is not None

    # Second call: game.processed_at is set -> early exit
    # Rebuild a new session (process_game consumed call_sequence)
    session2 = _make_session_with_rows(game, ratings)
    await process_game(session2, game.id, classifier)
    assert game.processed_at == first_mark  # unchanged
    assert session2.commit.await_count == 0
