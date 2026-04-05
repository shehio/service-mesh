"""Integration tests for /api/v1/games list endpoint (API-01)."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from httpx import AsyncClient


def _es_hit(game_id: str, white: str, black: str) -> dict:
    return {
        "_source": {
            "game_id": game_id,
            "white": white,
            "black": black,
            "result": "1-0",
            "termination": "checkmate",
            "move_count": 40,
            "opening_eco": "C20",
            "started_at": "2026-04-05T12:00:00+00:00",
            "completed_at": "2026-04-05T12:05:00+00:00",
        }
    }


async def test_games_list_returns_paginated_from_es(client: AsyncClient, mock_es_client):
    mock_es_client.search = AsyncMock(
        return_value={
            "hits": {
                "total": {"value": 2},
                "hits": [
                    _es_hit("11111111-1111-1111-1111-111111111111", "stockfish", "lc0"),
                    _es_hit("22222222-2222-2222-2222-222222222222", "lc0", "stockfish"),
                ],
            }
        }
    )
    # Settings fake — attach es_index_name
    client._transport.app.state.settings = SimpleNamespace(
        es_index_name="chess-games", max_bulk_pgn_games=10_000
    )

    response = await client.get("/api/v1/games")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert body["offset"] == 0
    assert body["limit"] == 50
    assert len(body["items"]) == 2
    assert body["items"][0]["white"] == "stockfish"


async def test_games_list_passes_engine_filter(client: AsyncClient, mock_es_client):
    mock_es_client.search = AsyncMock(
        return_value={"hits": {"total": {"value": 0}, "hits": []}}
    )
    client._transport.app.state.settings = SimpleNamespace(
        es_index_name="chess-games", max_bulk_pgn_games=10_000
    )

    response = await client.get("/api/v1/games?engine=stockfish")
    assert response.status_code == 200
    assert mock_es_client.search.await_count == 1
    call_kwargs = mock_es_client.search.await_args.kwargs
    body = call_kwargs["body"]
    must = body["query"]["bool"]["must"]
    # engine filter is a bool.should with white/black terms
    assert any("bool" in m and "should" in m["bool"] for m in must)


async def test_games_list_pg_fallback(client: AsyncClient, mock_session):
    # PG path: execute returns rows, scalar returns count
    row = SimpleNamespace(
        id="33333333-3333-3333-3333-333333333333",
        white="stockfish",
        black="lc0",
        result="1-0",
        termination="checkmate",
        move_count=40,
        opening_eco="C20",
        started_at="2026-04-05T12:00:00+00:00",
        completed_at="2026-04-05T12:05:00+00:00",
    )
    exec_result = MagicMock()
    exec_result.all = MagicMock(return_value=[row])
    mock_session.execute = AsyncMock(return_value=exec_result)
    mock_session.scalar = AsyncMock(return_value=1)

    response = await client.get("/api/v1/games?source=pg")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert len(body["items"]) == 1
    assert body["items"][0]["white"] == "stockfish"
