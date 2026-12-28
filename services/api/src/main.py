"""API FastAPI application (Phase 5).

Read-only query service for chess arena data.

Lifespan (RESEARCH.md Pattern 1):
  - Build Settings from env
  - Create DB engine + session factory
  - Create async Elasticsearch client
  - Create httpx AsyncClient for matchmaker proxy (used by /live-games in 05-02)
  - Stash all handles on app.state
  - On shutdown: close matchmaker client, close es client, dispose db engine

Endpoints:
  - /health           — liveness probe
  - /ready            — readiness probe (SELECT 1 against DB)
  - /api/v1/games/*   — game detail + PGN download (plan 05-01)
  - /api/v1/standings — engine standings (plan 05-01)
  - /api/v1/cross-table — head-to-head aggregation (plan 05-01)
  - /api/v1/openings  — ECO-per-engine aggregation (plan 05-01)
  - /api/v1/live-games proxy + /api/v1/games list lands in plan 05-02.
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text

from src.config import Settings
from src.db import create_db_engine, create_session_factory
from src.es.client import create_es_client
from src.routers import cross_table, games, live, openings, standings

logger = logging.getLogger("api")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()

    db_engine = create_db_engine(settings.async_database_url)
    session_factory = create_session_factory(db_engine)
    es_client = create_es_client(settings.elasticsearch_url)
    matchmaker_client = httpx.AsyncClient(
        base_url=settings.matchmaker_url, timeout=5.0
    )

    app.state.settings = settings
    app.state.session_factory = session_factory
    app.state.es_client = es_client
    app.state.matchmaker_client = matchmaker_client

    logger.info(
        "API service ready (db=%s, es=%s)",
        settings.database_url.split("@")[-1],
        settings.elasticsearch_url,
    )

    yield

    await matchmaker_client.aclose()
    await es_client.close()
    await db_engine.dispose()
    logger.info("API shutdown complete")


app = FastAPI(
    title="Chess Engine Arena - API",
    description="Read-only query API serving games, ratings, cross-tables, PGN export",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(games.router, prefix="/api/v1")
app.include_router(standings.router, prefix="/api/v1")
app.include_router(cross_table.router, prefix="/api/v1")
app.include_router(openings.router, prefix="/api/v1")
app.include_router(live.router, prefix="/api/v1")


@app.get("/health")
@app.get("/api/v1/health")
async def health():
    """Liveness probe — returns 200 as long as the process is alive.

    Exposed at both `/health` (Kubernetes in-pod liveness probe) and
    `/api/v1/health` (public smoke checks via the Istio HTTPRoute, which
    path-matches `/api/*` without rewriting — see k8s/istio/httproute.yaml).
    """
    return {"status": "ok", "service": "api"}


@app.get("/ready")
async def ready():
    """Readiness probe: verify DB session factory + ES client are wired.

    Under ASGITransport in tests, lifespan is not invoked, so fixtures inject
    fakes on app.state directly. In production, lifespan runs SELECT 1 against
    PG to verify the pool is healthy.
    """
    session_factory = getattr(app.state, "session_factory", None)
    es_client = getattr(app.state, "es_client", None)
    if session_factory is None or es_client is None:
        return JSONResponse(status_code=503, content={"status": "starting"})
    try:
        async with session_factory() as session:
            await session.execute(text("SELECT 1"))
    except Exception:
        logger.exception("Readiness check failed")
        return JSONResponse(
            status_code=503,
            content={"status": "db_error", "detail": "database unavailable"},
        )
    return {"status": "ready"}
