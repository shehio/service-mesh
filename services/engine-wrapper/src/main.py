"""FastAPI application for the UCI engine wrapper service.

Exposes REST endpoints for chess engine move requests, health checks,
and engine identification. Uses a persistent UCI engine process managed
by EngineManager with async-safe analysis calls.

Environment variables:
    ENGINE_PATH: Path to the UCI engine binary (default: /usr/local/bin/stockfish)
    ENGINE_NAME: Human-readable engine name for identification (default: unknown)
    ENGINE_OPTIONS: JSON string of UCI options (e.g. {"Threads": "1", "Hash": "64"})
"""

import logging
import os
from contextlib import asynccontextmanager

import chess
import chess.engine
from fastapi import FastAPI, HTTPException

from .engine import EngineManager
from .models import (
    HealthResponse,
    InfoResponse,
    MoveRequest,
    MoveResponse,
)

logger = logging.getLogger(__name__)

ENGINE_PATH = os.environ.get("ENGINE_PATH", "/usr/local/bin/stockfish")
ENGINE_NAME = os.environ.get("ENGINE_NAME", "unknown")

engine_manager = EngineManager(ENGINE_PATH)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage engine lifecycle: start on startup, stop on shutdown."""
    logger.info("Starting engine: %s (path: %s)", ENGINE_NAME, ENGINE_PATH)
    await engine_manager.start()
    yield
    logger.info("Stopping engine: %s", ENGINE_NAME)
    await engine_manager.stop()


app = FastAPI(
    title="Chess Engine Wrapper",
    description="UCI engine wrapper service for Chess Engine Arena",
    version="0.1.0",
    lifespan=lifespan,
)


@app.post("/move", response_model=MoveResponse)
async def post_move(request: MoveRequest) -> MoveResponse:
    """Request the engine's best move for a given position.

    Accepts a FEN string and time control parameters. Returns the best move
    along with full evaluation data (centipawn score, depth, PV line, etc.).

    Time control: either `movetime` (fixed time per move in ms) or
    `wtime`/`btime` (clock-based with optional increments).
    """
    # Validate FEN
    try:
        chess.Board(request.fen)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid FEN: {exc}") from exc

    # Build time limit from request parameters
    if request.movetime is not None:
        limit = chess.engine.Limit(time=request.movetime / 1000.0)
    else:
        limit = chess.engine.Limit(
            white_clock=request.wtime / 1000.0 if request.wtime else 0,
            black_clock=request.btime / 1000.0 if request.btime else 0,
            white_inc=request.winc / 1000.0 if request.winc else 0,
            black_inc=request.binc / 1000.0 if request.binc else 0,
        )

    try:
        result = await engine_manager.get_move(request.fen, limit)
        return result
    except Exception as exc:
        logger.error("Engine error during /move: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/health", response_model=HealthResponse)
async def get_health() -> HealthResponse:
    """Check engine health by sending UCI 'isready' command.

    Returns status 'ok' if the engine responds within 5 seconds,
    'degraded' otherwise.
    """
    ready = await engine_manager.is_ready()
    return HealthResponse(
        status="ok" if ready else "degraded",
        engine=ENGINE_NAME,
        ready=ready,
    )


@app.get("/info", response_model=InfoResponse)
async def get_info() -> InfoResponse:
    """Return engine identification from UCI handshake.

    Provides the engine name, version, and author(s) as reported
    during the UCI protocol initialization.
    """
    return InfoResponse(
        name=engine_manager.name,
        version=engine_manager.version,
        authors=engine_manager.authors,
    )
