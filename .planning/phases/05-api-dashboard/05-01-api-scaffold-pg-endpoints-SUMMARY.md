---
phase: 05-api-dashboard
plan: 01
subsystem: api
tags: [fastapi, sqlalchemy, asyncpg, pydantic, httpx, pytest, asgi-transport, postgres]

# Dependency graph
requires:
  - phase: 04-analytics-ratings
    provides: "EngineRatingModel table + matchmaker-owned games/moves schema (Phase 4 D-07)"
  - phase: 03-persistence
    provides: "GameModel/MoveModel schema populated by GameRunner._build_pgn"
provides:
  - "services/api FastAPI service package (uv, Python 3.13, elasticsearch[async] 8.17 pinned)"
  - "Alembic-free Dockerfile on python:3.13-slim-bookworm exposing 8080 (Pitfall 2 avoided)"
  - "Lifespan-managed DB engine, session factory, ES client, and matchmaker httpx client"
  - "GET /health + GET /ready readiness with SELECT 1 DB liveness"
  - "GET /api/v1/games/{id} (detail with ordered moves via selectinload)"
  - "GET /api/v1/games/{id}/pgn (PlainTextResponse, application/x-chess-pgn, attachment header)"
  - "GET /api/v1/standings (rating DESC, name ASC tiebreak, 1-indexed rank)"
  - "GET /api/v1/cross-table (GROUP BY white, black with CASE-sum W/D/L, excludes in-flight)"
  - "GET /api/v1/openings (GROUP BY opening_eco, white with NULL filter)"
  - "ASGITransport test fixture pattern for in-process FastAPI testing"
affects: [05-02-games-list-live-games, 05-03-dashboard-scaffold, 05-04-dashboard-pages, 05-05-deployment-verification]

# Tech tracking
tech-stack:
  added:
    - "elasticsearch[async] 8.17 (async ES client, matches ECK 2.x server)"
    - "httpx.ASGITransport test pattern (no live server, in-process ASGI)"
  patterns:
    - "FastAPI lifespan-owned clients exposed via app.state (db, es, matchmaker)"
    - "get_session Depends() helper reading session_factory from app.state"
    - "DRIFT WARNING docstring on cloned SQLAlchemy models (mirrors analyzer Phase 4)"
    - "SQL CASE-sum aggregation for W/D/L counts in GROUP BY endpoints"
    - "Mock session fixtures with AsyncMock execute/scalar/scalars for router unit tests"

key-files:
  created:
    - "services/api/pyproject.toml"
    - "services/api/Dockerfile"
    - "services/api/src/main.py"
    - "services/api/src/config.py"
    - "services/api/src/db/engine.py"
    - "services/api/src/db/models.py"
    - "services/api/src/db/session.py"
    - "services/api/src/es/client.py"
    - "services/api/src/schemas/games.py"
    - "services/api/src/schemas/ratings.py"
    - "services/api/src/routers/games.py"
    - "services/api/src/routers/standings.py"
    - "services/api/src/routers/cross_table.py"
    - "services/api/src/routers/openings.py"
    - "services/api/tests/conftest.py"
    - "services/api/tests/unit/test_health.py"
    - "services/api/tests/unit/test_cross_table_query.py"
    - "services/api/tests/unit/test_standings_query.py"
    - "services/api/tests/unit/test_openings_query.py"
    - "services/api/tests/integration/test_games_detail.py"
    - "services/api/tests/integration/test_standings.py"
    - "services/api/tests/integration/test_pgn_single.py"
  modified: []

key-decisions:
  - "Cloned services/analyzer/ layout verbatim (Dockerfile, test infra, lifespan shape); added DRIFT WARNING docstring on db/models.py to flag schema duplication"
  - "Dockerfile EXPOSE 8080 for api (analyzer uses 8000) per RESEARCH.md Open Question 5"
  - "selectinload(GameModel.moves) is safe for single-game detail; Pitfall 4 only applies to the list endpoint (05-02)"
  - "standings endpoint computes rank in Python (idx+1) rather than SQL window function — simpler, fewer rows, CONTEXT.md D-05 mandates current-only"
  - "openings endpoint ships for API-04 completeness even though no dashboard route consumes it (RESEARCH.md Open Question 3)"
  - "cross-table and openings both use CASE-sum func aggregation to get W/D/L in a single GROUP BY query"

patterns-established:
  - "ASGITransport fixture: stash fakes on app.state before entering AsyncClient context because lifespan does not run under ASGITransport"
  - "Router unit test style: MagicMock(all=MagicMock(return_value=rows)) + AsyncMock(return_value=exec_result) bypasses SQLAlchemy while exercising Pydantic serialization"
  - "PGN download uses PlainTextResponse with explicit Content-Disposition headers dict (fastapi.responses preserves header casing)"

