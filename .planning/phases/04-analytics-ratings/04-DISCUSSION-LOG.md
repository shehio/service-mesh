# Phase 4: Analytics & Ratings - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-04
**Phase:** 04-analytics-ratings
**Areas discussed:** Service shape, Compute trigger, Elo config, ANLYT-02/04 scope

---

## Service Shape

| Option | Description | Selected |
|--------|-------------|----------|
| New analytics service | Dedicated FastAPI service (services/analyzer/) with own Helm chart. Clean isolation, independent scaling, crash isolation from game flow, but 4th Python service. | ✓ |
| Worker in matchmaker | Background asyncio task inside matchmaker, same pattern as ESSyncWorker. Zero new services but couples concerns and matchmaker is already growing. | |
| CLI batch jobs | Python CLI scripts run as K8s CronJobs or manual make targets. Simplest code but higher latency and worse observability. | |

**User's choice:** New analytics service
**Notes:** Despite Phase 3's "lean services" precedent (matchmaker absorbed game-manager), the user chose isolation here because analytics is a read-only derivation concern that shouldn't share fate with the matchmaker hot path.

---

## Compute Trigger

| Option | Description | Selected |
|--------|-------------|----------|
| DB poll (outbox-style) | Analyzer polls PG for games WHERE processed_at IS NULL. Zero coupling, survives restarts, trivial replay. Seconds of latency, polling traffic. | |
| HTTP push from matchmaker | Matchmaker calls analyzer /ingest after persist_game(). Near-instant but couples matchmaker to analyzer availability. | |
| Hybrid: event + backfill | Matchmaker fires HTTP event on game completion; analyzer also runs periodic backfill query for missed games. Low latency + robustness at the cost of two mechanisms. | ✓ |

**User's choice:** Hybrid: event + backfill
**Notes:** Event push for low latency, backfill poll as safety net. Matches Stripe-style webhook + reconciliation pattern. Accepts the dual-mechanism complexity for robustness.

---

## Elo Config

| Option | Description | Selected |
|--------|-------------|----------|
| Fast convergence (K=32, start=1500) | Human-tournament defaults. Aggressive K moves ratings fast. Engines visibly separate within ~30 games but bootstrap period is noisy. | ✓ |
| Standard tournament (K=16, start=1500) | Mid-range Elo. Balances speed vs stability. ~60 games to converge, stable once settled. | |
| Engine-league style (K=10, start=2000) | CCRL/TCEC-style. Gentle K, stable ratings, professional feel. Takes ~100 games to reach final separation. | |

**User's choice:** Fast convergence (K=32, start=1500)
**Notes:** Dev-experience choice — user wants to see meaningful differentiation quickly as the arena runs, accepting higher per-game noise. Can be tuned down later if the arena runs for long periods.

---

## ANLYT-02 & ANLYT-04 Scope

| Option | Description | Selected |
|--------|-------------|----------|
| Minimal: enable queries | Phase 4 focuses on Elo + ECO only. ANLYT-02 satisfied by raw moves.eval_cp queries. ANLYT-04 "after" satisfied by termination column queries. No new columns, no new derived tables. | ✓ |
| Derived columns on games | Extend games table with avg_eval_cp, max_swing_cp, decisive_move_number, had_repetition, eco_category. Fast queries for Phase 5 but schema churn. | |
| Separate analytics tables | New game_analytics table + engine_ratings table. Clean separation but more joins in Phase 5. | |

**User's choice:** Minimal: enable queries
**Notes:** Smallest schema delta. Phase 5's API will do aggregation at query time rather than Phase 4 pre-computing it. Keeps Phase 4 focused and reversible. Implicit consequence: engine_ratings table still needed (unavoidable to satisfy ANLYT-01), and games.opening_eco filled in (existing column, no schema change).

## Claude's Discretion

- ECO reference source (python-chess eco_db vs bundled TSV vs external library) — researcher picks
- Exact ECO matching algorithm (longest-prefix vs first-move vs full position key)
- Analyzer service endpoint names and shapes — follow matchmaker conventions
- Backfill poll interval (default 60s, tunable via env var)
- Analyzer connection pooling, logging, Helm chart layout, Dockerfile structure
- Whether to use the `elote` library or inline Elo math directly
- Whether analyzer needs its own ES sync path in Phase 4 or defers ES visibility to Phase 5

## Deferred Ideas

- Rating history / Elo charts (ANLYT-05, v2)
- Blunder/brilliancy detection (ANLYT-06, v2)
- SPRT / A/B testing (ANLYT-07, v2)
- Derived per-move metrics (avg_eval, max_swing, decisive_move)
- Post-game position-level repetition scanning
- Dynamic K-factor (K decreases as games_played grows)
- ES index for engine_ratings (possibly deferred to Phase 5)
