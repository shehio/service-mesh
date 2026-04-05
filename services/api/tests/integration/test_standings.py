"""Integration tests for /api/v1/standings (API-03)."""
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from httpx import AsyncClient


async def test_standings_returns_ranked_rows(client: AsyncClient, mock_session):
    # Two engines: stockfish (1700), lc0 (1650)
    stockfish = SimpleNamespace(
        name="stockfish",
        rating=1700,
        games_played=10,
        wins=7,
        draws=2,
        losses=1,
        updated_at=datetime(2026, 4, 5, 12, 0, 0, tzinfo=timezone.utc),
    )
    lc0 = SimpleNamespace(
        name="lc0",
        rating=1650,
        games_played=10,
        wins=5,
        draws=3,
        losses=2,
        updated_at=datetime(2026, 4, 5, 12, 0, 0, tzinfo=timezone.utc),
    )
    scalars_result = MagicMock()
    scalars_result.__iter__ = lambda self: iter([stockfish, lc0])
    mock_session.scalars = AsyncMock(return_value=scalars_result)

    response = await client.get("/api/v1/standings")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 2
    assert body[0]["rank"] == 1
    assert body[0]["name"] == "stockfish"
    assert body[0]["rating"] == 1700
    assert body[1]["rank"] == 2
    assert body[1]["name"] == "lc0"
