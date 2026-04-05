"""Regression tests proving Phase 3 behaviors still work after Phase 4 wiring.

ANLYT-02 and ANLYT-04 are satisfied by Phase 3's existing moves.eval_cp column
and games.termination field. Phase 4 must not break these.

STUB — test bodies filled in by Plan 04-04.
"""
import pytest


pytestmark = pytest.mark.skip(reason="Wave 0 stub — implemented in Plan 04-04")


def test_eval_cp_still_populated_after_persist_game():
    # ANLYT-02: raw moves.eval_cp remains populated (Phase 3 D-11 in Phase 4 CONTEXT)
    pass


def test_threefold_termination_still_set():
    # ANLYT-04: games.termination = 'threefold_repetition' still produced by adjudication
    pass


def test_persist_game_still_commits_without_analyzer():
    # Matchmaker works even when analyzer is unreachable (D-05)
    pass
