"""Integration tests for GET /api/v1/games/export.pgn (API-05 bulk)."""
from types import SimpleNamespace
from unittest.mock import AsyncMock

from httpx import AsyncClient


class _AsyncStreamIter:
    """Async iterator that yields the given PGN strings."""

    def __init__(self, pgns: list[str]):
        self._pgns = iter(pgns)

    def __aiter__(self):
        return self

    async def __anext__(self):
        try:
            return next(self._pgns)
        except StopIteration:
            raise StopAsyncIteration


async def test_bulk_export_streams_concatenated_pgns(client: AsyncClient, mock_session):
    pgns = [
        '[Event "Test"]\n\n1. e4 e5 1-0',
        '[Event "Test 2"]\n\n1. d4 d5 0-1',
    ]
    mock_session.stream_scalars = AsyncMock(return_value=_AsyncStreamIter(pgns))

    client._transport.app.state.settings = SimpleNamespace(
        es_index_name="chess-games", max_bulk_pgn_games=10_000
    )

    response = await client.get("/api/v1/games/export.pgn")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/x-chess-pgn")
    assert 'attachment; filename="arena-games.pgn"' in response.headers["content-disposition"]
    body = response.text
    assert "1. e4 e5 1-0" in body
    assert "1. d4 d5 0-1" in body


async def test_bulk_export_respects_cap(client: AsyncClient, mock_session):
    mock_session.stream_scalars = AsyncMock(return_value=_AsyncStreamIter([]))
    client._transport.app.state.settings = SimpleNamespace(
        es_index_name="chess-games", max_bulk_pgn_games=100
    )

    response = await client.get("/api/v1/games/export.pgn")
    assert response.status_code == 200
    assert mock_session.stream_scalars.await_count == 1
    stmt = mock_session.stream_scalars.await_args.args[0]
    compiled = str(stmt.compile(compile_kwargs={"literal_binds": True}))
    assert "LIMIT 100" in compiled.upper()


async def test_bulk_export_applies_engine_filter(client: AsyncClient, mock_session):
    mock_session.stream_scalars = AsyncMock(return_value=_AsyncStreamIter([]))
    client._transport.app.state.settings = SimpleNamespace(
        es_index_name="chess-games", max_bulk_pgn_games=10_000
    )

    response = await client.get("/api/v1/games/export.pgn?engine=stockfish")
    assert response.status_code == 200
    stmt = mock_session.stream_scalars.await_args.args[0]
    compiled = str(stmt.compile(compile_kwargs={"literal_binds": True}))
    # white = 'stockfish' OR black = 'stockfish' in WHERE
    assert "stockfish" in compiled
