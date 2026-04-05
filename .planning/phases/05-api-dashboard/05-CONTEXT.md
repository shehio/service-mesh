# Phase 5: API & Dashboard - Context

**Gathered:** 2026-04-05
**Status:** Ready for planning

<domain>
## Phase Boundary

Deliver a REST API that surfaces all arena data (games, ratings, standings, cross-tables, PGN export) plus a React web dashboard with four routes: live games, games list + replay, standings, and head-to-head cross-table. API reads from existing PostgreSQL + Elasticsearch populated by Phases 3–4. No new analytics, no derived metrics (Phase 4 owns those), no observability stack (Phase 6 owns that), no rating history. Read-only observation platform — no auth, no write endpoints, no user accounts.

</domain>

<decisions>
## Implementation Decisions

### Service Topology
- **D-01:** Phase 5 introduces ONE new backend service: `services/api/` — a dedicated FastAPI app that reads from PG + ES and serves every public REST endpoint for Phase 5. Matchmaker and analyzer are NOT extended with public query endpoints. This mirrors Phase 4 D-01 (analyzer got its own service) and preserves the clean concern-per-service boundary: matchmaker orchestrates games, analyzer computes derived data, api serves queries. Accepts the 5th Python service (engine-wrapper, matchmaker, analyzer, api, + dashboard pod).
- **D-02:** Dashboard SPA is served from a dedicated `nginx:alpine` pod in the `chess-dashboard` namespace (already reserved in Phase 1 D-02). Multi-stage Dockerfile: Vite production build → copy `dist/` into nginx image. NOT served from the api service via FastAPI StaticFiles — keeps Python API free of asset-serving concerns and activates the namespace Phase 1 reserved for this purpose.
- **D-03a (topology follow-on):** Dashboard calls everything through one backend URL prefix (`/api/*`). The api service proxies `/api/live-games` to the matchmaker (see D-03). Istio Gateway routes `/api/*` → api service, `/*` → dashboard nginx pod. Single backend origin for the SPA, matchmaker stays internal-only.

### Live Game Mechanism
- **D-03:** Matchmaker adds a new `GET /live-games` endpoint that returns the in-memory state of all active `GameRunner` tasks: `[{game_id, white, black, fen, last_move_uci, last_move_san, move_number, last_eval_cp, started_at}]`. Source of truth is matchmaker memory, NOT the database — in-progress games don't touch PG until completion (Phase 3 D-06 preserved). Requires a small registry addition to `_matchmaking_loop` / `_run_game` so active games are discoverable by the endpoint. `GameRunner` must expose current `Board.fen()` + last move without disrupting the run loop.
- **D-04:** Dashboard uses plain HTTP polling to read `/api/live-games` (proxied to matchmaker) every 1–2 seconds (default 1.5s, configurable). No Server-Sent Events, no WebSockets. Rationale: games tick roughly once per second under default movetime, single-user dev arena, polling is trivial through Istio ambient + Gateway, and avoids long-lived connection lifecycle complications.
- **D-04a (freshness guarantee):** `/live-games` must reflect the latest completed move within one matchmaker game-loop tick. Planner should add a hook point at "move applied to board" so the snapshot exposed to the endpoint is never more than one move stale.

### Rating History Scope
- **D-05:** Phase 5 serves CURRENT standings ONLY — no rating history chart, no time-series, no history table. `GET /api/standings` returns one row per engine: `{rank, name, rating, games_played, wins, draws, losses, updated_at}` from the existing `engine_ratings` table. The ROADMAP Phase 5 success criterion wording "rating history" is explicitly reinterpreted as "current standings + rating snapshot", and `ANLYT-05` (rating history) remains deferred to v2 per Phase 4 D-07. This keeps Phase 5 additive-only (no schema changes, no analyzer changes) and preserves the minimal-scope pattern established in Phases 3–4.

### Dashboard IA & Scope
- **D-06:** Four routes ship in Phase 5:
  1. `/live` (default landing route) — responsive grid of mini-boards, one tile per in-progress game, each showing board FEN, engine names, move number, eval bar. Satisfies BOTH DASH-01 (live game view) and DASH-04 (multi-game view) in a single responsive component.
  2. `/games` — paginated list with filters (engine, date range, opening ECO, result). Click-through to `/games/{id}`.
  3. `/games/{id}` — full replay: chessboard with step-through controls (first/prev/next/last/play), move list, centipawn eval graph across moves, game metadata (engines, result, termination, opening, time control). Satisfies DASH-02.
  4. `/standings` — sortable table: rank, name, rating, games_played, W/D/L. Satisfies DASH-03.
  5. `/cross-table` — matrix of all engines × all engines with W-D-L per pair. Satisfies DASH-05.
  (Five routes total; live + multi-game collapsed into one.)
