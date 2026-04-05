"""Live-games proxy router (api-exposed path for matchmaker's in-memory /live-games).

Dashboard hits /api/v1/live-games (same origin via Istio HTTPRoute). This
handler proxies to matchmaker.chess-services.svc.cluster.local:8000/live-games
through the lifespan-owned httpx.AsyncClient. Single origin for the SPA
(CONTEXT.md D-03a); matchmaker stays internal-only.

RESEARCH.md Pattern 12: the proxy returns 503 on any httpx error so the
dashboard can distinguish "no live games" (empty list) from "matchmaker
unreachable" (5xx) and render an appropriate empty-state.
"""
from __future__ import annotations

import logging

import httpx
from fastapi import APIRouter, HTTPException, Request

logger = logging.getLogger(__name__)

router = APIRouter(tags=["live"])


@router.get("/live-games")
async def live_games_proxy(request: Request) -> list[dict]:
    """Proxy to matchmaker /live-games. Returns JSON array verbatim."""
    client: httpx.AsyncClient = request.app.state.matchmaker_client
    try:
        resp = await client.get("/live-games")
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPError as exc:
        logger.warning("matchmaker /live-games unavailable: %s", exc)
        raise HTTPException(
            status_code=503, detail=f"matchmaker unavailable: {exc}"
        )
