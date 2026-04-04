"""Tests for game persistence layer (DATA-01, DATA-02).

Uses mock AsyncSession since asyncpg requires a real PostgreSQL connection.
Tests verify that persist_game correctly creates GameModel/MoveModel instances
and commits them in a single transaction.
"""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, call

import pytest

from src.db.models import GameModel, MoveModel
from src.persistence import persist_game


def make_sample_game_state(
    game_id: str | None = None,
    num_moves: int = 3,
) -> SimpleNamespace:
    """Create a valid GameState-like object with moves, result, and PGN.

    Uses SimpleNamespace to duck-type the GameState interface, avoiding
    a hard dependency on the game-manager models module.
    """
    if game_id is None:
        game_id = str(uuid.uuid4())

    white_engine = SimpleNamespace(name="stockfish", url="http://stockfish:8000")
    black_engine = SimpleNamespace(name="ethereal", url="http://ethereal:8000")
    time_control = SimpleNamespace(
        mode="fixed",
        movetime=1000,
        wtime=60000,
        btime=60000,
        winc=0,
        binc=0,
    )
    adjudication = SimpleNamespace(
        draw_enabled=True,
        draw_score_threshold=10,
        draw_move_count=10,
        draw_min_move=40,
        resign_enabled=True,
        resign_score_threshold=-500,
        resign_move_count=5,
        resign_min_move=40,
    )
    config = SimpleNamespace(
        white=white_engine,
        black=black_engine,
        time_control=time_control,
        adjudication=adjudication,
    )

    result = SimpleNamespace(
        result="1-0",
        termination="checkmate",
        move_count=num_moves,
    )

    moves = []
    fens = [
        "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
        "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2",
        "rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2",
    ]
    uci_moves = ["e2e4", "e7e5", "g1f3"]
    san_moves = ["e4", "e5", "Nf3"]
    colors = ["white", "black", "white"]

    for i in range(num_moves):
        moves.append(
            SimpleNamespace(
                move_number=(i // 2) + 1,
                color=colors[i],
                move_uci=uci_moves[i],
                move_san=san_moves[i],
                fen_after=fens[i],
                eval_cp=30 if i % 2 == 0 else -25,
                depth=20,
                pv="e2e4 e7e5",
                nodes=100000,
                nps=500000,
                time_ms=200,
            )
        )

    return SimpleNamespace(
        id=game_id,
        config=config,
        status="completed",
        result=result,
        moves=moves,
        pgn='[Event "Arena"]\n[White "stockfish"]\n[Black "ethereal"]\n\n1. e4 e5 2. Nf3 1-0',
        started_at="2026-04-04T10:00:00+00:00",
        completed_at="2026-04-04T10:05:00+00:00",
    )


def _make_mock_session():
    """Create a mock session with sync add() and async commit()."""
    session = MagicMock()
    session.commit = AsyncMock()
    return session


@pytest.mark.asyncio
async def test_game_persistence_creates_game_model():
    """persist_game adds a GameModel with correct fields from GameState."""
    session = _make_mock_session()
    game_state = make_sample_game_state()

    await persist_game(session, game_state)

    # Collect all objects passed to session.add
    added = [c.args[0] for c in session.add.call_args_list]
    games = [obj for obj in added if isinstance(obj, GameModel)]

    assert len(games) == 1
    game = games[0]
    assert game.white == "stockfish"
    assert game.black == "ethereal"
    assert game.result == "1-0"
    assert game.termination == "checkmate"
    assert game.move_count == 3
    assert "e4" in game.pgn
    assert game.time_control is not None
    assert game.time_control["mode"] == "fixed"


@pytest.mark.asyncio
async def test_move_persistence_creates_move_models():
    """persist_game adds MoveModel instances for each move in the GameState."""
    session = _make_mock_session()
    game_state = make_sample_game_state(num_moves=3)

    await persist_game(session, game_state)

    added = [c.args[0] for c in session.add.call_args_list]
    moves = [obj for obj in added if isinstance(obj, MoveModel)]

    assert len(moves) == 3
    assert moves[0].move_uci == "e2e4"
    assert moves[0].color == "white"
    assert moves[0].eval_cp == 30
    assert moves[1].move_uci == "e7e5"
    assert moves[1].color == "black"
    assert moves[2].move_san == "Nf3"
    assert moves[2].depth == 20
    assert moves[2].nodes == 100000
    assert moves[2].nps == 500000
    assert moves[2].time_ms == 200


@pytest.mark.asyncio
async def test_persist_game_commits_transaction():
    """persist_game calls session.commit() exactly once (batch transaction per D-06)."""
    session = _make_mock_session()
    game_state = make_sample_game_state()

    await persist_game(session, game_state)

    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_persist_game_enqueues_es_sync():
    """When es_worker is provided, persist_game enqueues an ES document after commit."""
    session = _make_mock_session()
    es_worker = AsyncMock()
    game_state = make_sample_game_state()

    game_id = await persist_game(session, game_state, es_worker=es_worker)

    # ES enqueue should happen after commit
    es_worker.enqueue.assert_awaited_once()
    doc_id, doc_body = es_worker.enqueue.call_args.args
    assert doc_id == str(game_id)
    assert doc_body["white"] == "stockfish"
    assert doc_body["black"] == "ethereal"
    assert doc_body["result"] == "1-0"
    assert doc_body["termination"] == "checkmate"
    assert doc_body["move_count"] == 3
    assert isinstance(doc_body["avg_eval_cp"], float)


@pytest.mark.asyncio
async def test_persist_game_without_es_worker():
    """When es_worker is None, persist_game still works (no ES sync, no error)."""
    session = _make_mock_session()
    game_state = make_sample_game_state()

    game_id = await persist_game(session, game_state, es_worker=None)

    assert isinstance(game_id, uuid.UUID)
    session.commit.assert_awaited_once()
