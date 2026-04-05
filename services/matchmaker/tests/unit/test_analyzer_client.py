"""Unit tests for AnalyzerClient fire-and-forget push (Phase 4 D-03, D-05)."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import httpx
import pytest

from src.analyzer_client import AnalyzerClient


def _resp(status: int, **kwargs) -> httpx.Response:
    """Build an httpx.Response with a bound Request so raise_for_status() works."""
    request = httpx.Request("POST", "http://analyzer.test:8000/ingest")
    return httpx.Response(status, request=request, **kwargs)


async def test_notify_posts_to_ingest():
    client = AnalyzerClient("http://analyzer.test:8000", timeout_seconds=2.0)
    mock_response = _resp(202, json={"status": "accepted", "game_id": "g-1"})
    with patch.object(
        client._client, "post", new=AsyncMock(return_value=mock_response)
    ) as mock_post:
        await client.notify("g-1")
        mock_post.assert_awaited_once()
        args, kwargs = mock_post.call_args
        assert args[0] == "http://analyzer.test:8000/ingest"
        assert kwargs.get("json") == {"game_id": "g-1"}
    await client.close()


async def test_notify_raises_on_timeout():
    client = AnalyzerClient("http://analyzer.test:8000", timeout_seconds=0.1)
    with patch.object(
        client._client,
        "post",
        new=AsyncMock(side_effect=httpx.TimeoutException("timed out")),
    ):
        with pytest.raises(httpx.TimeoutException):
            await client.notify("g-1")
    await client.close()


async def test_notify_raises_on_5xx():
    client = AnalyzerClient("http://analyzer.test:8000")
    mock_response = _resp(500, text="internal error")
    with patch.object(
        client._client, "post", new=AsyncMock(return_value=mock_response)
    ):
        with pytest.raises(httpx.HTTPStatusError):
            await client.notify("g-1")
    await client.close()


async def test_close_releases_client():
    client = AnalyzerClient("http://analyzer.test:8000")
    with patch.object(client._client, "aclose", new=AsyncMock()) as mock_close:
        await client.close()
        mock_close.assert_awaited_once()


async def test_base_url_trailing_slash_stripped():
    client = AnalyzerClient("http://analyzer.test:8000/")
    mock_response = _resp(202, json={})
    with patch.object(
        client._client, "post", new=AsyncMock(return_value=mock_response)
    ) as mock_post:
        await client.notify("g-1")
        args, _ = mock_post.call_args
        assert args[0] == "http://analyzer.test:8000/ingest"  # no double slash
    await client.close()
