"""Round-robin scheduler with color alternation and pairing history.

Generates fair pairings where every engine plays every other engine
with equal games as white and black (D-04, MATCH-02, MATCH-03).
"""

from __future__ import annotations

from itertools import combinations


class RoundRobinScheduler:
    """Generates round-robin pairings with color alternation.

    For N engines, each round contains N*(N-1) games: every pair plays
    once with each color assignment. When a round is exhausted, a new
    round is generated automatically.

    History tracks total games per ordered pair (white, black) across
    all rounds for fairness verification.
    """

    def __init__(self, engine_names: list[str]) -> None:
        self.engine_names = sorted(engine_names)
        # Track games played per ordered pair (white, black)
        self.history: dict[tuple[str, str], int] = {}
        self._queue: list[tuple[str, str]] = []
        self._generate_full_round()

    def _generate_full_round(self) -> None:
        """Generate one full round: each pair plays once as white, once as black."""
        self._queue = []
        for a, b in combinations(self.engine_names, 2):
            self._queue.append((a, b))  # a=white, b=black
            self._queue.append((b, a))  # b=white, a=black

    def next_pairing(self) -> tuple[str, str]:
        """Return next (white, black) pairing. Regenerates round when exhausted.

        Returns:
            Tuple of (white_name, black_name).
        """
        if not self._queue:
            self._generate_full_round()
        pairing = self._queue.pop(0)
        self.history[pairing] = self.history.get(pairing, 0) + 1
        return pairing

    @property
    def pairings_remaining(self) -> int:
        """Number of pairings left in current round."""
        return len(self._queue)

    @property
    def total_games_played(self) -> int:
        """Total games played across all rounds."""
        return sum(self.history.values())

    @property
    def round_size(self) -> int:
        """Number of games in one full round (n*(n-1) for n engines)."""
        n = len(self.engine_names)
        return n * (n - 1)
