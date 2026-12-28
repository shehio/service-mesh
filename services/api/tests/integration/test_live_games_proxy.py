"""Integration tests for /api/v1/live-games proxy (RESEARCH.md Pattern 12)."""
from unittest.mock import AsyncMock, MagicMock

import httpx
from httpx import AsyncClient


def _fake_response(status: int, json_body):
    req = httpx.Request("GET", "http://matchmaker/live-games")
    return httpx.Response(status, request=req, json=json_body)


async def test_live_games_proxy_returns_matchmaker_json(client: AsyncClient):
    expected = [
        {
            "game_id": "g-1",
            "white": "stockfish",
            "black": "lc0",
            "fen": "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
            "last_move_uci": "e2e4",
            "last_move_san": "e4",
            "move_number": 1,
            "last_eval_cp": 20,
            "started_at": "2026-04-05T12:00:00+00:00",
        }
    ]
    mock_client = MagicMock()
    mock_client.get = AsyncMock(return_value=_fake_response(200, expected))
    client._transport.app.state.matchmaker_client = mock_client

    response = await client.get("/api/v1/live-games")
    assert response.status_code == 200
    assert response.json() == expected
    mock_client.get.assert_awaited_once_with("/live-games")


async def test_live_games_proxy_returns_503_on_error(client: AsyncClient):
    mock_client = MagicMock()
    mock_client.get = AsyncMock(side_effect=httpx.ConnectError("connection refused"))
    client._transport.app.state.matchmaker_client = mock_client

    response = await client.get("/api/v1/live-games")
    assert response.status_code == 503
    assert "connection refused" not in response.text
