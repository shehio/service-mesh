"""UCI engine lifecycle manager using python-chess.

Manages a persistent UCI engine process, providing async-safe methods for
move analysis, health checks, and engine identification. Uses
asyncio.run_in_executor to wrap blocking SimpleEngine calls so the FastAPI
event loop is never blocked.
"""

import asyncio
import json
import logging
import os

import chess
import chess.engine

from .models import MoveResponse

logger = logging.getLogger(__name__)


class EngineManager:
    """Manages a persistent UCI engine process via python-chess SimpleEngine.

    The engine process starts when start() is called and remains running
    until stop() is called. All analysis calls are dispatched to a thread
    pool executor to avoid blocking the async event loop.
    """

    def __init__(self, engine_path: str) -> None:
        self._engine_path = engine_path
        self._engine: chess.engine.SimpleEngine | None = None
        self._name: str = "unknown"
        self._version: str = "unknown"
        self._authors: str | None = None

    async def start(self) -> None:
        """Start the UCI engine process and perform the UCI handshake.

        Reads engine identification (name, author) from the UCI id output.
        Configures UCI options from the ENGINE_OPTIONS environment variable
        if present (JSON string, e.g. {"Threads": "1", "Hash": "64"}).
        """
        loop = asyncio.get_event_loop()
        self._engine = await loop.run_in_executor(
            None, chess.engine.SimpleEngine.popen_uci, self._engine_path
        )

        # Extract engine identification from UCI handshake
        engine_id = self._engine.id
        full_name = engine_id.get("name", "unknown")
        self._authors = engine_id.get("author")

        # Attempt to split name and version (e.g. "Stockfish 18" -> name="Stockfish", version="18")
        parts = full_name.rsplit(" ", 1)
        if len(parts) == 2 and any(c.isdigit() for c in parts[1]):
            self._name = parts[0]
            self._version = parts[1]
        else:
            self._name = full_name
            self._version = "unknown"

        # Configure UCI options from environment variable
        options_json = os.environ.get("ENGINE_OPTIONS")
        if options_json:
            try:
                options = json.loads(options_json)
                await loop.run_in_executor(
                    None, self._engine.configure, options
                )
                logger.info("Configured UCI options: %s", options)
            except (json.JSONDecodeError, chess.engine.EngineError) as exc:
                logger.warning("Failed to configure UCI options: %s", exc)

        logger.info(
            "Engine started: %s %s (author: %s)",
            self._name,
            self._version,
            self._authors or "unknown",
        )

    async def stop(self) -> None:
        """Stop the UCI engine process gracefully.

        Sends the 'quit' command to the engine. Catches EngineTerminatedError
        if the engine has already exited.
        """
        if self._engine is not None:
            try:
                self._engine.quit()
                logger.info("Engine stopped: %s", self._name)
            except chess.engine.EngineTerminatedError:
                logger.warning("Engine was already terminated: %s", self._name)
            finally:
                self._engine = None

    async def is_ready(self) -> bool:
        """Check if the engine is alive and responsive.

        Sends the UCI 'isready' command via ping() with a 5-second timeout.
        Returns True if the engine responds with 'readyok', False otherwise.
        """
        if self._engine is None:
            return False
        try:
            loop = asyncio.get_event_loop()
            await asyncio.wait_for(
                loop.run_in_executor(None, self._engine.ping),
                timeout=5.0,
            )
            return True
        except (
            asyncio.TimeoutError,
            chess.engine.EngineTerminatedError,
            chess.engine.EngineError,
        ):
            return False

    async def get_move(
        self, fen: str, time_limit: chess.engine.Limit
    ) -> MoveResponse:
        """Analyze a position and return the best move with evaluation data.

        Uses asyncio.run_in_executor to run the blocking SimpleEngine.analyse()
        call in a thread pool, keeping the FastAPI event loop responsive to
        concurrent requests (e.g. /health checks) during analysis.

        If the engine has terminated, attempts a restart before raising.

        Args:
            fen: FEN string representing the board position.
            time_limit: chess.engine.Limit with time control parameters.

        Returns:
            MoveResponse with bestmove, evaluation, depth, PV, and timing data.

        Raises:
            chess.engine.EngineTerminatedError: If engine cannot be restarted.
            ValueError: If the FEN is invalid.
        """
        board = chess.Board(fen)
        loop = asyncio.get_event_loop()

        try:
            result = await loop.run_in_executor(
                None,
                lambda: self._engine.analyse(
                    board, time_limit, info=chess.engine.INFO_ALL
                ),
            )
        except chess.engine.EngineTerminatedError:
            logger.error("Engine terminated during analysis, attempting restart")
            await self.start()
            result = await loop.run_in_executor(
                None,
                lambda: self._engine.analyse(
                    board, time_limit, info=chess.engine.INFO_ALL
                ),
            )

        # Extract best move from PV (principal variation)
        # analyse() returns an InfoDict (dict-like), not a PlayResult.
        # The best move is the first move in the PV line.
        pv_moves = result.get("pv", [])
        if not pv_moves:
            raise RuntimeError("Engine returned no move for position: " + fen)
        move = pv_moves[0]
        bestmove = move.uci()

        # Extract evaluation in centipawns (from white's perspective)
        score = result.get("score")
        eval_cp: int | None = None
        if score is not None:
            cp = score.white().score(mate_score=10000)
            eval_cp = cp

        # Extract search info
        depth = result.get("depth", 0)
        pv = " ".join(m.uci() for m in pv_moves)
        nodes = result.get("nodes", 0)
        nps = result.get("nps", 0)
        time_s = result.get("time", 0)
        time_ms = int(time_s * 1000) if isinstance(time_s, float) else int(time_s * 1000)

        return MoveResponse(
            bestmove=bestmove,
            eval_cp=eval_cp,
            depth=depth,
            pv=pv,
            nodes=nodes,
            nps=nps,
            time_ms=time_ms,
        )

    @property
    def name(self) -> str:
        """Engine name from UCI identification."""
        return self._name

    @property
    def version(self) -> str:
        """Engine version from UCI identification."""
        return self._version

    @property
    def authors(self) -> str | None:
        """Engine author(s) from UCI identification."""
        return self._authors
