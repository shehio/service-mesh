"""Adjudication logic for all game-ending conditions.

Handles mandatory terminations (checkmate, stalemate, repetition, move rules,
insufficient material) and score-based adjudication (draw, resignation).

All eval_cp values passed to score adjudication are normalized to WHITE's
perspective: positive = white is better, negative = black is better.
"""

from __future__ import annotations

import chess

from .models import AdjudicationConfig, GameResult


class AdjudicationEngine:
    """Checks for all game-ending conditions after each move."""

    def __init__(self, config: AdjudicationConfig) -> None:
        self.config = config
        self._consecutive_draw_moves: int = 0
        self._consecutive_resign_moves: int = 0
        self._resign_side: str | None = None

    def check_board_rules(self, board: chess.Board) -> GameResult | None:
        """Check python-chess board state for mandatory terminations.

        Order matters: checkmate/stalemate first (definitive), then auto-draws,
        then insufficient material, then claimable draws.
        """
        move_count = board.fullmove_number

        # Checkmate -- definitive
        if board.is_checkmate():
            # board.turn is the side to move (the side that is mated)
            if board.turn == chess.BLACK:
                return GameResult(result="1-0", termination="checkmate", move_count=move_count)
            else:
                return GameResult(result="0-1", termination="checkmate", move_count=move_count)

        # Stalemate -- definitive
        if board.is_stalemate():
            return GameResult(result="1/2-1/2", termination="stalemate", move_count=move_count)

        # Fivefold repetition -- auto-draw (GAME-02)
        if board.is_fivefold_repetition():
            return GameResult(
                result="1/2-1/2", termination="fivefold_repetition", move_count=move_count
            )

        # Seventy-five move rule -- auto-draw (GAME-02)
        if board.is_seventyfive_moves():
            return GameResult(
                result="1/2-1/2", termination="seventy_five_move_rule", move_count=move_count
            )

        # Insufficient material
        if board.is_insufficient_material():
            return GameResult(
                result="1/2-1/2", termination="insufficient_material", move_count=move_count
            )

        # Threefold repetition -- claimable draw (claimed on behalf of engine)
        if board.can_claim_threefold_repetition():
            return GameResult(
                result="1/2-1/2", termination="threefold_repetition", move_count=move_count
            )

        # Fifty-move rule -- claimable draw (claimed on behalf of engine)
        if board.can_claim_fifty_moves():
            return GameResult(
                result="1/2-1/2", termination="fifty_move_rule", move_count=move_count
            )

        return None

    def check_score_adjudication(
        self,
        move_number: int,
        white_eval_cp: int | None,
        black_eval_cp: int | None,
    ) -> GameResult | None:
        """Score-based adjudication (per D-13, D-14).

        LOCKED CONVENTION: All eval_cp values are normalized to WHITE's
        perspective. Positive = white is winning, negative = black is winning.

        Both white_eval_cp and black_eval_cp represent the eval from white's
        and black's most recent moves respectively, BOTH already normalized to
        white's perspective.

        Args:
            move_number: Current full move number.
            white_eval_cp: White's last eval (white perspective). None if unavailable.
            black_eval_cp: Black's last eval (white perspective). None if unavailable.

        Returns:
            GameResult if adjudication triggered, None otherwise.
        """
        result = self._check_draw_adjudication(move_number, white_eval_cp, black_eval_cp)
        if result is not None:
            return result

        return self._check_resign_adjudication(move_number, white_eval_cp, black_eval_cp)

    def _check_draw_adjudication(
        self,
        move_number: int,
        white_eval_cp: int | None,
        black_eval_cp: int | None,
    ) -> GameResult | None:
        """Draw adjudication (D-13).

        Both engines must evaluate within +/- draw_score_threshold for
        draw_move_count consecutive move pairs after draw_min_move.
        """
        if not self.config.draw_enabled:
            return None

        if move_number < self.config.draw_min_move:
            return None

        threshold = self.config.draw_score_threshold

        if (
            white_eval_cp is not None
            and black_eval_cp is not None
            and -threshold <= white_eval_cp <= threshold
            and -threshold <= black_eval_cp <= threshold
        ):
            self._consecutive_draw_moves += 1
        else:
            self._consecutive_draw_moves = 0

        if self._consecutive_draw_moves >= self.config.draw_move_count:
            return GameResult(
                result="1/2-1/2",
                termination="draw_adjudication",
                move_count=move_number,
            )

        return None

    def _check_resign_adjudication(
        self,
        move_number: int,
        white_eval_cp: int | None,
        black_eval_cp: int | None,
    ) -> GameResult | None:
        """Resignation adjudication (D-14).

        If the latest white-perspective eval has been consistently extreme
        (below resign_threshold or above -resign_threshold) for
        resign_move_count consecutive move pairs, the losing side resigns.
        """
        if not self.config.resign_enabled:
            return None

        if move_number < self.config.resign_min_move:
            return None

        # Use the most recent eval available. Prefer black_eval_cp as it's
        # the most recent move in a completed pair, but fall back to white's.
        latest_eval = black_eval_cp if black_eval_cp is not None else white_eval_cp
        if latest_eval is None:
            self._consecutive_resign_moves = 0
            return None

        resign_threshold = self.config.resign_score_threshold  # negative, e.g. -500

        # White is losing: eval <= resign_threshold (e.g., <= -500)
        if latest_eval <= resign_threshold:
            if self._resign_side == "white":
                self._consecutive_resign_moves += 1
            else:
                self._resign_side = "white"
                self._consecutive_resign_moves = 1
        # Black is losing: eval >= abs(resign_threshold) (e.g., >= 500)
        elif latest_eval >= abs(resign_threshold):
            if self._resign_side == "black":
                self._consecutive_resign_moves += 1
            else:
                self._resign_side = "black"
                self._consecutive_resign_moves = 1
        else:
            self._consecutive_resign_moves = 0
            self._resign_side = None

        if self._consecutive_resign_moves >= self.config.resign_move_count:
            if self._resign_side == "white":
                return GameResult(
                    result="0-1",
                    termination="resign_adjudication",
                    move_count=move_number,
                )
            else:
                return GameResult(
                    result="1-0",
                    termination="resign_adjudication",
                    move_count=move_number,
                )

        return None

    def reset(self) -> None:
        """Reset all counters for a new game."""
        self._consecutive_draw_moves = 0
        self._consecutive_resign_moves = 0
        self._resign_side = None
