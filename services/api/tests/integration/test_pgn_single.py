"""Integration tests for /api/v1/games/{id}/pgn (API-05 single)."""
import uuid
from unittest.mock import AsyncMock

from httpx import AsyncClient


async def test_single_pgn_download(client: AsyncClient, mock_session):
    gid = uuid.UUID("22222222-2222-2222-2222-222222222222")
    pgn_text = '[Event "Test"]\n[White "stockfish"]\n[Black "lc0"]\n\n1. e4 e5 1-0'
    mock_session.scalar = AsyncMock(return_value=pgn_text)

    response = await client.get(f"/api/v1/games/{gid}/pgn")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/x-chess-pgn")
    assert (
        f'attachment; filename="game-{gid}.pgn"'
        in response.headers["content-disposition"]
    )
    assert response.text == pgn_text


async def test_single_pgn_returns_404_when_missing(
    client: AsyncClient, mock_session
):
    mock_session.scalar = AsyncMock(return_value=None)
    gid = uuid.UUID("33333333-3333-3333-3333-333333333333")
    response = await client.get(f"/api/v1/games/{gid}/pgn")
    assert response.status_code == 404
