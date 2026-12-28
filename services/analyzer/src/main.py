"""Analyzer FastAPI application (Phase 4 ANLYT-01 + ANLYT-03).

Lifespan wiring (RESEARCH.md Pattern 1):
  - Build Settings from env
  - Create DB engine + session factory
  - Load ECO classifier from bundled TSV data (~604ms)
  - Pre-seed engine_ratings from ENGINE_LIST (INSERT ... ON CONFLICT DO NOTHING)
    -> eliminates first-game-for-new-engine race (Pitfall 2)
  - Spawn backfill_loop as a background task
  - On shutdown: cancel backfill, dispose engine

Endpoints:
  - POST /ingest  — fire-and-forget push from matchmaker (returns 202)
  - GET  /health  — liveness probe
  - GET  /ready   — readiness probe with unprocessed_games count
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.backfill import backfill_loop
from src.config import Settings
from src.db import create_db_engine, create_session_factory
from src.db.models import EngineRatingModel, GameModel  # analyzer-owned duplicate
from src.eco.classifier import ECOClassifier
from src.elo import INITIAL_RATING
from src.processor import process_game

logger = logging.getLogger("analyzer")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

# The event loop only keeps weak references to tasks, so hold them until they finish.
_ingest_tasks: set[asyncio.Task] = set()


async def _preseed_engine_ratings(session_factory, engine_names: list[str]) -> None:
    """INSERT rating rows for all known engines, ON CONFLICT DO NOTHING.

    Eliminates the race described in RESEARCH.md Pitfall 2 / Open Question 1.
    Engines not in ENGINE_LIST will still get rows created lazily by
    _get_or_create_rating on first game.
    """
    if not engine_names:
        logger.info("No engine names to pre-seed (ENGINE_LIST empty)")
        return

    now = datetime.now(timezone.utc)
    rows = [
        {
            "name": name,
            "rating": INITIAL_RATING,
            "games_played": 0,
            "wins": 0,
            "draws": 0,
            "losses": 0,
            "updated_at": now,
        }
        for name in engine_names
    ]

    async with session_factory() as session:
        stmt = pg_insert(EngineRatingModel).values(rows)
        stmt = stmt.on_conflict_do_nothing(index_elements=["name"])
        await session.execute(stmt)
        await session.commit()

    logger.info("Pre-seeded engine_ratings for %d engines: %s", len(engine_names), engine_names)


async def _safe_process(game_id: str, session_factory, classifier) -> None:
    """Wrapper for /ingest background processing — swallows exceptions."""
    try:
        async with session_factory() as session:
            await process_game(session, game_id, classifier)
    except Exception:
        logger.exception(
            "Failed to process game %s via /ingest (backfill will retry)",
            game_id,
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()

    # Database
    db_engine = create_db_engine(settings.async_database_url)
    session_factory = create_session_factory(db_engine)

    # ECO classifier (~604ms startup cost per Plan 04-03 measurement — fits readiness budget)
    classifier = ECOClassifier.from_bundled_data()

    # Pre-seed engine_ratings (Pitfall 2)
    engine_names = settings.parse_engine_names()
    try:
        await _preseed_engine_ratings(session_factory, engine_names)
    except Exception:
        logger.exception("Pre-seed engine_ratings failed; continuing anyway")

    # Backfill loop
    backfill_task = asyncio.create_task(
        backfill_loop(session_factory, classifier, settings),
        name="backfill_loop",
    )

    # Stash on app.state for endpoints
    app.state.settings = settings
    app.state.session_factory = session_factory
    app.state.classifier = classifier

    logger.info(
        "Analyzer ready (pre-seeded=%d engines, backfill_interval=%ds)",
        len(engine_names),
        settings.backfill_interval_s,
    )

    yield

    # Shutdown
    backfill_task.cancel()
    try:
        await backfill_task
    except asyncio.CancelledError:
        pass
    await db_engine.dispose()
    logger.info("Analyzer shutdown complete")


app = FastAPI(
    title="Chess Engine Arena - Analyzer",
    description="Computes Elo ratings and ECO classification for completed games",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health():
    """Liveness probe — returns 200 as long as the process is alive."""
    return {"status": "ok", "service": "analyzer"}


@app.get("/ready")
async def ready():
    """Readiness probe with backlog count."""
    session_factory = getattr(app.state, "session_factory", None)
    if session_factory is None:
        return JSONResponse(status_code=503, content={"status": "starting"})
    async with session_factory() as session:
        unprocessed = await session.scalar(
            select(func.count())
            .select_from(GameModel)
            .where(GameModel.processed_at.is_(None))
        )
        total_engines = await session.scalar(
            select(func.count()).select_from(EngineRatingModel)
        )
    return {
        "status": "ready",
        "unprocessed_games": int(unprocessed or 0),
        "rated_engines": int(total_engines or 0),
    }


@app.post("/ingest", status_code=202)
async def ingest(payload: dict):
    """Fire-and-forget ingest hook called by matchmaker after persist_game.

    Returns 202 Accepted immediately; actual processing happens in background.
    Per D-05, failures are logged but never retried here (backfill handles retries).
    """
    game_id = payload.get("game_id")
    if not game_id:
        return {"status": "skipped", "reason": "no game_id"}

    session_factory = app.state.session_factory
    classifier = app.state.classifier
    task = asyncio.create_task(_safe_process(game_id, session_factory, classifier))
    _ingest_tasks.add(task)
    task.add_done_callback(_ingest_tasks.discard)
    return {"status": "accepted", "game_id": game_id}