requirements-completed: [API-02, API-03, API-04, API-05]

# Metrics
duration: ~90min (resumed, prior agent hit usage limit mid-Task 3)
completed: 2026-04-05
---

# Phase 05 Plan 01: API Scaffold + PG Endpoints Summary

**FastAPI services/api package with lifespan-managed DB/ES/matchmaker clients and five PG-backed read endpoints: game detail, single-game PGN download, standings with computed rank, cross-table GROUP BY, and per-ECO openings stats.**

## Performance

- **Duration:** ~90 min total (resumed mid-Task 3 after prior agent hit usage limit)
- **Completed:** 2026-04-05
- **Tasks:** 3 (all TDD)
- **Files created:** 22

## Accomplishments

- services/api scaffolded as a dedicated FastAPI package cloning the analyzer layout — Python 3.13, FastAPI 0.135, SQLAlchemy 2.0 async, asyncpg, pydantic-settings, elasticsearch[async] 8.17, httpx, and python-chess
- Alembic-free Dockerfile on python:3.13-slim-bookworm (multi-stage uv builder + tini runtime, UID 1001, EXPOSE 8080) — Pitfall 2 (duplicating alembic into api image) explicitly verified absent
- Lifespan wires db engine, session factory, ES client, and matchmaker httpx client onto app.state; /health returns service metadata; /ready pings DB with SELECT 1 and returns 503 with structured status on failure
- db/models.py cloned verbatim from services/matchmaker/src/db/models.py with a DRIFT WARNING docstring matching services/analyzer/src/db/models.py convention (Phase 4 D-07 single-owner schema)
- Four PG-backed routers shipping under /api/v1: games (detail + single PGN), standings (computed rank), cross-table (GROUP BY white,black), openings (GROUP BY opening_eco,white)
- 10 tests passing end-to-end via ASGITransport fixture — test_health (2), test_games_detail (2), test_pgn_single (2), test_standings integration (1), test_standings_query unit (1), test_cross_table_query (1), test_openings_query (1)

## Task Commits

Each task committed atomically:

1. **Task 1: Wave 0 package, Dockerfile, test infra (TDD red)** — `d4cb9b3` (chore)
2. **Task 2: Main app + config + db + es scaffolding with lifespan (TDD green)** — `24a8fdc` (feat)
3. **Task 3a: Failing tests for PG-backed routers (TDD red)** — `f626bbf` (test)
4. **Task 3b: PG-backed router implementations (TDD green)** — `0165502` (feat)

_Note: Task 3 used the test→feat split per plan TDD intent; tests were written first against empty router shells from Task 2, then implementations filled in to satisfy them._

## Files Created/Modified

- `services/api/pyproject.toml` — Python 3.13 package with FastAPI/SQLAlchemy/asyncpg/elasticsearch[async]/httpx + dev extras
- `services/api/Dockerfile` — Multi-stage uv + tini, EXPOSE 8080, NO alembic
- `services/api/src/main.py` — FastAPI app with lifespan wiring db/es/matchmaker clients, /health, /ready, 4 routers under /api/v1
- `services/api/src/config.py` — BaseSettings with database_url/elasticsearch_url/matchmaker_url + async_database_url property
- `services/api/src/db/engine.py` — create_db_engine + create_session_factory (verbatim from matchmaker)
- `services/api/src/db/models.py` — GameModel/MoveModel/EngineRatingModel cloned from matchmaker + DRIFT WARNING docstring
- `services/api/src/db/session.py` — get_session FastAPI Depends helper reading app.state.session_factory
- `services/api/src/es/client.py` — create_es_client (verbatim from matchmaker)
- `services/api/src/schemas/games.py` — MoveOut, GameSummary, GameDetail, PaginatedGames Pydantic models
- `services/api/src/schemas/ratings.py` — StandingsRow, CrossTableRow, OpeningStatsRow Pydantic models
- `services/api/src/routers/games.py` — GET /games/{id} (selectinload + sorted moves) and GET /games/{id}/pgn (PlainTextResponse, attachment header)
- `services/api/src/routers/standings.py` — GET /standings ordered by rating DESC, name ASC with 1-indexed Python-computed rank
- `services/api/src/routers/cross_table.py` — GET /cross-table with CASE-sum W/D/L and GROUP BY (white, black), excludes result="*"
- `services/api/src/routers/openings.py` — GET /openings with CASE-sum W/D/L and GROUP BY (opening_eco, white), filters NULL ECO and in-flight
- `services/api/tests/conftest.py` — ASGITransport client fixture, mock_session/mock_session_factory/mock_es_client fixtures
- `services/api/tests/unit/test_health.py` — /health and /ready smoke tests (Task 1+2)
- `services/api/tests/unit/test_cross_table_query.py` — CASE-sum aggregation unit test (Task 3)
- `services/api/tests/unit/test_standings_query.py` — rank assignment unit test (Task 3)
- `services/api/tests/unit/test_openings_query.py` — per-ECO per-engine W/D/L unit test (Task 3)
- `services/api/tests/integration/test_games_detail.py` — detail success + 404 (Task 3)
- `services/api/tests/integration/test_standings.py` — ranked rows integration (Task 3)
- `services/api/tests/integration/test_pgn_single.py` — download headers + 404 (Task 3)

