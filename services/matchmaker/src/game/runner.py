"""Game loop orchestrator.

GameRunner orchestrates complete chess games between two engine services via
HTTP calls, applying adjudication rules after each move. One game at a time
(per D-11). Uses python-chess for board management and move validation.

Adapted from game-manager with initial_moves support for opening book
integration (per D-10). Initial moves are applied to the board before the
game loop begins, and included in PGN output.

Eval normalization convention (LOCKED): Engine wrappers return eval_cp from
the moving side's perspective. GameRunner negates black's eval_cp so all
stored values are from white's perspective.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

import chess
import chess.pgn
import httpx

from .adjudication import AdjudicationEngine
from .models import (
    EngineEndpoint,
    GameConfig,
    GameResult,
    GameState,
    MoveRecord,
    TimeControl,
)

logger = logging.getLogger(__name__)


class GameRunner:
    """Orchestrates a full game between two engine endpoints."""

    def __init__(self, config: GameConfig, initial_moves: list[chess.Move] | None = None) -> None:
        self.config = config
        self.board = chess.Board()
        self.adjudicator = AdjudicationEngine(config.adjudication)
        self.client = httpx.AsyncClient(timeout=30.0)
        self.moves: list[MoveRecord] = []
        self.id = str(uuid.uuid4())

        # Apply opening book moves if provided (D-10)
        self.initial_moves: list[chess.Move] = initial_moves or []
        for move in self.initial_moves:
            self.board.push(move)

        # Track last evals for score adjudication (white perspective)
        self._last_white_eval: int | None = None
        self._last_black_eval: int | None = None

        # Mutable time control for classical mode clock tracking
        self._time_control = TimeControl(
            mode=config.time_control.mode,
            movetime=config.time_control.movetime,
            wtime=config.time_control.wtime,
            btime=config.time_control.btime,
            winc=config.time_control.winc,
            binc=config.time_control.binc,
        )

        # Phase 5 D-03: capture construction time for /live-games snapshot.
        # This is set once in __init__ and never mutated.
        self.started_at_iso = datetime.now(timezone.utc).isoformat()

    def snapshot(self) -> dict:
        """Return a synchronous, consistent snapshot of this game's live state.

        Called by LiveGameRegistry.snapshot() OUTSIDE its asyncio.Lock
        (RESEARCH.md Pitfall 8). Must not await anything. board.fen() and
        self.moves[-1] reads are atomic in CPython.
        """
        last_move = self.moves[-1] if self.moves else None
        return {
            "game_id": self.id,
            "white": self.config.white.name,
            "black": self.config.black.name,
            "fen": self.board.fen(),
            "last_move_uci": last_move.move_uci if last_move else None,
            "last_move_san": last_move.move_san if last_move else None,
            "move_number": self.board.fullmove_number,
            "last_eval_cp": last_move.eval_cp if last_move else None,
            "started_at": self.started_at_iso,
        }

    async def _request_move(
        self, engine: EngineEndpoint, board: chess.Board, time_control: TimeControl
    ) -> dict | None:
        """Request a move from an engine service via HTTP POST.

        Args:
            engine: The engine endpoint to call.
            board: Current board state.
            time_control: Time control params.

        Returns:
            Response JSON dict, or None on error.
        """
        if time_control.mode == "fixed":
            body = {
                "fen": board.fen(),
                "movetime": time_control.movetime,
            }
        else:
            # Classical time control
            body = {
                "fen": board.fen(),
                "wtime": time_control.wtime,
                "btime": time_control.btime,
                "winc": time_control.winc,
                "binc": time_control.binc,
            }

        url = f"{engine.url}/move"

        try:
            response = await self.client.post(url, json=body)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as exc:
            logger.error(
                "Engine %s returned HTTP %d: %s",
                engine.name,
                exc.response.status_code,
                exc.response.text,
            )
            return None
        except httpx.TimeoutException:
            logger.error("Engine %s timed out on move request", engine.name)
            return None
        except httpx.HTTPError as exc:
            logger.error("Engine %s HTTP error: %s", engine.name, exc)
            return None

    async def _play_move(self, engine: EngineEndpoint, color: str) -> MoveRecord | None:
        """Request and apply a single move from an engine.

        Args:
            engine: Engine endpoint to request from.
            color: "white" or "black".

        Returns:
            MoveRecord with normalized eval, or None on error/illegal move.
        """
        response = await self._request_move(engine, self.board, self._time_control)
        if response is None:
            return None

        bestmove = response.get("bestmove", "")
        if not bestmove:
            logger.error("Engine %s returned empty bestmove", engine.name)
            return None

        # Parse and validate the move
        try:
            move = chess.Move.from_uci(bestmove)
        except ValueError:
            logger.error(
                "Engine %s returned invalid UCI move: %s", engine.name, bestmove
            )
            return None

        if not self.board.is_legal(move):
            logger.error(
                "Engine %s returned illegal move: %s (FEN: %s)",
                engine.name,
                bestmove,
                self.board.fen(),
            )
            return None

        # Get SAN before pushing
        san = self.board.san(move)

        # Push the move (fullmove_number goes up after Black's move, so read it first)
        move_number = self.board.fullmove_number
        self.board.push(move)

        # Normalize eval_cp to white's perspective (LOCKED CONVENTION)
        # Engine returns eval from moving side's perspective.
        # If black moved, negate to get white's perspective.
        raw_eval_cp = response.get("eval_cp")
        if raw_eval_cp is not None and color == "black":
            eval_cp = -raw_eval_cp
        else:
            eval_cp = raw_eval_cp

        time_ms = response.get("time_ms", 0)

        # Update clock for classical time control
        if self._time_control.mode == "classical":
            if color == "white":
                self._time_control.wtime -= time_ms
                self._time_control.wtime += self._time_control.winc
            else:
                self._time_control.btime -= time_ms
                self._time_control.btime += self._time_control.binc

        move_record = MoveRecord(
            move_number=move_number,
            color=color,
            move_uci=bestmove,
            move_san=san,
            fen_after=self.board.fen(),
            eval_cp=eval_cp,
            depth=response.get("depth", 0),
            pv=response.get("pv", ""),
            nodes=response.get("nodes", 0),
            nps=response.get("nps", 0),
            time_ms=time_ms,
        )

        eval_display = f"{eval_cp / 100:+.2f}" if eval_cp is not None else "N/A"
        logger.info(
            "Move %d. %s by %s (eval: %s, depth: %d)",
            move_record.move_number,
            san,
            engine.name,
            eval_display,
            move_record.depth,
        )

        return move_record

    async def run(self) -> GameState:
        """Execute the main game loop.

        Returns:
            GameState with the completed game data including PGN.
        """
        started_at = datetime.now(timezone.utc).isoformat()
        logger.info(
            "Game %s started: %s (white) vs %s (black)",
            self.id,
            self.config.white.name,
            self.config.black.name,
        )

        result: GameResult | None = None

        try:
            while True:
                # Determine current engine
                if self.board.turn == chess.WHITE:
                    engine = self.config.white
                    color = "white"
                else:
                    engine = self.config.black
                    color = "black"

                # Request and play move
                move_record = await self._play_move(engine, color)

                if move_record is None:
                    # Illegal move or engine error -- terminate game
                    logger.warning(
                        "Game %s terminated: %s failed to produce a legal move",
                        self.id,
                        engine.name,
                    )
                    result = GameResult(
                        result="*",
                        termination="error",
                        move_count=self.board.fullmove_number,
                    )
                    break

                self.moves.append(move_record)

                # Check board rules (checkmate, stalemate, repetition, etc.)
                board_result = self.adjudicator.check_board_rules(self.board)
                if board_result is not None:
                    result = board_result
                    break

                # Check time forfeit for classical mode
                if self._time_control.mode == "classical":
                    if self._time_control.wtime <= 0:
                        result = GameResult(
                            result="0-1",
                            termination="time_forfeit",
                            move_count=self.board.fullmove_number,
                        )
                        break
                    if self._time_control.btime <= 0:
                        result = GameResult(
                            result="1-0",
                            termination="time_forfeit",
                            move_count=self.board.fullmove_number,
                        )
                        break

                # Track evals for score adjudication
                if color == "white":
                    self._last_white_eval = move_record.eval_cp
                else:
                    self._last_black_eval = move_record.eval_cp

                # Check score adjudication after each move pair (both sides moved)
                if color == "black":
                    score_result = self.adjudicator.check_score_adjudication(
                        self.board.fullmove_number,
                        self._last_white_eval,
                        self._last_black_eval,
                    )
                    if score_result is not None:
                        result = score_result
                        break

        finally:
            await self.client.aclose()

        completed_at = datetime.now(timezone.utc).isoformat()

        if result is None:
            # Should not happen, but handle gracefully
            result = GameResult(
                result="*", termination="error", move_count=self.board.fullmove_number
            )

        pgn = self._build_pgn(result)

        logger.info(
            "Game %s completed: %s (%s) - result: %s by %s in %d moves",
            self.id,
            self.config.white.name,
            self.config.black.name,
            result.result,
            result.termination,
            result.move_count,
        )

        return GameState(
            id=self.id,
            config=self.config,
            status="completed",
            result=result,
            moves=self.moves,
            pgn=pgn,
            started_at=started_at,
            completed_at=completed_at,
        )

    def _build_pgn(self, result: GameResult) -> str:
        """Build a valid PGN string with Seven Tag Roster.

        Uses python-chess pgn module for proper PGN formatting.
        Includes initial opening book moves before game moves so the
        full game is represented in the PGN.

        Args:
            result: The game result.

        Returns:
            PGN string with headers and move text.
        """
        game = chess.pgn.Game()

        # Set Seven Tag Roster headers
        game.headers["Event"] = "Chess Engine Arena"
        game.headers["Site"] = "Local K8s Cluster"
        game.headers["Date"] = datetime.now(timezone.utc).strftime("%Y.%m.%d")
        game.headers["Round"] = "-"
        game.headers["White"] = self.config.white.name
        game.headers["Black"] = self.config.black.name
        game.headers["Result"] = result.result
        game.headers["Termination"] = result.termination

        # Replay initial opening moves first
        node = game
        board = chess.Board()
        for move in self.initial_moves:
            node = node.add_variation(move)
            board.push(move)

        # Then replay all game moves
        for move_record in self.moves:
            move = chess.Move.from_uci(move_record.move_uci)
            node = node.add_variation(move)
            board.push(move)

        game.headers["Result"] = result.result

        return str(game)