- **D-07:** Persistent top navigation bar across all routes: `Live | Games | Standings | Cross-table`. Default landing route is `/live` — the arena's primary purpose is watching. No sidebar, no hamburger menu, no breadcrumbs. Clean, predictable, observation-first.

### Claude's Discretion
The following were NOT asked because they are implementation details the planner/researcher can decide:
- **PG vs ES routing rule** — recommended baseline: ES for list/filter/pagination + opening ECO search (fast aggregations); PG for game detail (`/games/{id}`), PGN export, per-move eval data, and ratings (authoritative source of truth per Phase 3 D-04). Planner confirms during plan creation.
- **API versioning** — default to `/api/v1/*` prefix for forward compatibility.
- **Pagination style** — offset/limit (simpler for a single-user dev arena; cursor pagination overkill).
- **Cross-table computation** — on-the-fly SQL aggregation `GROUP BY white, black` against the `games` table; no pre-computed table.
- **Bulk PGN export shape** — streaming concatenated `.pgn` response bound by the same query filters as `/api/v1/games`, with a reasonable hard cap on result count (e.g. 10k games). No background job queue.
- **Live-games endpoint wiring** — whether api service proxies via httpx to matchmaker, or dashboard calls matchmaker through a separate Istio VirtualService route — planner picks after reading matchmaker code. Default assumption: api service proxies so the dashboard has a single origin.
- **Live polling interval** — default 1500ms, configurable via frontend config; back off when tab is hidden.
- **React state / data fetching** — TanStack Query (React Query) for polling + caching is the standard pairing with the CLAUDE.md-specified stack.
- **Styling** — Tailwind CSS (standard pairing with Vite 6 + React 19; no value in picking a different CSS strategy).
- **Charts** — Recharts per CLAUDE.md recommendation (declarative, React-native).
- **Chessboard** — `react-chessboard` 5.10.0 locked in CLAUDE.md.
- **Eval bar** — simple CSS gradient driven by `eval_cp`, clamped to a sensible display range (e.g. ±800cp).
- **Dashboard Dockerfile** — multi-stage: Node 20 Vite build → `nginx:alpine` runtime. Non-root UID to match chess-common pattern.
- **Nginx config** — SPA fallback (`try_files $uri /index.html`), basic gzip, no custom TLS (Istio handles mTLS in-mesh).
- **API service Dockerfile / Helm chart** — copy matchmaker/analyzer multi-stage + tini + UID 1001 + chess-common library chart pattern. Deploys to `chess-services` namespace.
- **Skaffold / Makefile** — extend with two new releases: `api` and `dashboard`.
- **Error responses / OpenAPI** — FastAPI defaults with Pydantic models are sufficient; auto-generated OpenAPI is an API-05 adjacent benefit (dashboard can use it for types if desired).
- **Tests** — follow Phase 3/4 pattern: unit tests with async fixtures; no heavyweight integration tests in Phase 5.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project-level (requirements + roadmap)
- `.planning/REQUIREMENTS.md` — API-01..API-05 and DASH-01..DASH-05 acceptance criteria, plus Out of Scope section confirming no auth/accounts
- `.planning/ROADMAP.md` — Phase 5 goal, depends-on Phase 4, success criteria (note: rating history bullet reinterpreted per D-05)
- `.planning/PROJECT.md` — Core value, v1 Active vs v2 Out of Scope, key decisions table
- `.planning/STATE.md` — Current execution state (Phase 5 ready to plan)

### Technology references (CLAUDE.md sections)
- `CLAUDE.md` §Python Runtime & Framework — FastAPI 0.135, Pydantic 2.12, Uvicorn 0.34, uv 0.9
- `CLAUDE.md` §Web Dashboard (Frontend) — React 19.2.4, react-chessboard 5.10.0, chess.js 1.x, Recharts, Vite 6, TypeScript 5
- `CLAUDE.md` §Database Layer — SQLAlchemy 2.0 async, asyncpg, Alembic (reused by api service)
- `CLAUDE.md` §Search & Analytics Layer — elasticsearch-py 8.17.x (reused for list/filter)
- `CLAUDE.md` §Stack Patterns by Service — "API Gateway" row (FastAPI + REST + PG+ES read) and "Web Dashboard" row (React 19 + Vite)
- `CLAUDE.md` §Docker Image Strategy — Multi-stage build pattern (api service reuses matchmaker/analyzer layout)

