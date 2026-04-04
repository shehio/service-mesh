# Phase 4: Analytics & Ratings - Context

**Gathered:** 2026-04-04
**Status:** Ready for planning

<domain>
## Phase Boundary

Compute derived insights from recorded games: Elo ratings updated after every game, ECO opening classification filling the existing `games.opening_eco` column, and data made query-ready for Phase 5's API/dashboard. Input: `games` and `moves` tables populated by Phase 3. Output: `engine_ratings` table (new), filled `opening_eco` column, and a dedicated analyzer service consuming game events. No API endpoints for humans (that's Phase 5), no dashboard (Phase 5), no v2 analytics like blunder detection or rating history charts.

</domain>

<decisions>
## Implementation Decisions

### Service Architecture
- **D-01:** Analytics runs as a NEW dedicated service (`services/analyzer/`), not embedded in matchmaker. Own FastAPI app, own Helm chart, own namespace slot in `chess-services`. Rationale: analytics is a read-only consumer of completed games with a clean boundary; isolating it protects the matchmaker hot path from analytics bugs and allows independent scaling/observability. Accepts that this is the 4th Python service (engine-wrapper, matchmaker, analyzer, +future api) — the isolation is worth the ops overhead.
- **D-02:** The analyzer does NOT call engines or participate in game orchestration. It is strictly a derived-data service: reads completed games from PostgreSQL, computes Elo + ECO, writes results back to PostgreSQL, and lets the ES sync worker (or an analyzer-owned variant) mirror to Elasticsearch as needed.

### Compute Trigger
- **D-03:** Hybrid trigger model: HTTP push from matchmaker AND periodic backfill poll. Primary path is an event — matchmaker calls the analyzer's `/ingest` endpoint (fire-and-forget with short timeout) after each `persist_game()` completes. Backup path is a periodic backfill query (e.g., every 60s) that finds unprocessed games and handles anything the push missed due to analyzer downtime or transient failures.
- **D-04:** "Unprocessed" is tracked via a new `processed_at TIMESTAMPTZ NULL` column on the `games` table. When analyzer finishes processing a game, it sets `processed_at = now()`. Backfill query: `SELECT id FROM games WHERE processed_at IS NULL ORDER BY completed_at ASC`.
- **D-05:** Matchmaker does NOT retry the push on failure — backfill handles retries. This keeps matchmaker code simple and decouples matchmaker availability from analyzer availability. Matchmaker logs push failures at WARN level but does not block or alert.

### Elo Rating System
- **D-06:** Standard Elo (locked at roadmap time — Glicko-2 explicitly out of scope for fixed-strength engines). Configuration: **K=32, initial rating 1500**. Fast-convergence mode: engines visibly separate within ~30 games. User preference: see meaningful rating differentiation quickly during development, accepting higher per-game noise.
- **D-07:** Ratings stored in a new `engine_ratings` table with columns: `name VARCHAR(100) PK`, `rating INTEGER`, `games_played INTEGER`, `wins INTEGER`, `draws INTEGER`, `losses INTEGER`, `updated_at TIMESTAMPTZ`. One row per engine. When a new engine first appears in a game, analyzer inserts it with `rating=1500, games_played=0`. Full rating history (v2 / ANLYT-05) is NOT tracked — only current rating. Future phases can add `engine_rating_history` without touching this table.
- **D-08:** Rating update applied per-game: for each completed game, compute expected scores for both engines from current ratings, then apply `new_rating = old_rating + K * (actual - expected)` with the full game outcome (1, 0.5, 0). Both engines updated atomically in a single transaction with `processed_at` set.

### ECO Opening Classification
- **D-09:** `games.opening_eco` column already exists (VARCHAR(10), NULLABLE) from Phase 3 (D-05 in 03-CONTEXT.md). Analyzer fills this column per game. Source and algorithm for ECO classification deferred to research phase — this is an implementation detail that does not affect the interface (planner/researcher will pick a library or data file and document it).
- **D-10:** ECO is computed from the game's PGN (`games.pgn` column). Analyzer reads the PGN, matches the opening moves against an ECO reference, writes the resulting code (e.g., "C65", "A05"). If classification fails (unusual opening line, no match), `opening_eco` stays NULL — that is a valid state.

