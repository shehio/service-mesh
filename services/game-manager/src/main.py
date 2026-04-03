"""FastAPI application for the game manager service.

Runs a background game loop that continuously plays games between configured
engine services using simple rotation pairing. Completed games are stored
in-memory and served via REST endpoints.
"""

from __future__ import annotations

import asyncio
import logging
import os
from collections import deque
from contextlib import asynccontextmanager
from itertools import combinations

from fastapi import FastAPI, HTTPException

from .game import GameRunner
from .models import (
    AdjudicationConfig,
    EngineEndpoint,
    GameConfig,
    GameState,
    GameSummary,
    TimeControl,
)

logger = logging.getLogger("game_manager")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

# ---------------------------------------------------------------------------
# Configuration from environment variables (per D-15)
# ---------------------------------------------------------------------------

ENGINE_LIST = os.environ.get("ENGINE_LIST", "")
DEFAULT_MOVETIME = int(os.environ.get("DEFAULT_MOVETIME", "1000"))
DRAW_SCORE_THRESHOLD = int(os.environ.get("DRAW_SCORE_THRESHOLD", "10"))
DRAW_MOVE_COUNT = int(os.environ.get("DRAW_MOVE_COUNT", "10"))
DRAW_MIN_MOVE = int(os.environ.get("DRAW_MIN_MOVE", "40"))
RESIGN_SCORE_THRESHOLD = int(os.environ.get("RESIGN_SCORE_THRESHOLD", "-500"))
RESIGN_MOVE_COUNT = int(os.environ.get("RESIGN_MOVE_COUNT", "5"))
RESIGN_MIN_MOVE = int(os.environ.get("RESIGN_MIN_MOVE", "40"))
MAX_GAME_HISTORY = int(os.environ.get("MAX_GAME_HISTORY", "50"))

# ---------------------------------------------------------------------------
# Global state
# ---------------------------------------------------------------------------

completed_games: deque[GameState] = deque(maxlen=MAX_GAME_HISTORY)
current_game: GameState | None = None
_background_task: asyncio.Task | None = None


def _parse_engine_list(raw: str) -> list[EngineEndpoint]:
    """Parse ENGINE_LIST env var into EngineEndpoint list.

    Format: "name1=url1,name2=url2,..."
    Example: "stockfish=http://stockfish:8000,ethereal=http://ethereal:8000"
    """
    engines: list[EngineEndpoint] = []
    if not raw.strip():
        return engines

    for entry in raw.split(","):
        entry = entry.strip()
        if "=" not in entry:
            logger.warning("Skipping malformed engine entry: %s", entry)
            continue
        name, url = entry.split("=", 1)
        engines.append(EngineEndpoint(name=name.strip(), url=url.strip()))

    return engines


def _build_adjudication_config() -> AdjudicationConfig:
    """Build AdjudicationConfig from environment variables."""
    return AdjudicationConfig(
        draw_score_threshold=DRAW_SCORE_THRESHOLD,
        draw_move_count=DRAW_MOVE_COUNT,
        draw_min_move=DRAW_MIN_MOVE,
        resign_score_threshold=RESIGN_SCORE_THRESHOLD,
        resign_move_count=RESIGN_MOVE_COUNT,
        resign_min_move=RESIGN_MIN_MOVE,
    )


def _generate_pairings(engines: list[EngineEndpoint]) -> list[tuple[EngineEndpoint, EngineEndpoint]]:
    """Generate all pairings with color alternation.

    For engines [A, B, C], produces:
    A(white) vs B(black), A(white) vs C(black), B(white) vs C(black),
    B(white) vs A(black), C(white) vs A(black), C(white) vs B(black).
    """
    pairings: list[tuple[EngineEndpoint, EngineEndpoint]] = []

    # First pass: natural order
    for white, black in combinations(engines, 2):
        pairings.append((white, black))

    # Second pass: reversed colors
    for black, white in combinations(engines, 2):
        pairings.append((white, black))

    return pairings


async def _game_loop(engines: list[EngineEndpoint]) -> None:
    """Background task that continuously plays games in rotation."""
    global current_game

    if len(engines) < 2:
        logger.warning(
            "Need at least 2 engines to play games. Got %d. Game loop idle.",
            len(engines),
        )
        return

    adjudication_config = _build_adjudication_config()
    time_control = TimeControl(mode="fixed", movetime=DEFAULT_MOVETIME)

    logger.info(
        "Game loop starting with %d engines: %s",
        len(engines),
        ", ".join(e.name for e in engines),
    )

    while True:
        pairings = _generate_pairings(engines)

        for white, black in pairings:
            config = GameConfig(
                white=white,
                black=black,
                time_control=time_control,
                adjudication=adjudication_config,
            )

            runner = GameRunner(config)
            current_game = GameState(
                id=runner.id,
                config=config,
                status="running",
            )

            try:
                game_state = await runner.run()
                completed_games.append(game_state)
                current_game = None

                # Log PGN to stdout (per D-12)
                logger.info("Completed game PGN:\n%s", game_state.pgn)

            except Exception:
                logger.exception(
                    "Game %s failed unexpectedly", runner.id
                )
                current_game = None

            # Small delay between games
            await asyncio.sleep(1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: start and stop the background game loop."""
    global _background_task

    engines = _parse_engine_list(ENGINE_LIST)
    logger.info("Parsed %d engines from ENGINE_LIST", len(engines))

    _background_task = asyncio.create_task(_game_loop(engines))

    yield

    # Shutdown
    if _background_task is not None:
        _background_task.cancel()
        try:
            await _background_task
        except asyncio.CancelledError:
            pass

    logger.info("Game loop stopped")


app = FastAPI(
    title="Chess Engine Arena - Game Manager",
    description="Orchestrates chess games between engine services",
    version="0.1.0",
    lifespan=lifespan,
)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {
        "status": "ok",
        "games_completed": len(completed_games),
        "current_game": current_game.id if current_game else None,
    }


@app.get("/games", response_model=list[GameSummary])
async def list_games(limit: int = 10):
    """List recent completed games.

    Returns summaries of the most recent games from in-memory history.
    """
    games = list(completed_games)
    # Most recent first
    games.reverse()
    games = games[:limit]

    return [
        GameSummary(
            id=g.id,
            white=g.config.white.name,
            black=g.config.black.name,
            result=g.result.result if g.result else "*",
            termination=g.result.termination if g.result else "",
            move_count=g.result.move_count if g.result else 0,
            started_at=g.started_at,
            completed_at=g.completed_at,
        )
        for g in games
    ]


@app.get("/games/{game_id}", response_model=GameState)
async def get_game(game_id: str):
    """Get full game state by ID."""
    # Check current game
    if current_game and current_game.id == game_id:
        return current_game

    # Search completed games
    for g in completed_games:
        if g.id == game_id:
            return g

    raise HTTPException(status_code=404, detail=f"Game {game_id} not found")


@app.get("/status")
async def game_status():
    """Get current game status."""
    if current_game is None:
        return {
            "status": "idle",
            "current_game": None,
            "games_completed": len(completed_games),
        }

    return {
        "status": "playing",
        "current_game": {
            "id": current_game.id,
            "white": current_game.config.white.name,
            "black": current_game.config.black.name,
            "move_count": len(current_game.moves),
            "fen": current_game.moves[-1].fen_after if current_game.moves else "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        },
        "games_completed": len(completed_games),
    }
