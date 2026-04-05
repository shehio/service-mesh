"""Unit test: openings endpoint returns per-ECO per-engine W/D/L."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from httpx import AsyncClient


async def test_openings_aggregation(client: AsyncClient, mock_session):
    rows = [
        SimpleNamespace(
            opening_eco="C20",
            engine="stockfish",
            wins=3,
            losses=1,
            draws=2,
            games=6,
        ),
        SimpleNamespace(
            opening_eco="B20",
            engine="lc0",
            wins=1,
            losses=2,
            draws=1,
            games=4,
        ),
    ]
    exec_result = MagicMock()
    exec_result.all = MagicMock(return_value=rows)
    mock_session.execute = AsyncMock(return_value=exec_result)

    response = await client.get("/api/v1/openings")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 2
    assert body[0]["opening_eco"] == "C20"
    assert body[0]["wins"] == 3
    assert body[1]["opening_eco"] == "B20"
