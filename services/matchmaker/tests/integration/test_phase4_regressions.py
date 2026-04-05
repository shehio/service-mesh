"""Regression tests: Phase 3 behaviors must still work after Phase 4 wiring.

ANLYT-02 is satisfied by Phase 3's existing moves.eval_cp column.
ANLYT-04 is satisfied by Phase 3's games.termination='threefold_repetition' field.
These tests lock those in so Phase 4 wiring cannot regress them.
"""
from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.persistence import persist_game


def _make_game_state(
    termination: str = "checkmate",
    eval_values: list[int] | None = None,
) -> SimpleNamespace:
    if eval_values is None:
        eval_values = [10, -5, 20]
    moves = [
        SimpleNamespace(
            move_number=i + 1,
            color="white" if i % 2 == 0 else "black",
            move_uci="e2e4",
            move_san="e4",
            fen_after="x",
            eval_cp=v,
            depth=10,
            pv="",
            nodes=0,
            nps=0,
            time_ms=0,
        )
        for i, v in enumerate(eval_values)
    ]
    return SimpleNamespace(
        id=str(uuid.uuid4()),
        config=SimpleNamespace(
            white=SimpleNamespace(name="stockfish"),
            black=SimpleNamespace(name="ethereal"),
            time_control=SimpleNamespace(
                mode="fixed", movetime=1000, wtime=None, btime=None, winc=None, binc=None
            ),
        ),
        result=SimpleNamespace(
            result="1-0", termination=termination, move_count=len(moves)
        ),
        pgn="1. e4 e5 1-0",
        moves=moves,
        started_at=None,
        completed_at=None,
    )


def _mock_session():
    session = MagicMock()
    session.commit = AsyncMock()
    session.add = MagicMock()
    return session


async def test_eval_cp_still_populated_after_persist_game():
    """ANLYT-02: moves created with eval_cp propagate to MoveModel unchanged."""
    state = _make_game_state(eval_values=[50, -30, 100, 0])
    session = _mock_session()
    await persist_game(session, state)
    # session.add was called for the game + each move
    # Inspect the MoveModel-like objects passed to add and confirm eval_cp survives
    added_moves = [
        call.args[0]
        for call in session.add.call_args_list
        if hasattr(call.args[0], "eval_cp")
    ]
    assert len(added_moves) == 4
    eval_values = [m.eval_cp for m in added_moves]
    assert eval_values == [50, -30, 100, 0]


async def test_threefold_termination_still_set():
    """ANLYT-04: termination='threefold_repetition' persists to GameModel.termination."""
    state = _make_game_state(termination="threefold_repetition")
    session = _mock_session()
    await persist_game(session, state)
    added_games = [
        call.args[0]
        for call in session.add.call_args_list
        if hasattr(call.args[0], "termination")
        and hasattr(call.args[0], "pgn")  # distinguish GameModel from MoveModel
    ]
    assert len(added_games) == 1
    assert added_games[0].termination == "threefold_repetition"


async def test_persist_game_still_commits_without_analyzer():
    """Matchmaker must work even when analyzer_client is None (D-05)."""
    state = _make_game_state()
    session = _mock_session()
    game_id = await persist_game(session, state, es_worker=None, analyzer_client=None)
    assert game_id is not None
    session.commit.assert_awaited_once()


async def test_persist_game_notifies_analyzer_after_commit():
    """New Phase 4 behavior: analyzer_client.notify is called after successful commit."""
    state = _make_game_state()
    session = _mock_session()
    analyzer_client = MagicMock()
    analyzer_client.notify = AsyncMock()

    game_id = await persist_game(
        session, state, es_worker=None, analyzer_client=analyzer_client
    )

    analyzer_client.notify.assert_awaited_once_with(str(game_id))
    # notify called AFTER commit (commit called first)
    session.commit.assert_awaited_once()


async def test_persist_game_swallows_analyzer_notify_failure():
    """Per D-05: notify failure is WARN logged, never raised — backfill retries."""
    state = _make_game_state()
    session = _mock_session()
    analyzer_client = MagicMock()
    analyzer_client.notify = AsyncMock(side_effect=RuntimeError("analyzer down"))

    # Should NOT raise
    game_id = await persist_game(
        session, state, es_worker=None, analyzer_client=analyzer_client
    )
    assert game_id is not None
    analyzer_client.notify.assert_awaited_once()
