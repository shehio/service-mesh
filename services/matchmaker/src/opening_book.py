"""Polyglot opening book reader with configurable depth.

Reads Polyglot .bin format opening books using python-chess and selects
random opening lines via weighted_choice for game variety (D-10, MATCH-04).
"""

from __future__ import annotations

import logging
import random

import chess
import chess.polyglot

logger = logging.getLogger(__name__)


class OpeningBookReader:
    """Reads Polyglot .bin opening books and produces opening move sequences.

    Uses chess.polyglot.open_reader for book access and weighted_choice
    for probabilistic move selection (stronger moves are more likely).

    Args:
        book_path: Path to a Polyglot .bin opening book file.
        min_depth: Minimum number of half-moves to play from book.
        max_depth: Maximum number of half-moves to play from book.
    """

    def __init__(self, book_path: str, min_depth: int = 4, max_depth: int = 8) -> None:
        self.reader = chess.polyglot.open_reader(book_path)
        self.min_depth = min_depth
        self.max_depth = max_depth

    def get_opening_moves(self) -> list[chess.Move]:
        """Select a random opening line from the book using weighted_choice.

        Plays moves from the starting position up to a random depth between
        min_depth and max_depth. If the book runs out of moves before reaching
        min_depth, returns whatever moves were found.

        Returns:
            List of chess.Move objects representing the opening line.
        """
        board = chess.Board()
        moves: list[chess.Move] = []
        target_depth = random.randint(self.min_depth, self.max_depth)

        for _ in range(target_depth):
            try:
                entry = self.reader.weighted_choice(board)
                moves.append(entry.move)
                board.push(entry.move)
            except IndexError:
                break  # No book moves for this position

        if moves:
            logger.info("Opening book: selected %d moves", len(moves))

        return moves

    def close(self) -> None:
        """Close the book reader and release file handles."""
        self.reader.close()