### Phase 3 artifacts (data contract the api service reads)
- `.planning/phases/03-matchmaking-data-pipeline/03-CONTEXT.md` — D-04 (PG source of truth, ES derived), D-05 (games + moves schema), D-08/D-09 (ES index mapping and game-level-only contract)
- `.planning/phases/03-matchmaking-data-pipeline/03-02-SUMMARY.md` — ORM field names, persist_game flow
- `.planning/phases/03-matchmaking-data-pipeline/03-VERIFICATION.md` — Confirmed deployed state of PG/ES data pipeline
- `services/matchmaker/src/db/models.py` — `GameModel` (including `opening_eco`, `processed_at`), `MoveModel`, `EngineRatingModel` — the canonical schema the api service queries
- `services/matchmaker/src/es/mapping.py` — `GAMES_INDEX_MAPPING` (game-level fields ES exposes)
- `services/matchmaker/src/es/indexer.py` — ES sync worker behavior (async, PG-first)
- `services/matchmaker/src/persistence.py` — When games become visible in PG/ES (on commit)

### Phase 4 artifacts (ratings + ECO contract)
- `.planning/phases/04-analytics-ratings/04-CONTEXT.md` — D-07 (`engine_ratings` table schema, no history), D-10 (ECO stored in `games.opening_eco`), D-11/D-12 (no derived per-move metrics — api computes at query time)
- `services/analyzer/src/elo.py` — Elo math (K=32, INITIAL_RATING=1500)
- `services/analyzer/src/processor.py` — How `engine_ratings` and `games.opening_eco` are populated
- `services/analyzer/src/main.py` — FastAPI lifespan + endpoint pattern for the api service to mirror

### Phase 3 matchmaker code (live-games touch points for D-03)
- `services/matchmaker/src/main.py` — Lifespan, `/status` endpoint, matchmaking loop spawning `GameRunner` tasks (entry point for adding `/live-games` endpoint and in-memory active-game registry)
- `services/matchmaker/src/game/` subpackage — `GameRunner` class; api-facing snapshot reader must hook here without disrupting the run loop
- `services/matchmaker/src/engine_pool.py` — Concurrency bounds on active games

### Phase 1 infrastructure (deploy pattern for new services)
- `.planning/phases/01-foundation-infrastructure/01-CONTEXT.md` — D-02 (namespace layout — `chess-services` and `chess-dashboard`), D-09/D-10 (Helm library chart), D-13/D-14 (Skaffold + k3d registry), D-17 (multi-stage Docker)
- `deploy/helm/chess-common/` — Library chart (v0.2.0) that api chart + dashboard chart both import
- `deploy/helm/matchmaker/` + `deploy/helm/analyzer/` — Reference Helm chart layouts to clone for api + dashboard
- `skaffold.yaml` — Extend with api + dashboard build artifacts and releases
- `Makefile` — Extend with `make api-logs`, `make dashboard-logs` if the pattern exists

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `services/matchmaker/src/db/models.py` — GameModel, MoveModel, EngineRatingModel — import directly into api service (same DB, same schema). NO duplication pattern this time (unlike analyzer Phase 4) unless analyzer-style isolation is judged necessary by planner.
- `services/matchmaker/src/db/engine.py` — `create_db_engine` + `create_session_factory` — copy into api service verbatim, mirror asyncpg connection settings.
- `services/matchmaker/src/config.py` — Pydantic `Settings` pattern with env-driven config — template for api + dashboard config.
- `services/matchmaker/src/es/` — Async Elasticsearch client setup; api service reuses the client construction pattern for read queries.
- `services/analyzer/src/main.py` — FastAPI lifespan + health/ready endpoint pattern — closest reference for api service skeleton.
- `services/analyzer/src/processor.py` — Example of SELECT FOR UPDATE + transactional patterns (api service is read-only so simpler, but the async session usage applies).
- `deploy/helm/chess-common/` — Library chart v0.2.0; api chart and dashboard chart both import it.
- `deploy/helm/matchmaker/` — Helm chart layout (values.yaml, templates/Chart.yaml) to clone.
- `skaffold.yaml` — Pattern for adding a new build artifact and helm release.
- `Makefile` — Universal entrypoint; extend for api + dashboard targets.
- `services/matchmaker/Dockerfile` — Multi-stage Python build (uv + tini + UID 1001) — clone for `services/api/Dockerfile`.