## Decisions Made

- **Cloned-not-imported schema:** models.py is a verbatim copy from matchmaker with DRIFT WARNING docstring. Mirrors the analyzer pattern (Phase 4 D-07). Keeps api service dependency-free from matchmaker at the Python package level.
- **Dockerfile is alembic-free:** Pitfall 2 (the #1 failure mode of this phase) explicitly avoided — no `COPY alembic/`, no `alembic.ini`, no alembic string anywhere in the Dockerfile. Matchmaker remains the single owner of the Alembic chain.
- **selectinload on single-game detail is safe:** Pitfall 4 warns against selectinload on bulk/list queries because it issues a second SELECT per loaded relationship. Single-row detail emits exactly one extra SELECT IN clause — constant cost.
- **Python-computed rank over SQL window function:** Standings returns all engines (typically <20 rows), so enumerate(rows, 1) is simpler than `ROW_NUMBER() OVER (ORDER BY rating DESC)`. CONTEXT.md D-05 mandates current-only standings.
- **Openings ships for API-04 contract completeness:** No DASH-0X route consumes /openings yet, but the endpoint lands now so API-04 is fully satisfied in this plan. Dashboard may surface it later (RESEARCH.md Open Question 3).

## Deviations from Plan

None — plan executed exactly as written. All four routers, all six tests, all file paths, and all content matched the plan's verbatim specifications. RESEARCH.md Patterns 1 (lifespan), 4 (pagination deferred to 05-02), 5 (standings), 6 (cross-table), 7 (PGN single) followed without paraphrase.

## Issues Encountered

- **Parallel git race (Task 3 test commit):** The 05-03 dashboard agent was running concurrently and staged its dashboard files between my `git status` check and my `git commit` invocation. My first Task 3 test commit (`f626bbf`) therefore picked up 10 additional 05-03 dashboard files (App.tsx, api/, pages/, router.tsx, types/, Pagination.tsx) plus a .gitignore edit. The files are correct and tracked — just attributed to a `test(05-01)` commit instead of a `feat(05-03)` commit. Recovery via rewrite would have torn up the parallel agent's working tree, so the work was left in place and the mislabeling documented here. The follow-up `feat(05-01)` commit (`0165502`) used `git commit --only` with explicit path arguments to prevent recurrence — it contains exactly the 4 router files and nothing else.

## User Setup Required

None — no external service configuration required. Deployment/Helm/Skaffold integration lands in plan 05-05.

## Next Phase Readiness

- Plan 05-02 can build on this scaffold without touching its files: games list endpoint, bulk PGN export, and /live-games proxy will add to existing routers and reuse the lifespan/test fixtures.
- Plan 05-03 (dashboard) runs in parallel with 05-01 (same wave) and consumes the endpoints shipped here.
- Plans 05-04 (dashboard pages) and 05-05 (deployment/verification) have unblocked inputs.
- `cd services/api && uv run pytest -q` exits 0 with 10/10 passing — ready for CI gate.

## Self-Check

**Created files verified:**
- services/api/src/routers/games.py — FOUND
- services/api/src/routers/standings.py — FOUND
- services/api/src/routers/cross_table.py — FOUND
- services/api/src/routers/openings.py — FOUND
- services/api/tests/unit/test_cross_table_query.py — FOUND
- services/api/tests/unit/test_standings_query.py — FOUND
- services/api/tests/unit/test_openings_query.py — FOUND
- services/api/tests/integration/test_games_detail.py — FOUND
- services/api/tests/integration/test_standings.py — FOUND
- services/api/tests/integration/test_pgn_single.py — FOUND

**Commits verified (git log --oneline):**
- d4cb9b3 — FOUND (Task 1 chore)
- 24a8fdc — FOUND (Task 2 feat)
- f626bbf — FOUND (Task 3 test)
- 0165502 — FOUND (Task 3 feat)

**Plan verification commands:**
- `uv run pytest -q` → 10 passed in 0.40s
- `grep -L alembic services/api/Dockerfile` → no match (Pitfall 2 clean)
- `grep -c "elasticsearch\[async\]" services/api/pyproject.toml` → 1
- `grep -c "DRIFT WARNING" services/api/src/db/models.py` → 1

## Self-Check: PASSED

---
*Phase: 05-api-dashboard*
*Completed: 2026-04-05*
