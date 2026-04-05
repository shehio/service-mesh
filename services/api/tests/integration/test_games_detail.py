"""Integration tests for /api/v1/games/{id} detail (API-02)."""
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from httpx import AsyncClient


def _make_game():
    gid = uuid.UUID("11111111-1111-1111-1111-111111111111")
    moves = [
        SimpleNamespace(
            move_number=1,
            color="white",
            move_uci="e2e4",
            move_san="e4",
            fen_after="rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
            eval_cp=20,
            depth=12,
            time_ms=100,
        ),
        SimpleNamespace(
            move_number=1,
            color="black",
            move_uci="e7e5",
            move_san="e5",
            fen_after="rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2",
            eval_cp=0,
            depth=12,
            time_ms=110,
        ),
    ]
    game = SimpleNamespace(
        id=gid,
        white="stockfish",
        black="lc0",
        result="1-0",
        termination="checkmate",
        move_count=2,
        opening_eco="C20",
        time_control={"mode": "fixed", "movetime": 1000},
        started_at=datetime(2026, 4, 5, 12, 0, 0, tzinfo=timezone.utc),
        completed_at=datetime(2026, 4, 5, 12, 5, 0, tzinfo=timezone.utc),
        pgn='[Event "Test"]\n\n1. e4 e5 1-0',
        moves=moves,
    )
    return gid, game


async def test_game_detail_returns_game_with_ordered_moves(
    client: AsyncClient, mock_session
):
    gid, game = _make_game()
    exec_result = MagicMock()
    exec_result.scalar_one_or_none = MagicMock(return_value=game)
    mock_session.execute = AsyncMock(return_value=exec_result)

    response = await client.get(f"/api/v1/games/{gid}")
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(gid)
    assert body["white"] == "stockfish"
    assert body["pgn"] == '[Event "Test"]\n\n1. e4 e5 1-0'
    assert len(body["moves"]) == 2
    assert body["moves"][0]["color"] == "white"
    assert body["moves"][1]["color"] == "black"


async def test_game_detail_returns_404_for_unknown_id(
    client: AsyncClient, mock_session
):
    exec_result = MagicMock()
    exec_result.scalar_one_or_none = MagicMock(return_value=None)
    mock_session.execute = AsyncMock(return_value=exec_result)

    missing_id = uuid.UUID("99999999-9999-9999-9999-999999999999")
    response = await client.get(f"/api/v1/games/{missing_id}")
    assert response.status_code == 404
