"""Tests for the Elasticsearch backfill loop.

Uses mock AsyncSession since asyncpg requires a real PostgreSQL connection.
"""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

from elasticsearch import ApiError

from src.db.models import GameModel
from src.es.backfill import _run_once


def _game(**overrides) -> GameModel:
    now = datetime(2026, 4, 4, 10, 0, tzinfo=timezone.utc)
    fields = dict(
        id=uuid.uuid4(),
        white="stockfish",
        black="ethereal",
        result="1-0",
        termination="checkmate",
        pgn="1. e4 e5 1-0",
        move_count=2,
        opening_eco="C20",
        started_at=now,
        completed_at=now,
        processed_at=now,
    )
    return GameModel(**{**fields, **overrides})


def _session_factory(games: list[GameModel], avg_evals: list[tuple]):
    session = MagicMock()
    session.scalars = AsyncMock(return_value=MagicMock(all=MagicMock(return_value=games)))
    result = MagicMock()
    result.tuples.return_value.all.return_value = avg_evals
    session.execute = AsyncMock(return_value=result)
    session.commit = AsyncMock()

    @asynccontextmanager
    async def factory():
        yield session

    return factory, session


async def test_indexes_the_eco_code_and_marks_the_game_synced():
    game = _game()
    factory, session = _session_factory([game], [(game.id, 12.5)])
    es = AsyncMock()

    assert await _run_once(factory, es, "chess-games", 50) == 1

    call = es.index.await_args.kwargs
    assert call["id"] == str(game.id)
    assert call["document"]["opening_eco"] == "C20"
    assert call["document"]["avg_eval_cp"] == 12.5
    assert game.es_synced_at is not None
    session.commit.assert_awaited_once()


async def test_a_refused_game_stays_unsynced_and_the_rest_go_through():
    bad, good = _game(), _game()
    factory, _ = _session_factory([bad, good], [])
    es = AsyncMock()
    es.index.side_effect = [ApiError("mapping error", meta=MagicMock(status=400), body={}), None]

    assert await _run_once(factory, es, "chess-games", 50) == 1
    assert bad.es_synced_at is None
    assert good.es_synced_at is not None


async def test_only_looks_at_unsynced_games_the_analyzer_is_done_with():
    factory, session = _session_factory([], [])

    assert await _run_once(factory, AsyncMock(), "chess-games", 50) == 0

    query = str(session.scalars.await_args.args[0])
    assert "es_synced_at IS NULL" in query
    assert "processed_at IS NOT NULL" in query
