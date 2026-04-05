"""Minimal HTTP client for pushing ingest notifications to the analyzer.

Fire-and-forget semantics (Phase 4 D-03, D-05):
  - Short timeout (default 2s)
  - Exceptions propagate to caller (persistence.py) which logs WARN and moves on
  - No retries — backfill loop on the analyzer side handles misses
"""
from __future__ import annotations

import logging

import httpx

logger = logging.getLogger(__name__)


class AnalyzerClient:
    """HTTP client wrapper for POST {base_url}/ingest."""

    def __init__(self, base_url: str, timeout_seconds: float = 2.0):
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(timeout_seconds))

    async def notify(self, game_id: str) -> None:
        """POST game_id to /ingest.

        Raises httpx.HTTPError on network failure, timeout, or non-2xx response.
        Caller is expected to catch and log — per Phase 4 D-05 we never retry.
        """
        url = f"{self._base_url}/ingest"
        response = await self._client.post(url, json={"game_id": game_id})
        response.raise_for_status()

    async def close(self) -> None:
        await self._client.aclose()
