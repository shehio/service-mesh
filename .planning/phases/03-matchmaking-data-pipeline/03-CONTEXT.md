# Phase 3: Matchmaking & Data Pipeline - Context

**Gathered:** 2026-04-04
**Status:** Ready for planning

<domain>
## Phase Boundary

Continuous automated matchmaking with round-robin pairing, color alternation, opening book support (Polyglot .bin), and Syzygy 5-piece endgame tablebases. Every completed game is persisted to PostgreSQL (games + moves tables) and asynchronously synced to Elasticsearch for analytics. The matchmaker replaces the game-manager's simple rotation loop with a proper engine pool, concurrency, and scheduling system. No analytics processing (Phase 4) or API/dashboard (Phase 5) — just matchmaking, recording, and indexing.

</domain>

<decisions>
## Implementation Decisions

### Matchmaker Architecture
- **D-01:** Matchmaker is a new service that orchestrates everything. Game-manager's game loop logic (GameRunner, AdjudicationEngine) becomes an internal library/module imported by the matchmaker. No separate game-manager pod in Phase 3 — matchmaker subsumes it.
- **D-02:** Multiple concurrent games via asyncio tasks. Each engine pod handles one game at a time, but different engine pairs play simultaneously. Number of concurrent games = floor(available_engines / 2).
- **D-03:** Engine pool with busy/free tracking. Matchmaker maintains a registry of engine endpoints with their current state (free/busy). Only free engines are paired. When a game finishes, both engines return to the pool.
- **D-04:** Round-robin pairing (MATCH-02): every engine plays every other engine equally. Color alternation (MATCH-03): each pairing plays equal white/black games. Matchmaker tracks pairing history to ensure fairness.

### Database Schema & Persistence
- **D-05:** Normalized schema: `games` table (id UUID PK, white VARCHAR, black VARCHAR, result VARCHAR, termination VARCHAR, pgn TEXT, move_count INT, opening_eco VARCHAR, time_control JSONB, started_at TIMESTAMPTZ, completed_at TIMESTAMPTZ) + `moves` table (id SERIAL PK, game_id UUID FK, move_number INT, color VARCHAR, move_uci VARCHAR, move_san VARCHAR, fen_after TEXT, eval_cp INT, depth INT, pv TEXT, nodes BIGINT, nps BIGINT, time_ms INT).
- **D-06:** Persist on game completion — batch insert game row + all move rows in a single transaction. In-progress game state stays in memory. Lost games on crash are acceptable for v1.
- **D-07:** Matchmaker connects to PostgreSQL directly using SQLAlchemy async + asyncpg. No separate game-recorder service. Alembic for migrations.

### Elasticsearch Sync
- **D-08:** Background async worker within the matchmaker process. After writing a game to PG, enqueue an async task to index it in ES. In-memory queue with retry on ES failure.
- **D-09:** ES index contains game-level fields only: game ID, white/black names, result, termination, move count, opening ECO, date, avg eval. Per-move data stays in PG only. ES powers search, filtering, and aggregation for Phase 4-5.

### Opening Book & Tablebase Integration
- **D-10:** Polyglot .bin opening book parsed by matchmaker at startup using python-chess `chess.polyglot.open_reader()`. Matchmaker picks a random opening line (configurable depth, default 4-8 half-moves), applies moves to board before handing to engines. Book file mounted as K8s ConfigMap or volume.
- **D-11:** Syzygy 5-piece endgame tablebases (~1GB) downloaded to host machine, mounted into engine pods via K8s hostPath volume. UCI SyzygyPath option set in each engine's Helm values. Engines probe tablebases automatically during search.

### Claude's Discretion
- SQLAlchemy model class design and relationship definitions
- Alembic migration file structure
- Elasticsearch index mapping specifics (analyzers, field types)
- Async queue implementation details for ES sync
- Polyglot book selection algorithm (weighted random vs uniform)
- Matchmaker REST endpoints (status, stats, config)
- How to download and stage Syzygy tablebases on the host
- Engine pool data structure and concurrency primitives

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project-level
- `.planning/REQUIREMENTS.md` — MATCH-01 through MATCH-04, DATA-01 through DATA-05 acceptance criteria
- `.planning/ROADMAP.md` — Phase 3 success criteria and dependencies

### Technology references
- `CLAUDE.md` §Database Layer — PostgreSQL 17, CloudNativePG, SQLAlchemy 2.0, asyncpg, Alembic versions and patterns
- `CLAUDE.md` §Search & Analytics Layer — Elasticsearch 8.x, elasticsearch-py 8.17.x, ECK operator
- `CLAUDE.md` §Chess Domain Libraries — python-chess Polyglot support, Syzygy tablebase probing
- `CLAUDE.md` §Stack Patterns by Service — Matchmaker service pattern (FastAPI, gRPC to engines, PG for state)
- `CLAUDE.md` §Version Compatibility Matrix — SQLAlchemy + asyncpg + ES client version requirements

### Phase 2 code (game logic to subsume)
- `services/game-manager/src/game.py` — GameRunner class, async game loop, httpx engine calls
- `services/game-manager/src/adjudication.py` — AdjudicationEngine with all 9 game-ending conditions
- `services/game-manager/src/models.py` — GameState, MoveRecord, GameResult, AdjudicationConfig, TimeControl models
- `services/game-manager/src/main.py` — FastAPI app structure, background loop pattern

### Phase 1 infrastructure
- `services/engine-wrapper/src/models.py` — MoveRequest/MoveResponse schemas (engine API contract)
- `deploy/helm/chess-common/` — Library chart templates for new matchmaker Helm chart
- `skaffold.yaml` — Build/deploy configuration to extend with matchmaker

### Prior phase context
- `.planning/phases/01-foundation-infrastructure/01-CONTEXT.md` — PG/ES sizing, namespace layout
- `.planning/phases/02-engine-wrapping-game-loop/02-CONTEXT.md` — Engine API contract, adjudication thresholds

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `services/game-manager/src/game.py` — GameRunner: entire async game loop with httpx calls, move validation, PGN generation. Import as module into matchmaker.
- `services/game-manager/src/adjudication.py` — AdjudicationEngine: all 9 game-ending conditions. Reuse directly.
- `services/game-manager/src/models.py` — Pydantic models (GameState, MoveRecord, etc.) — extend for DB persistence, keep API compatibility.
- `deploy/helm/chess-common/` — Library chart for matchmaker Helm chart.
- `skaffold.yaml` — Extend with matchmaker build artifact and Helm release.

### Established Patterns
- FastAPI + uvicorn + tini + UID 1001 in all service containers
- Helm values for image, resources, probes, env vars
- k3d registry dual-hostname pattern (registry.localhost:5050 push, k3d-chess-registry:5050 pull)
- Multi-stage Docker builds with uv

### Integration Points
- Matchmaker replaces game-manager in chess-services namespace
- Matchmaker calls engine pods at `http://{engine}.chess-engines.svc.cluster.local:8000/move`
- Matchmaker writes to PostgreSQL in chess-infra namespace (cross-namespace via Istio mTLS)
- Matchmaker indexes to Elasticsearch in chess-infra namespace
- Engine Helm values need SyzygyPath UCI option added
- game-manager Helm release removed from Skaffold, replaced by matchmaker

</code_context>

<specifics>
## Specific Ideas

No specific requirements — open to standard approaches. Key architectural decision: matchmaker subsumes game-manager, which keeps the service count lean while adding concurrency and persistence.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 03-matchmaking-data-pipeline*
*Context gathered: 2026-04-04*
