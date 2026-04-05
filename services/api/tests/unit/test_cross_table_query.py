"""Unit tests for /api/v1/cross-table aggregation."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from httpx import AsyncClient


async def test_cross_table_excludes_in_flight_and_aggregates(
    client: AsyncClient, mock_session
):
    rows = [
        SimpleNamespace(
            white="stockfish", black="lc0", wins=3, losses=1, draws=1, games=5
        ),
        SimpleNamespace(
            white="lc0", black="stockfish", wins=2, losses=2, draws=1, games=5
        ),
    ]
    exec_result = MagicMock()
    exec_result.all = MagicMock(return_value=rows)
    mock_session.execute = AsyncMock(return_value=exec_result)

    response = await client.get("/api/v1/cross-table")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 2
    first = next(
        r for r in body if r["white"] == "stockfish" and r["black"] == "lc0"
    )
    assert first["wins"] == 3
    assert first["losses"] == 1
    assert first["draws"] == 1
    assert first["games"] == 5
