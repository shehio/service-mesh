"""ECO opening classifier using Lichess chess-openings CC0 dataset.

Algorithm (RESEARCH.md Pattern 3):
  1. At service startup, read the 5 bundled TSV files from package resources.
  2. For each row, replay the opening's PGN and compute chess.polyglot.zobrist_hash
     of the resulting position.
  3. Build {zobrist_hash: eco_code} dict. Startup cost ~657ms on dev machine.
  4. At classification time, walk the game's moves forward and track the LAST
     position whose hash hits the dict. Last-match-wins handles transpositions
     and automatically returns the most-specific classification (hierarchical
     openings: C60 Ruy Lopez at move 3 refines to C65 Berlin at move 3+x).

Data source: https://github.com/lichess-org/chess-openings (CC0 Public Domain).
"""
from __future__ import annotations

import csv
import io
import logging
from importlib.resources import files
from typing import Optional

import chess
import chess.pgn
import chess.polyglot


logger = logging.getLogger(__name__)


class ECOClassifier:
    """Classifies games into ECO codes by walking moves and looking up Zobrist hashes.

    Per D-10, classify() returns None for unrecognized openings — that is a valid state.
    """

    def __init__(self, lookup: dict[int, str]):
        self._lookup = lookup  # zobrist_hash -> eco code

    @classmethod
    def from_bundled_data(cls) -> "ECOClassifier":
        """Load ECO data from package resources (services/analyzer/src/eco/data/*.tsv).

        Requires src/eco/data/__init__.py to exist (makes the directory a Python
        package so importlib.resources.files() can enumerate it — see Pitfall 7).
        """
        lookup: dict[int, str] = {}
        data_pkg = files("src.eco").joinpath("data")
        for letter in ("a", "b", "c", "d", "e"):
            tsv_resource = data_pkg.joinpath(f"{letter}.tsv")
            tsv_text = tsv_resource.read_text(encoding="utf-8")
            reader = csv.DictReader(io.StringIO(tsv_text), delimiter="\t")
            for row in reader:
                try:
                    pgn_text = row.get("pgn")
                    eco = row.get("eco")
                    if not pgn_text or not eco:
                        continue
                    game = chess.pgn.read_game(io.StringIO(pgn_text))
                    if game is None:
                        continue
                    board = game.board()
                    for move in game.mainline_moves():
                        board.push(move)
                    h = chess.polyglot.zobrist_hash(board)
                    # First-write wins on hash collision — alphabetical iteration
                    # (a.tsv before b.tsv) gives the broadest code first, which
                    # is fine since the classify() walk overwrites with more-specific
                    # codes as they are encountered.
                    lookup.setdefault(h, eco)
                except Exception as exc:
                    logger.warning("Skipped ECO entry %s: %s", row.get("eco"), exc)
        logger.info("ECO classifier loaded %d positions from bundled TSVs", len(lookup))
        return cls(lookup)

    def classify(self, pgn_text: Optional[str]) -> Optional[str]:
        """Return the ECO code of the longest matched opening prefix, or None.

        Per D-10: None is valid when the opening is not in the reference data
        or when the PGN is malformed/empty.
        """
        if not pgn_text:
            return None
        try:
            game = chess.pgn.read_game(io.StringIO(pgn_text))
        except Exception as exc:
            logger.warning("Failed to parse PGN for ECO classification: %s", exc)
            return None
        if game is None:
            return None

        board = game.board()
        last_match: Optional[str] = None
        try:
            for move in game.mainline_moves():
                board.push(move)
                h = chess.polyglot.zobrist_hash(board)
                if h in self._lookup:
                    last_match = self._lookup[h]
        except Exception as exc:
            logger.warning("Error walking PGN moves for ECO classification: %s", exc)
            return last_match  # return whatever we matched before the error
        return last_match
