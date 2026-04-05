"""Unit tests for ECO classifier (ANLYT-03).

STUB — test bodies filled in by Plan 04-03.
"""
import pytest


pytestmark = pytest.mark.skip(reason="Wave 0 stub — implemented in Plan 04-03")


def test_load_bundled_data_builds_lookup():
    # Plan 04-03: from_bundled_data() returns classifier with >=3000 entries
    pass


def test_ruy_lopez_classified_as_c60_range():
    # Plan 04-03: classify("1. e4 e5 2. Nf3 Nc6 3. Bb5") in {"C60",...,"C99"}
    pass


def test_sicilian_najdorf():
    # Plan 04-03: classify Najdorf line returns "B90" or adjacent
    pass


def test_longest_prefix_wins():
    # Plan 04-03: 20-ply Ruy Lopez returns more specific code than 3-ply
    pass


def test_unknown_opening_returns_none_or_a00():
    # Plan 04-03: "1. a4 a5 2. h4 h5" does not raise
    pass


def test_malformed_pgn_returns_none():
    # Plan 04-03: classify("not a pgn") returns None, no exception
    pass