### Metrics Scope (Minimal)
- **D-11:** ANLYT-02 (per-move eval graph) is satisfied by raw query access to the existing `moves.eval_cp` column. Phase 4 does NOT compute derived per-move metrics (no avg_eval, no max_swing, no decisive_move, no critical_moments). Phase 5's API is responsible for shaping query responses for the eval graph.
- **D-12:** ANLYT-04 (threefold repetition "during and after" reporting) "during" is already satisfied by Phase 2's `AdjudicationEngine`. "After" reporting is satisfied by raw queries: `SELECT games WHERE termination = 'threefold_repetition'`. No new columns, no new tables, no derived repetition flags. If Phase 5 needs richer repetition analysis later, that's a Phase 5 extension — not Phase 4 scope.
- **D-13:** No schema additions beyond: (a) new `engine_ratings` table, (b) new `processed_at` column on `games`. Alembic migration is the single source of schema truth.

### Claude's Discretion
- ECO reference source (python-chess `eco_db` module vs bundled TSV vs external library) — planner/researcher picks based on python-chess ecosystem state
- Exact ECO matching algorithm (longest-prefix match, first-move match, full position key lookup)
- Analyzer service FastAPI endpoint names and shapes (`/ingest`, `/health`, `/status`) — follow matchmaker convention
- Backfill poll interval (default 60s, tunable via env var)
- How analyzer connects to PostgreSQL (own connection pool, reuses matchmaker config pattern)
- Whether analyzer has its own ES sync worker or relies on an external path — if ES needs the rating/ECO data at all in Phase 4, or if that's deferred until Phase 5 API needs it
- Analyzer Helm chart layout (reuses chess-common library chart)
- Dockerfile structure (copy matchmaker's multi-stage + tini + UID 1001 pattern)
- How to handle games that existed before the `processed_at` column was added (backfill migration sets `processed_at = NULL` so they get picked up by backfill)
- Logging format and levels for analyzer
- Test strategy: unit tests with duck-typed fixtures (matching matchmaker pattern from 03-02 summary)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project-level
- `.planning/REQUIREMENTS.md` — ANLYT-01 through ANLYT-04 acceptance criteria, Out of Scope (Glicko-2 explicitly excluded)
- `.planning/ROADMAP.md` — Phase 4 success criteria and dependencies
- `.planning/PROJECT.md` — Core value, validated vs active requirements

### Phase 3 context (data contract analyzer reads from)
- `.planning/phases/03-matchmaking-data-pipeline/03-CONTEXT.md` — D-04 (PG source of truth), D-05 (games/moves schema), D-09 (ES index mapping)
- `.planning/phases/03-matchmaking-data-pipeline/03-02-SUMMARY.md` — ORM model field names, persist_game() flow, ES sync worker pattern
- `.planning/phases/03-matchmaking-data-pipeline/03-03-SUMMARY.md` — Matchmaker service shape (FastAPI + lifespan + background tasks)
- `.planning/phases/03-matchmaking-data-pipeline/03-VERIFICATION.md` — Confirmed Phase 3 state, what's actually deployed

### Phase 3 code (existing schema and patterns to match)
- `services/matchmaker/src/db/models.py` — GameModel (with `opening_eco` column to fill) and MoveModel definitions
- `services/matchmaker/src/db/engine.py` — Async engine factory pattern (analyzer copies this)
- `services/matchmaker/src/persistence.py` — Where to add the push-to-analyzer call after `session.commit()`
- `services/matchmaker/src/main.py` — FastAPI lifespan pattern, background task spawning
- `services/matchmaker/alembic/env.py` — Async Alembic setup (analyzer reuses the same DB)
- `services/matchmaker/pyproject.toml` — Dependency list to mirror in analyzer
- `services/matchmaker/Dockerfile` — Multi-stage build + tini + UID 1001 pattern

### Deployment infrastructure
- `deploy/helm/chess-common/templates/_deployment.tpl` — Library chart (v0.2.0 with volume support)
- `deploy/helm/matchmaker/` — Reference Helm chart layout for the analyzer
- `skaffold.yaml` — Add analyzer as new build artifact and release

### Technology references (CLAUDE.md)
- `CLAUDE.md` §Python Runtime & Framework — Python 3.13, FastAPI 0.135, Pydantic 2.12
- `CLAUDE.md` §Chess Domain Libraries — python-chess 1.11.2 (check for `eco_db` / opening classification support)
- `CLAUDE.md` §Database Layer — SQLAlchemy 2.0 async, asyncpg, Alembic (analyzer reuses same setup)
- `CLAUDE.md` §elote 1.1.x — NOTE: listed in stack for Elo/Glicko-2, but K=32/start=1500 is simple enough to implement directly; researcher decides whether to pull elote or inline the ~15 lines of Elo math
- `CLAUDE.md` §Stack Patterns by Service — Analyzer row (FastAPI + gRPC/REST + PG+ES)

### Prior phase context (decisions carried forward)
- `.planning/phases/01-foundation-infrastructure/01-CONTEXT.md` — Namespace layout, resource sizing
- `.planning/phases/02-engine-wrapping-game-loop/02-CONTEXT.md` — Adjudication, termination strings (analyzer reads `games.termination`)

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `services/matchmaker/src/db/models.py` — GameModel has `opening_eco` column ready to fill; import these models directly into analyzer (same DB, same schema)
- `services/matchmaker/src/db/engine.py` — `create_db_engine()` and `create_session_factory()` — copy verbatim into analyzer
- `services/matchmaker/src/config.py` — `Settings` BaseSettings pattern with `async_database_url` property — copy and extend for analyzer-specific env vars
- `services/matchmaker/Dockerfile` — Multi-stage build with uv, tini, UID 1001 — template for analyzer Dockerfile
- `deploy/helm/chess-common/` — Library chart handles deployment, service, volumes — analyzer Helm chart imports it like matchmaker does

### Established Patterns
- **Async SQLAlchemy with expire_on_commit=False** (Phase 3 D-05 in 03-02-SUMMARY) — analyzer reuses
- **PG-first then enqueue downstream** (Phase 3 D-04) — analyzer follows: compute → write PG → optionally notify ES
- **Duck-typed test fixtures with SimpleNamespace** (Phase 3 03-02-SUMMARY) — avoids importing production models for unit tests
- **FastAPI lifespan for resource setup** (Phase 3 03-03-SUMMARY) — DB engine, background tasks spawned in lifespan
- **Multi-stage Docker builds with uv + tini + UID 1001** — all Python services follow
- **Alembic autogenerate from Base metadata** — analyzer adds a migration for `engine_ratings` table and `games.processed_at` column

### Integration Points
- **Matchmaker persistence layer** (`services/matchmaker/src/persistence.py`): needs one small addition — after `await session.commit()`, fire-and-forget HTTP POST to analyzer's `/ingest` endpoint. Must not block or fail the game persistence. Wrap in try/except + log-on-failure.
- **Alembic migrations**: analyzer either owns its own migration chain OR shares matchmaker's `alembic/versions/` directory. Simpler option: add analyzer's migration to the matchmaker alembic directory (same DB, same `Base.metadata` — they share a schema).
- **Helm dependencies**: analyzer chart depends on `chess-common` v0.2.0 (same as matchmaker)
- **Skaffold**: add analyzer as a new build artifact (`registry.localhost:5050/analyzer`) and Helm release in `chess-services` namespace
- **Engine ratings to ES**: if Phase 4 needs ratings in ES (for Phase 5 API to query fast), add an `engine-ratings` ES index with its own mapping. If not needed, defer to Phase 5 — minimal scope decision (D-11/D-12) argues for deferring.

</code_context>

<specifics>
## Specific Ideas

- **Fast Elo convergence during dev** (D-06): user wants to see engines differentiate quickly as the arena runs, accepting noisier ratings. This is explicitly a dev-experience choice, not a rigor choice.
- **Clean service boundary** (D-01): user chose new service over matchmaker worker despite the "lean services" precedent from Phase 3 (D-01 there). The reasoning is that analytics is read-only and derivation-only — fundamentally different concern from orchestration.
- **Hybrid trigger** (D-03): user explicitly valued robustness (backfill safety net) + low latency (event push) over simpler single-mechanism designs. Patterns after Stripe-style webhook + reconciliation polling.
- **Minimal scope for ANLYT-02/04** (D-11, D-12): user chose the smallest schema delta. Phase 5 will do the aggregation work at query time. Keeps Phase 4 focused and reversible.

</specifics>

<deferred>
## Deferred Ideas

- **Rating history / Elo charts** — ANLYT-05 in REQUIREMENTS.md v2. Phase 4 stores only current rating. Separate `engine_rating_history` table can be added in a later phase without touching `engine_ratings`.
- **Blunder/brilliancy detection** — ANLYT-06 in REQUIREMENTS.md v2. Requires post-game reference-engine analysis. Not Phase 4 scope.
- **SPRT / A/B testing** — ANLYT-07 in REQUIREMENTS.md v2. Not Phase 4 scope.
- **Derived per-move metrics** (avg_eval, max_swing, decisive_move) — rejected for Phase 4 (D-11). If Phase 5 dashboards need these, they can be computed at query time or added as a later enhancement.
- **Post-game position-level repetition scan** — rejected for Phase 4 (D-12). Only termination-based "ended in threefold" queries are supported.
- **Dynamic K-factor** (K decreases as games_played grows) — not Phase 4. Fixed K=32 for now. Future enhancement if rating noise becomes a problem.
- **ES index for engine_ratings** — possibly deferred. If Phase 5 needs it, add then. Minimal scope decision.

</deferred>

---

*Phase: 04-analytics-ratings*
*Context gathered: 2026-04-04*
