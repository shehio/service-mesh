"""Unit test: verify rank assignment logic on standings ordering."""
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from httpx import AsyncClient


async def test_standings_rank_starts_at_one_and_preserves_order(
    client: AsyncClient, mock_session
):
    now = datetime(2026, 4, 5, 12, 0, 0, tzinfo=timezone.utc)
    ordered = [
        SimpleNamespace(
            name="top",
            rating=1800,
            games_played=5,
            wins=4,
            draws=1,
            losses=0,
            updated_at=now,
        ),
        SimpleNamespace(
            name="mid",
            rating=1600,
            games_played=5,
            wins=2,
            draws=2,
            losses=1,
            updated_at=now,
        ),
        SimpleNamespace(
            name="low",
            rating=1400,
            games_played=5,
            wins=1,
            draws=1,
            losses=3,
            updated_at=now,
        ),
    ]
    scalars_result = MagicMock()
    scalars_result.__iter__ = lambda self: iter(ordered)
    mock_session.scalars = AsyncMock(return_value=scalars_result)

    response = await client.get("/api/v1/standings")
    body = response.json()
    assert [r["rank"] for r in body] == [1, 2, 3]
    assert [r["name"] for r in body] == ["top", "mid", "low"]
