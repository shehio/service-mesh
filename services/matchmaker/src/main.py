"""FastAPI application for the matchmaker service.

Replaces game-manager (per D-01). Runs concurrent games via asyncio tasks,
persists to PostgreSQL, syncs to Elasticsearch. Continuous matchmaking with
round-robin pairing and color alternation.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from .analyzer_client import AnalyzerClient
from .config import Settings
from .db import create_db_engine, create_session_factory
from .db.session import set_session_factory
from .engine_pool import EngineEntry, EnginePool
from .es import ESSyncWorker, create_es_client, es_backfill_loop, GAMES_INDEX_MAPPING
from .live_registry import LiveGameRegistry
from .game import (
    AdjudicationConfig,
    EngineEndpoint,
    GameConfig,
    GameRunner,
    GameState,
    TimeControl,
)
from .opening_book import OpeningBookReader
from .persistence import persist_game
from .scheduler import RoundRobinScheduler

logger = logging.getLogger("matchmaker")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def _parse_engine_list(raw: str) -> list[EngineEntry]:
    """Parse ENGINE_LIST env var into EngineEntry list.

    Format: "name1=url1,name2=url2,..."
    Example: "stockfish=http://stockfish:8000,ethereal=http://ethereal:8000"
    """
    engines: list[EngineEntry] = []
    if not raw.strip():
        return engines
    for entry in raw.split(","):
        entry = entry.strip()
        if "=" not in entry:
            continue
        name, url = entry.split("=", 1)
        engines.append(EngineEntry(name=name.strip(), url=url.strip()))
    return engines


def _build_adjudication_config(settings: Settings) -> AdjudicationConfig:
    """Build AdjudicationConfig from Settings."""
    return AdjudicationConfig(
        draw_score_threshold=settings.draw_score_threshold,
        draw_move_count=settings.draw_move_count,
        draw_min_move=settings.draw_min_move,
        resign_score_threshold=settings.resign_score_threshold,
        resign_move_count=settings.resign_move_count,
        resign_min_move=settings.resign_min_move,
    )


async def _run_game(
    pool: EnginePool,
    white_name: str,
    black_name: str,
    settings: Settings,
    adjudication: AdjudicationConfig,
    session_factory,
    es_worker: ESSyncWorker | None,
    book: OpeningBookReader | None,
    analyzer_client: "AnalyzerClient | None" = None,
    live_registry: "LiveGameRegistry | None" = None,
) -> None:
    """Run a single game, persist result, release engines.

    Phase 5 D-03: if live_registry is provided, the runner is registered
    before it starts and deregistered in the finally block -- the
    /live-games endpoint reads registry.snapshot() to surface in-flight
    games to the dashboard.
    """
    pair = await pool.acquire_pair(white_name, black_name)
    if pair is None:
        return  # engines busy, skip

    white_entry, black_entry = pair
    runner: GameRunner | None = None
    try:
        config = GameConfig(
            white=EngineEndpoint(name=white_entry.name, url=white_entry.url),
            black=EngineEndpoint(name=black_entry.name, url=black_entry.url),
            time_control=TimeControl(mode="fixed", movetime=settings.default_movetime),
            adjudication=adjudication,
        )

        initial_moves = book.get_opening_moves() if book else None
        runner = GameRunner(config, initial_moves=initial_moves)

        if live_registry is not None:
            await live_registry.add(runner)

        game_state = await runner.run()

        # Persist to PG + enqueue ES sync (per D-06, D-04) + push to analyzer (Phase 4 D-03)
        async with session_factory() as session:
            await persist_game(session, game_state, es_worker, analyzer_client=analyzer_client)

        logger.info(
            "Game %s completed: %s vs %s -> %s",
            game_state.id,
            white_name,
            black_name,
            game_state.result.result if game_state.result else "*",
        )

    except Exception:
        logger.exception("Game between %s and %s failed", white_name, black_name)
    finally:
        if runner is not None and live_registry is not None:
            await live_registry.remove(runner.id)
        await pool.release(white_entry.name, black_entry.name)


async def _matchmaking_loop(
    pool: EnginePool,
    scheduler: RoundRobinScheduler,
    settings: Settings,
    adjudication: AdjudicationConfig,
    session_factory,
    es_worker: ESSyncWorker | None,
    book: OpeningBookReader | None,
    analyzer_client: "AnalyzerClient | None" = None,
    live_registry: "LiveGameRegistry | None" = None,
) -> None:
    """Continuous matchmaking loop (per D-02 -- concurrent games)."""
    logger.info("Matchmaking loop started with %d engines", pool.size)

    while True:
        # Schedule concurrent games: floor(free_engines / 2) pairs.
        # Calculate max_games upfront to avoid infinite-loop from tasks
        # that haven't yet acquired engines (create_task is lazy).
        free = await pool.free_count()
        max_games = free // 2

        tasks: list[asyncio.Task] = []
        batch: set[str] = set()
        for _ in range(max_games):
            pairing = scheduler.next_pairing(busy=batch)
            if pairing is None:
                break
            white_name, black_name = pairing
            batch.update(pairing)

            task = asyncio.create_task(
                _run_game(
                    pool,
                    white_name,
                    black_name,
                    settings,
                    adjudication,
                    session_factory,
                    es_worker,
                    book,
                    analyzer_client,
                    live_registry,
                )
            )
            tasks.append(task)

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

        await asyncio.sleep(settings.game_delay_seconds)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: wire all components and start background tasks."""
    settings = Settings()
    engines = _parse_engine_list(settings.engine_list)

    if len(engines) < 2:
        logger.warning("Need at least 2 engines. Got %d. Matchmaker idle.", len(engines))
        yield
        return

    # Database
    db_engine = create_db_engine(settings.async_database_url)
    session_factory = create_session_factory(db_engine)
    set_session_factory(session_factory)

    # Analyzer client (Phase 4) — optional, disabled if analyzer_url is empty
    analyzer_client: AnalyzerClient | None = None
    if settings.analyzer_url.strip():
        analyzer_client = AnalyzerClient(settings.analyzer_url)
        logger.info("Analyzer push enabled: %s", settings.analyzer_url)

    # Elasticsearch
    es_client = create_es_client(settings.elasticsearch_url)
    es_worker = ESSyncWorker(es_client, settings.es_index_name)
    # Create index with mapping (ignore 400 = already exists, per Pitfall 4)
    try:
        await es_client.indices.create(
            index=settings.es_index_name, mappings=GAMES_INDEX_MAPPING, ignore=[400]
        )
    except Exception as exc:
        logger.warning("Failed to create ES index: %s", exc)

    # Opening book
    book = None
    if settings.opening_book_path:
        try:
            book = OpeningBookReader(
                settings.opening_book_path,
                min_depth=settings.opening_book_min_depth,
                max_depth=settings.opening_book_max_depth,
            )
            logger.info("Opening book loaded from %s", settings.opening_book_path)
        except Exception as exc:
            logger.warning("Failed to load opening book: %s", exc)

    # Engine pool and scheduler
    pool = EnginePool(engines)
    scheduler = RoundRobinScheduler(pool.engine_names)
    adjudication = _build_adjudication_config(settings)

    # Phase 5 D-03: live game registry for /live-games endpoint.
    # Populated by _run_game before runner.run() and drained in finally.
    live_registry = LiveGameRegistry()

    # Start background tasks
    es_task = asyncio.create_task(es_worker.run())
    es_backfill_task = asyncio.create_task(
        es_backfill_loop(session_factory, es_client, es_worker, settings)
    )
    match_task = asyncio.create_task(
        _matchmaking_loop(
            pool,
            scheduler,
            settings,
            adjudication,
            session_factory,
            es_worker,
            book,
            analyzer_client,
            live_registry,
        )
    )

    # Store references on app.state for endpoints
    app.state.pool = pool
    app.state.scheduler = scheduler
    app.state.settings = settings
    app.state.live_registry = live_registry

    yield

    # Shutdown
    match_task.cancel()
    es_worker.stop()
    es_task.cancel()
    es_backfill_task.cancel()
    if analyzer_client is not None:
        await analyzer_client.close()
    if book:
        book.close()
    await es_client.close()
    await db_engine.dispose()
    logger.info("Matchmaker shutdown complete")


app = FastAPI(
    title="Chess Engine Arena - Matchmaker",
    description="Continuous matchmaking with game persistence and analytics",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "ok", "service": "matchmaker"}


@app.get("/status")
async def status():
    """Matchmaker status endpoint with engine pool and scheduler info."""
    pool = getattr(app.state, "pool", None)
    scheduler = getattr(app.state, "scheduler", None)
    return {
        "status": "running" if pool else "idle",
        "engines": pool.size if pool else 0,
        "free_engines": await pool.free_count() if pool else 0,
        "total_games": scheduler.total_games_played if scheduler else 0,
        "round_size": scheduler.round_size if scheduler else 0,
        "pairings_remaining": scheduler.pairings_remaining if scheduler else 0,
    }


@app.get("/live-games")
async def live_games():
    """Return a snapshot of all currently active games (Phase 5 D-03).

    Reads from the in-memory LiveGameRegistry populated by _run_game.
    Returns an empty list if the registry isn't wired (no active pool).
    """
    registry = getattr(app.state, "live_registry", None)
    if registry is None:
        return []
    return await registry.snapshot()
