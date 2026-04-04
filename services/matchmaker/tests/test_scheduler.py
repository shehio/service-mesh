"""Tests for round-robin scheduler with color alternation.

Covers MATCH-02 (round-robin fairness) and MATCH-03 (color alternation).
"""

from __future__ import annotations

from collections import Counter

import pytest

from src.scheduler import RoundRobinScheduler


class TestRoundRobinFairness:
    """MATCH-02: Every engine plays every other engine equally."""

    def test_round_robin_fairness(self, engine_names: list[str]) -> None:
        """One full round covers all n*(n-1) pairings."""
        scheduler = RoundRobinScheduler(engine_names)
        n = len(engine_names)
        expected_round_size = n * (n - 1)  # 4*3 = 12

        pairings = []
        for _ in range(expected_round_size):
            pairings.append(scheduler.next_pairing())

        # All pairings consumed
        assert scheduler.pairings_remaining == 0

        # Each ordered pair appears exactly once
        pairing_counts = Counter(pairings)
        assert len(pairing_counts) == expected_round_size
        for count in pairing_counts.values():
            assert count == 1

    def test_every_pair_plays(self, engine_names: list[str]) -> None:
        """Every unordered pair {A, B} appears at least once in a round."""
        scheduler = RoundRobinScheduler(engine_names)
        n = len(engine_names)
        round_size = n * (n - 1)

        pairings = [scheduler.next_pairing() for _ in range(round_size)]

        # Collect unordered pairs
        unordered_pairs = {frozenset(p) for p in pairings}

        # For 4 engines: C(4,2) = 6 unordered pairs
        from itertools import combinations
        expected_pairs = {frozenset(pair) for pair in combinations(sorted(engine_names), 2)}

        assert unordered_pairs == expected_pairs


class TestColorAlternation:
    """MATCH-03: Each pairing plays equal white/black games."""

    def test_color_alternation(self, engine_names: list[str]) -> None:
        """For each unordered pair {A,B}, both (A,B) and (B,A) appear in a round."""
        scheduler = RoundRobinScheduler(engine_names)
        n = len(engine_names)
        round_size = n * (n - 1)

        pairings = [scheduler.next_pairing() for _ in range(round_size)]

        # For each unordered pair, check both orderings exist
        from itertools import combinations
        for a, b in combinations(sorted(engine_names), 2):
            assert (a, b) in pairings, f"Missing pairing ({a}, {b})"
            assert (b, a) in pairings, f"Missing pairing ({b}, {a})"


class TestRoundRegeneration:
    """Scheduler regenerates rounds when exhausted."""

    def test_regenerates_round(self, engine_names: list[str]) -> None:
        """After exhausting all pairings, next_pairing regenerates a new round."""
        scheduler = RoundRobinScheduler(engine_names)
        n = len(engine_names)
        round_size = n * (n - 1)

        # Exhaust first round
        for _ in range(round_size):
            scheduler.next_pairing()
        assert scheduler.pairings_remaining == 0

        # Next call should regenerate and return a valid pairing
        pairing = scheduler.next_pairing()
        assert pairing is not None
        assert len(pairing) == 2
        assert pairing[0] in engine_names
        assert pairing[1] in engine_names
        assert scheduler.pairings_remaining == round_size - 1

    def test_two_rounds_double_games(self, engine_names: list[str]) -> None:
        """After two full rounds, every ordered pair has been played twice."""
        scheduler = RoundRobinScheduler(engine_names)
        n = len(engine_names)
        round_size = n * (n - 1)

        for _ in range(round_size * 2):
            scheduler.next_pairing()

        # Each ordered pair played exactly twice
        for count in scheduler.history.values():
            assert count == 2


class TestHistoryTracking:
    """History tracking across rounds."""

    def test_history_tracking(self, engine_names: list[str]) -> None:
        """History dict counts games per ordered pair."""
        scheduler = RoundRobinScheduler(engine_names)
        n = len(engine_names)
        round_size = n * (n - 1)

        # Play one full round
        for _ in range(round_size):
            scheduler.next_pairing()

        # Each ordered pair played once
        assert len(scheduler.history) == round_size
        for count in scheduler.history.values():
            assert count == 1

        assert scheduler.total_games_played == round_size


class TestRoundSize:
    """Round size calculation."""

    def test_round_size(self, engine_names: list[str]) -> None:
        """round_size == n*(n-1) for n engines."""
        scheduler = RoundRobinScheduler(engine_names)
        n = len(engine_names)
        assert scheduler.round_size == n * (n - 1)

    def test_round_size_two_engines(self) -> None:
        """Two engines: round_size == 2."""
        scheduler = RoundRobinScheduler(["a", "b"])
        assert scheduler.round_size == 2

    def test_round_size_three_engines(self) -> None:
        """Three engines: round_size == 6."""
        scheduler = RoundRobinScheduler(["a", "b", "c"])
        assert scheduler.round_size == 6
