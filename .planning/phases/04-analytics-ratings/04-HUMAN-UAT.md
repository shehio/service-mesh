---
status: partial
phase: 04-analytics-ratings
source: [04-VERIFICATION.md]
started: 2026-04-05T07:50:00Z
updated: 2026-04-05T07:50:00Z
---

## Current Test

[awaiting human testing]

## Tests

### 1. Engine rating divergence after ~30 games
expected: Deploy to k3d, run arena for ~30 games, `SELECT name, rating, games_played FROM engine_ratings ORDER BY rating DESC` shows visible spread (strongest engine >1520, weakest <1480)
why_human: Requires live PostgreSQL and running engines; cannot verify rating convergence from unit tests alone
result: [pending]

### 2. ECO coverage on real engine games
expected: After ~20 games, `SELECT opening_eco, COUNT(*) FROM games WHERE opening_eco IS NOT NULL GROUP BY opening_eco` shows non-trivial distribution of ECO codes (multiple different codes, not all NULL)
why_human: Requires real PGN data from actual engine games to confirm classifier covers real diverse openings
result: [pending]

### 3. Threefold repetition end-to-end
expected: `SELECT COUNT(*) FROM games WHERE termination='threefold_repetition'` returns >0; analyzer sets `processed_at` on such games; `opening_eco` may be NULL (valid per D-10)
why_human: Requires a live arena game that actually reaches threefold repetition; cannot manufacture in unit tests
result: [pending]

### 4. Matchmaker push path active at runtime
expected: `kubectl logs deploy/matchmaker` shows `Analyzer push enabled: http://analyzer.chess-services.svc.cluster.local:8000` at startup
why_human: Requires deployed cluster; confirms the push path is active at runtime
result: [pending]

### 5. Analyzer /ready shows active processing
expected: `curl http://analyzer.chess-services.svc.cluster.local:8000/ready` returns `{status: ready, unprocessed_games: N, rated_engines: 5}` with `unprocessed_games` trending toward 0 during active play
why_human: Requires live cluster with actual traffic flowing
result: [pending]

## Summary

total: 5
passed: 0
issues: 0
pending: 5
skipped: 0
blocked: 0

## Gaps
