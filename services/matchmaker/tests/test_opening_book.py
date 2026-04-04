"""Tests for Polyglot opening book reader.

Covers MATCH-04: opening book support for starting games from curated positions.
Uses mocking for chess.polyglot since real .bin files may not be present.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import chess
import pytest

from src.opening_book import OpeningBookReader


class MockEntry:
    """Mock for a Polyglot book entry returned by weighted_choice."""

    def __init__(self, move: chess.Move) -> None:
        self.move = move


class TestOpeningBookLoads:
    """Test that the reader opens without errors."""

    @patch("src.opening_book.chess.polyglot.open_reader")
    def test_opening_book_loads(self, mock_open_reader: MagicMock) -> None:
        """Verify reader opens a book file without error."""
        mock_reader = MagicMock()
        mock_open_reader.return_value = mock_reader

        book = OpeningBookReader("/path/to/book.bin")

        mock_open_reader.assert_called_once_with("/path/to/book.bin")
        assert book.reader is mock_reader

    @patch("src.opening_book.chess.polyglot.open_reader")
    def test_close(self, mock_open_reader: MagicMock) -> None:
        """Verify close() delegates to the reader."""
        mock_reader = MagicMock()
        mock_open_reader.return_value = mock_reader

        book = OpeningBookReader("/path/to/book.bin")
        book.close()

        mock_reader.close.assert_called_once()


class TestGetOpeningMoves:
    """Test opening move selection."""

    @patch("src.opening_book.random.randint", return_value=4)
    @patch("src.opening_book.chess.polyglot.open_reader")
    def test_get_opening_moves_returns_valid_moves(
        self, mock_open_reader: MagicMock, mock_randint: MagicMock
    ) -> None:
        """Returned moves are legal chess moves applied sequentially."""
        # Set up mock reader to return known opening moves: 1. e4 e5 2. Nf3 Nc6
        moves = [
            chess.Move.from_uci("e2e4"),
            chess.Move.from_uci("e7e5"),
            chess.Move.from_uci("g1f3"),
            chess.Move.from_uci("b8c6"),
        ]
        mock_reader = MagicMock()
        mock_reader.weighted_choice.side_effect = [MockEntry(m) for m in moves]
        mock_open_reader.return_value = mock_reader

        book = OpeningBookReader("/path/to/book.bin", min_depth=4, max_depth=8)
        result = book.get_opening_moves()

        assert len(result) == 4
        # Verify all are chess.Move instances
        for move in result:
            assert isinstance(move, chess.Move)

        # Verify the specific moves match
        assert result[0] == chess.Move.from_uci("e2e4")
        assert result[1] == chess.Move.from_uci("e7e5")
        assert result[2] == chess.Move.from_uci("g1f3")
        assert result[3] == chess.Move.from_uci("b8c6")

    @patch("src.opening_book.random.randint", return_value=6)
    @patch("src.opening_book.chess.polyglot.open_reader")
    def test_opening_moves_respect_depth(
        self, mock_open_reader: MagicMock, mock_randint: MagicMock
    ) -> None:
        """Move count respects target depth (min_depth to max_depth)."""
        # Return 6 moves then IndexError
        moves = [
            chess.Move.from_uci("e2e4"),
            chess.Move.from_uci("e7e5"),
            chess.Move.from_uci("g1f3"),
            chess.Move.from_uci("b8c6"),
            chess.Move.from_uci("f1b5"),
            chess.Move.from_uci("a7a6"),
        ]
        mock_reader = MagicMock()
        mock_reader.weighted_choice.side_effect = [MockEntry(m) for m in moves]
        mock_open_reader.return_value = mock_reader

        book = OpeningBookReader("/path/to/book.bin", min_depth=4, max_depth=8)
        result = book.get_opening_moves()

        # Should get exactly 6 moves (target_depth=6 via mock_randint)
        assert len(result) == 6

    @patch("src.opening_book.random.randint", return_value=8)
    @patch("src.opening_book.chess.polyglot.open_reader")
    def test_opening_moves_early_exit_on_no_book_moves(
        self, mock_open_reader: MagicMock, mock_randint: MagicMock
    ) -> None:
        """If book runs out of moves, return whatever was found."""
        # Only 2 moves available, then IndexError
        mock_reader = MagicMock()
        mock_reader.weighted_choice.side_effect = [
            MockEntry(chess.Move.from_uci("e2e4")),
            MockEntry(chess.Move.from_uci("e7e5")),
            IndexError("No entry for position"),
        ]
        mock_open_reader.return_value = mock_reader

        book = OpeningBookReader("/path/to/book.bin", min_depth=4, max_depth=8)
        result = book.get_opening_moves()

        # Should return 2 moves even though target was 8
        assert len(result) == 2

    @patch("src.opening_book.random.randint", return_value=4)
    @patch("src.opening_book.chess.polyglot.open_reader")
    def test_empty_book_returns_empty_list(
        self, mock_open_reader: MagicMock, mock_randint: MagicMock
    ) -> None:
        """An empty book (no entries at all) returns an empty list."""
        mock_reader = MagicMock()
        mock_reader.weighted_choice.side_effect = IndexError("No entry")
        mock_open_reader.return_value = mock_reader

        book = OpeningBookReader("/path/to/book.bin")
        result = book.get_opening_moves()

        assert result == []
