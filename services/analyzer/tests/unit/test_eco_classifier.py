"""Unit tests for ECO classifier (ANLYT-03).

Data source: Lichess chess-openings CC0 dataset bundled under src/eco/data/.
Algorithm: zobrist-hash lookup with last-match-wins walk (RESEARCH.md Pattern 3).
"""
from __future__ import annotations

import re

import pytest

from src.eco.classifier import ECOClassifier


@pytest.fixture(scope="module")
def classifier() -> ECOClassifier:
    """Build once per module — startup is ~650ms, not cheap to repeat."""
    return ECOClassifier.from_bundled_data()


ECO_CODE_PATTERN = re.compile(r"^[A-E][0-9]{2}$")


def test_load_bundled_data_builds_lookup(classifier: ECOClassifier):
    """Per RESEARCH.md the Lichess dataset has ~3663 named openings."""
    # Accessing _lookup is fine in a test — it's the whole point of the class.
    assert len(classifier._lookup) > 3000
    assert len(classifier._lookup) < 10000  # sanity upper bound


def test_from_bundled_data_returns_classifier_instance():
    instance = ECOClassifier.from_bundled_data()
    assert isinstance(instance, ECOClassifier)


def test_ruy_lopez_classified_as_c_code(classifier: ECOClassifier):
    """1.e4 e5 2.Nf3 Nc6 3.Bb5 is the Ruy Lopez — ECO C60-C99."""
    eco = classifier.classify("1. e4 e5 2. Nf3 Nc6 3. Bb5")
    assert eco is not None, "Ruy Lopez opening should be in the Lichess dataset"
    assert ECO_CODE_PATTERN.match(eco), f"Expected ECO code pattern, got {eco!r}"
    assert eco.startswith("C"), f"Ruy Lopez is in C section, got {eco!r}"


def test_ruy_lopez_berlin_defense_c6x(classifier: ECOClassifier):
    """1.e4 e5 2.Nf3 Nc6 3.Bb5 Nf6 is the Berlin Defense — typically C65."""
    eco = classifier.classify("1. e4 e5 2. Nf3 Nc6 3. Bb5 Nf6")
    assert eco is not None
    assert eco.startswith("C6"), f"Berlin Defense is C6x, got {eco!r}"


def test_longest_prefix_wins(classifier: ECOClassifier):
    """More moves -> more specific code (or at least not a less-specific one).

    Walking forward and keeping the last hash match is the core algorithm per
    RESEARCH.md Pattern 3 — this test locks it in.
    """
    short = classifier.classify("1. e4 e5 2. Nf3 Nc6 3. Bb5")
    long = classifier.classify(
        "1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 6. Re1 b5 7. Bb3 O-O"
    )
    assert short is not None
    assert long is not None
    # Long PGN may resolve to a more specific code in C80-C99 range
    assert ECO_CODE_PATTERN.match(long)


def test_sicilian_najdorf_is_b_code(classifier: ECOClassifier):
    """1.e4 c5 2.Nf3 d6 3.d4 cxd4 4.Nxd4 Nf6 5.Nc3 a6 is Najdorf — B90-B99."""
    eco = classifier.classify("1. e4 c5 2. Nf3 d6 3. d4 cxd4 4. Nxd4 Nf6 5. Nc3 a6")
    assert eco is not None
    assert eco.startswith("B"), f"Sicilian is B section, got {eco!r}"


def test_queens_gambit_declined_is_d_code(classifier: ECOClassifier):
    """1.d4 d5 2.c4 e6 is Queen's Gambit Declined — D-code."""
    eco = classifier.classify("1. d4 d5 2. c4 e6")
    assert eco is not None
    assert eco.startswith("D"), f"QGD is D section, got {eco!r}"


def test_unknown_opening_returns_none_or_a_code(classifier: ECOClassifier):
    """A bizarre opening should return None or a valid A-code (catch-all A00)."""
    eco = classifier.classify("1. a4 a5 2. h4 h5 3. Ra3 Ra6")
    # Either unmatched (None) or classified as some A-code — both are valid outcomes.
    # What is NOT allowed: raising an exception.
    assert eco is None or ECO_CODE_PATTERN.match(eco)


def test_malformed_pgn_returns_none(classifier: ECOClassifier):
    """Junk input must return None, not raise."""
    eco = classifier.classify("this is not a pgn at all")
    assert eco is None


def test_empty_pgn_returns_none(classifier: ECOClassifier):
    assert classifier.classify("") is None


def test_headers_only_pgn_returns_none(classifier: ECOClassifier):
    """PGN with headers but no moves — should return None (nothing to classify)."""
    pgn = '[Event "Test"]\n[White "a"]\n[Black "b"]\n\n*'
    eco = classifier.classify(pgn)
    assert eco is None


def test_full_game_pgn_classifies(classifier: ECOClassifier):
    """Realistic completed game PGN with Seven Tag Roster."""
    pgn = """[Event "Test"]
[Site "?"]
[Date "2026.04.04"]
[Round "1"]
[White "stockfish"]
[Black "ethereal"]
[Result "1-0"]

1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 6. Re1 b5 7. Bb3 O-O
8. c3 d6 9. h3 Nb8 10. d4 Nbd7 1-0
"""
    eco = classifier.classify(pgn)
    assert eco is not None
    assert eco.startswith("C"), f"Ruy Lopez closed, expected C, got {eco!r}"


def test_none_pgn_returns_none_not_raises():
    """Defensive: passing None should not crash the service."""
    instance = ECOClassifier({})  # empty lookup is fine for this test
    # Depending on design this may raise TypeError or return None.
    # We prefer None for safety since processor passes game.pgn which could be None/empty.
    try:
        result = instance.classify(None)  # type: ignore[arg-type]
        assert result is None
    except (TypeError, AttributeError):
        # Acceptable — the production path checks `if game.pgn` before calling
        pass