### Established Patterns
- **FastAPI lifespan for resource setup** — DB engine, ES client, background tasks set up in lifespan (api service: DB + ES clients, no background tasks).
- **Async SQLAlchemy with `expire_on_commit=False`** — required for the session factory.
- **`asyncpg` driver** — Phase 3 decision, reused.
- **Pydantic `BaseSettings`** — env-driven config, one `Settings` class per service.
- **`/health` + `/ready` endpoint pair** — every service exposes both; dashboard can surface them later.
- **Non-root UID 1001 + tini** — container security baseline in chess-common.
- **Helm library chart import** — each service Helm chart is a thin wrapper over `chess-common`.
- **k3d dual-hostname registry** — `registry.localhost:5050` for push, `k3d-chess-registry:5050` for pull.
- **Skaffold per-service release** — each new service gets its own build + helm entry.
- **In-memory game state in matchmaker** — not persisted until completion (Phase 3 D-06); live-games endpoint must read from here without adding a DB write path.

### Integration Points
- **New endpoint on matchmaker** — `GET /live-games` exposing active `GameRunner` state. Requires plumbing an in-memory registry of active games into matchmaker's main module. Must not block `_matchmaking_loop`.
- **api service → PostgreSQL** — connects to same cross-namespace PG in `chess-infra` via Istio mTLS (same pattern as matchmaker/analyzer).
- **api service → Elasticsearch** — read client against `chess-games` index for list/filter queries.
- **api service → matchmaker** — east-west call to matchmaker's `/live-games` endpoint (in-cluster DNS: `matchmaker.chess-services.svc.cluster.local:8000`). api service proxies this for the dashboard.
- **Dashboard nginx pod → Istio Gateway** — public entry; Gateway routes `/api/*` to api service, everything else to dashboard.
- **dashboard → api service** — same-origin relative fetches (`/api/v1/...`).
- **Skaffold + Helm releases** — two new releases in Phase 5: `api` (chess-services namespace) and `dashboard` (chess-dashboard namespace).
- **Alembic migrations** — NONE. Phase 5 is additive query work only (D-05). No schema changes.
- **PROJECT.md + REQUIREMENTS.md updates** — DASH-*/API-* requirements move to Validated after Phase 5 verification.

</code_context>

<specifics>
## Specific Ideas

- **Read-only observation platform framing** (from PROJECT.md): reinforces no auth, no mutations, no user accounts. Every endpoint is GET. Dashboard never posts to api beyond analytics fire-and-forget-style telemetry (not in Phase 5 scope).
- **Minimal-scope consistency**: Phase 3 and Phase 4 both consciously chose the smallest schema delta (Phase 4 D-11/D-12). Phase 5 continues this: ZERO schema changes. All new capability is query + frontend code.
- **"If the arena is running, data is flowing"**: live view is the default landing route (D-06 #1) because the core value of the product is watching games happen in real time.
- **One-pod-per-concern consistency**: api and dashboard each get their own pod rather than being co-located. Preserves the per-service observability story that Phase 6 will lean on.
- **Dev arena, not production scale**: polling is fine, offset pagination is fine, on-the-fly cross-table SQL is fine. All chosen specifically because load is single-user / bounded concurrent games.

</specifics>

<deferred>
## Deferred Ideas

- **ANLYT-05 rating history / Elo convergence chart** — explicitly stays v2. If surfaced in a future phase, add `engine_rating_history` table + analyzer snapshot write + /api/ratings/{name}/history endpoint.
- **ANLYT-06 blunder/brilliancy flags** — v2, Phase 5 doesn't compute or display.
- **Server-Sent Events / WebSocket real-time streaming** — rejected in favor of HTTP polling (D-04). Revisit only if polling proves inadequate.
- **Rating history chart on standings page** — tied to ANLYT-05 deferral.
- **Authenticated admin endpoints** (pause matchmaker, restart engines, etc.) — out of scope per PROJECT.md; would require auth layer that Phase 5 explicitly avoids.
- **Mobile app / PWA install** — Out of Scope per PROJECT.md; responsive web is sufficient.
- **Real-time streaming to external platforms (Twitch/YouTube)** — Out of Scope per PROJECT.md.
- **OpenAPI SDK generation** — nice-to-have; FastAPI auto-docs are sufficient for Phase 5.
- **Dark/light theme toggle** — out of scope; pick one default (planner's call during UI spec).
- **Internationalization** — out of scope; English only.
- **Background job queue for large PGN exports** — not needed at dev-arena scale; synchronous streaming response with a hard result-count cap is sufficient.
- **Cassandra for time-series analytics** (mentioned in PROJECT.md context) — future consideration only if Elasticsearch doesn't scale; not Phase 5.
- **Engine ratings synced to ES as a separate index** — Phase 4 D left this conditional; Phase 5 decision: ratings stay PG-only (single row per engine, trivial read cost).

</deferred>

---

*Phase: 05-api-dashboard*
*Context gathered: 2026-04-05*
