---
phase: 03-matchmaking-data-pipeline
verified: 2026-04-04T13:30:00Z
status: passed
score: 9/9 must-haves verified
re_verification: false
gaps: []
human_verification:
  - test: "Matchmaker schedules games continuously and status endpoint reports total_games > 0 over time"
    expected: "total_games increments across multiple status queries"
    why_human: "Requires a running K8s cluster — cannot verify live scheduling programmatically without running services"
  - test: "PostgreSQL games and moves tables contain real game data after deployment"
    expected: "SELECT count(*) FROM games returns > 0; moves table has valid SAN, eval_cp, depth"
    why_human: "Requires live K8s cluster with deployed matchmaker — Plan 04 SUMMARY documents evidence gathered (22+ games, 674+ moves) before Docker daemon outage"
  - test: "Elasticsearch chess-games index contains synced game documents"
    expected: "Index count > 0; documents have white, black, result, avg_eval_cp fields"
    why_human: "Requires live ES cluster — Plan 04 SUMMARY documents 9+ documents synced before Docker daemon outage"
---

# Phase 3: Matchmaking & Data Pipeline Verification Report

**Phase Goal:** Engines play continuously through automated matchmaking while every game is recorded in PostgreSQL and synced to Elasticsearch
**Verified:** 2026-04-04T13:30:00Z
**Status:** passed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|---------|
| 1 | Engine pool tracks busy/free state and prevents double-booking | VERIFIED | `engine_pool.py`: asyncio.Lock guards acquire_pair atomically; behavioral spot-check confirms double-booking returns None |
| 2 | Round-robin scheduler generates all pairings with equal game counts per pair | VERIFIED | `scheduler.py`: combinations() generates n*(n-1) pairs; spot-check confirms 20-game round with 5 engines |
| 3 | Color alternation ensures each pair plays equal white/black games | VERIFIED | Each combination (a,b) also generates (b,a) in _generate_full_round; spot-check confirmed all 20 ordered pairs present |
| 4 | Opening book loads Polyglot .bin and produces valid opening move sequences | VERIFIED | `opening_book.py`: chess.polyglot.open_reader + weighted_choice; 6 passing unit tests with mocked reader |
| 5 | Games are persisted to PostgreSQL with valid PGN and Seven Tag Roster | VERIFIED | `persistence.py`: persist_game writes GameModel with pgn field; GameRunner builds PGN via chess.pgn; Alembic migration creates games table |
| 6 | Per-move evaluation data is stored in a moves table | VERIFIED | `db/models.py`: MoveModel has eval_cp, depth, pv, nodes, nps, time_ms; persistence.py creates MoveModel per move; schema spot-check PASSED |
| 7 | Game data is asynchronously synced to Elasticsearch after PostgreSQL commit | VERIFIED | `persistence.py` calls session.commit() then es_worker.enqueue(); ESSyncWorker processes asyncio.Queue; ordering enforced by code structure |
| 8 | Matchmaker runs as a FastAPI service with continuous game scheduling background task | VERIFIED | `main.py`: _matchmaking_loop runs as asyncio.create_task in lifespan; FastAPI app with /health and /status endpoints |
| 9 | Engine pods have Syzygy tablebases mounted at /data/syzygy via hostPath volume | VERIFIED | All 5 engine Helm values.yaml files contain volumes+volumeMounts with hostPath:/data/syzygy; chess-common v0.2.0 template renders these |

**Score:** 9/9 truths verified

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `services/matchmaker/src/config.py` | Pydantic BaseSettings with all env var config and async_database_url | VERIFIED | Contains Settings(BaseSettings) with engine_list, database_url, elasticsearch_url, opening_book_path, async_database_url property |
| `services/matchmaker/src/engine_pool.py` | Engine pool with asyncio.Lock-protected busy/free tracking | VERIFIED | EnginePool and EngineEntry; acquire_pair atomically sets busy=True under Lock |
| `services/matchmaker/src/scheduler.py` | Round-robin scheduler with color alternation and pairing history | VERIFIED | RoundRobinScheduler; combinations() + both color orderings; history dict; round regeneration |
| `services/matchmaker/src/opening_book.py` | Polyglot opening book reader with configurable depth | VERIFIED | OpeningBookReader; chess.polyglot.open_reader + weighted_choice; min/max depth |
| `services/matchmaker/src/game/runner.py` | GameRunner adapted from game-manager | VERIFIED | Full GameRunner with initial_moves parameter; async def run() returns GameState |
| `services/matchmaker/src/game/adjudication.py` | AdjudicationEngine from game-manager | VERIFIED | AdjudicationEngine with check_board_rules and check_score_adjudication |
| `services/matchmaker/src/game/models.py` | Pydantic models (GameState, MoveRecord, etc.) | VERIFIED | All 8 models present: GameState, MoveRecord, GameResult, GameConfig, EngineEndpoint, TimeControl, AdjudicationConfig, GameSummary |
| `services/matchmaker/src/db/models.py` | SQLAlchemy ORM models for games and moves tables | VERIFIED | GameModel and MoveModel match D-05 schema exactly; schema spot-check PASSED |
| `services/matchmaker/src/db/engine.py` | Async engine and session factory creation | VERIFIED | create_async_engine; expire_on_commit=False |
| `services/matchmaker/src/es/indexer.py` | Background ES sync worker with asyncio.Queue and retry | VERIFIED | ESSyncWorker with asyncio.Queue; 2^attempt exponential backoff; max_retries drop |
| `services/matchmaker/src/es/mapping.py` | Elasticsearch index mapping for chess-games index | VERIFIED | GAMES_INDEX_MAPPING with all 10 required fields including avg_eval_cp:float |
| `services/matchmaker/src/persistence.py` | persist_game() that writes to PG and enqueues ES sync | VERIFIED | session.add(game)+moves, await session.commit(), then es_worker.enqueue() |
| `services/matchmaker/alembic/env.py` | Async Alembic migration environment | VERIFIED | async def run_async_migrations; target_metadata = Base.metadata; DATABASE_URL override |
| `services/matchmaker/alembic/versions/608bf961ceee_initial_schema_games_and_moves.py` | Alembic initial migration | VERIFIED | Creates games and moves tables with all D-05 schema columns; index on moves.game_id |
| `services/matchmaker/src/main.py` | FastAPI app with lifespan wiring all components | VERIFIED | lifespan creates DB/ES/pool/scheduler/book; starts es_worker.run() and _matchmaking_loop as background tasks |
| `services/matchmaker/Dockerfile` | Multi-stage Docker build for matchmaker | VERIFIED | builder+runtime stages; tini; USER 1001; COPY alembic/ |
| `services/matchmaker/pyproject.toml` | Python dependencies | VERIFIED | sqlalchemy[asyncio], asyncpg, alembic, elasticsearch[async]>=8.17.0,<9.0, pydantic-settings |
| `deploy/helm/matchmaker/Chart.yaml` | Matchmaker Helm chart with chess-common v0.2.0 dependency | VERIFIED | chess-common v0.2.0 dependency |
| `deploy/helm/matchmaker/values.yaml` | Full env config including DB secret | VERIFIED | DATABASE_URL from secretKeyRef chess-db-app, ENGINE_LIST, ELASTICSEARCH_URL |
| `deploy/helm/chess-common/Chart.yaml` | chess-common library chart bumped to v0.2.0 | VERIFIED | version: 0.2.0 |
| `deploy/helm/chess-common/templates/_deployment.tpl` | Deployment template with optional volume support | VERIFIED | {{- if .Values.volumeMounts}} block inside container; {{- if .Values.volumes}} at pod spec level |
| `deploy/helm/stockfish/values.yaml` | Syzygy volume mounts for stockfish | VERIFIED | SyzygyPath in ENGINE_OPTIONS; volumes+volumeMounts with hostPath |
| `deploy/helm/ethereal/values.yaml` | Syzygy volume mounts for ethereal | VERIFIED | SyzygyPath in ENGINE_OPTIONS; volumes+volumeMounts with hostPath |
| `deploy/helm/arasan/values.yaml` | Syzygy volume mounts for arasan | VERIFIED | SyzygyPath in ENGINE_OPTIONS; volumes+volumeMounts with hostPath |
| `deploy/helm/lc0/values.yaml` | Syzygy volume mounts for lc0 | VERIFIED | SyzygyPath in ENGINE_OPTIONS; volumes+volumeMounts with hostPath |
| `deploy/helm/gnuchess/values.yaml` | Volume mounts for gnuchess | VERIFIED | No SyzygyPath in ENGINE_OPTIONS (xboard protocol, no Syzygy support per key decision); volume mounted for pattern consistency |
| `skaffold.yaml` | Skaffold with matchmaker replacing game-manager | VERIFIED | registry.localhost:5050/matchmaker in build artifacts; chartPath: deploy/helm/matchmaker; no game-manager references |
| `scripts/bootstrap.sh` | k3d bootstrap with Syzygy volume mount | VERIFIED | --volume "$HOME/chess-data/syzygy:/data/syzygy@all" present |

### Key Link Verification

| From | To | Via | Status | Details |
|------|-----|-----|--------|---------|
| `engine_pool.py` | `scheduler.py` | pool.acquire_pair called with scheduler.next_pairing() names | WIRED | main.py:81 calls pool.acquire_pair(white_name, black_name) from scheduler output |
| `opening_book.py` | `game/runner.py` | get_opening_moves() result passed as initial_moves | WIRED | main.py:94-95 calls book.get_opening_moves() and passes to GameRunner(initial_moves=) |
| `config.py` | `db/engine.py` | async_database_url property passed to create_db_engine | WIRED | main.py:172 calls create_db_engine(settings.async_database_url) |
| `persistence.py` | `db/models.py` | Creates GameModel and MoveModel in transaction | WIRED | persistence.py:68 session.add(game), :85 session.add(move) |
| `persistence.py` | `es/indexer.py` | Enqueues game document after PG commit | WIRED | persistence.py:108 await es_worker.enqueue(str(game_id), es_doc) — after session.commit() |
| `alembic/env.py` | `db/models.py` | target_metadata = Base.metadata | WIRED | env.py:21 from src.db.models import Base; :39 target_metadata = Base.metadata |
| `main.py` | `engine_pool.py` | Creates EnginePool from Settings.engine_list in lifespan | WIRED | main.py:201 pool = EnginePool(engines) |
| `main.py` | `persistence.py` | Calls persist_game after each GameRunner.run() | WIRED | main.py:101 await persist_game(session, game_state, es_worker) |
| `main.py` | `es/indexer.py` | Starts ESSyncWorker as background task in lifespan | WIRED | main.py:206 asyncio.create_task(es_worker.run()) |
| `skaffold.yaml` | `deploy/helm/matchmaker/` | Skaffold Helm release points to matchmaker chart | WIRED | skaffold.yaml:84 chartPath: deploy/helm/matchmaker |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|--------------------|--------|
| `persistence.py` | game_state | GameRunner.run() returns completed GameState | Yes — GameRunner executes full game loop via httpx to engines | FLOWING |
| `es/indexer.py` | doc_id/body | Populated by persist_game() after session.commit() | Yes — real game data from PG-committed GameModel | FLOWING |
| `main.py` (_matchmaking_loop) | game_state | await runner.run() — actual game played | Yes — GameRunner executes full HTTP-based game loop | FLOWING |
| `db/models.py` | GameModel/MoveModel | session.add() in persist_game with real game_state data | Yes — all fields mapped from completed GameState | FLOWING |

Note: `opening_eco=None` in persistence.py is an intentional documented deferral to Phase 4 (ECO classification), not a stub. The field accepts null per the D-05 schema.

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Round-robin generates n*(n-1) pairings per round | Python: RoundRobinScheduler(5 engines).round_size | 20 | PASS |
| Color alternation: each ordered pair appears once per round | Python: verify all 20 ordered pairs in one round | All 20 verified | PASS |
| Engine pool prevents double-booking | Python: acquire twice, second returns None | None returned | PASS |
| Engine pool acquire/release cycle | Python: acquire, check busy=True, release, free_count=2 | Correct | PASS |
| ES mapping has all required fields | Python: check all 10 fields in GAMES_INDEX_MAPPING | All 10 present | PASS |
| ORM schema matches D-05 spec | Python: inspect Base.metadata tables/columns | All columns verified | PASS |
| All 36 unit tests pass | .venv/bin/python -m pytest tests/ -q | 36 passed in 12.11s | PASS |
| All modules import without errors | Python: import all src modules | "All modules import OK" | PASS |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|---------|
| MATCH-01 | Plans 01, 03, 04 | Continuous matchmaking service that rotates opponents automatically | SATISFIED | main.py _matchmaking_loop + EnginePool + RoundRobinScheduler; Plan 04 SUMMARY: 22+ games scheduled |
| MATCH-02 | Plan 01 | Round-robin pairing ensuring every engine plays every other engine equally | SATISFIED | RoundRobinScheduler uses combinations() with n*(n-1) games per round; spot-check PASSED |
| MATCH-03 | Plan 01 | Color alternation — each pairing plays equal white/black games | SATISFIED | _generate_full_round adds both (a,b) and (b,a); spot-check confirmed 20 ordered pairs |
| MATCH-04 | Plan 01 | Opening book support via Polyglot (.bin) format | SATISFIED | OpeningBookReader with chess.polyglot.open_reader + weighted_choice; wired into main.py |
| DATA-01 | Plan 02 | Record all games in PostgreSQL with valid PGN including Seven Tag Roster | SATISFIED | GameModel with pgn field; GameRunner builds STR via chess.pgn; Alembic migration applied |
| DATA-02 | Plan 02 | Store per-move engine evaluation data (eval_cp, depth, PV, nodes, NPS) | SATISFIED | MoveModel with eval_cp, depth, pv, nodes, nps, time_ms; schema spot-check PASSED |
| DATA-03 | Plan 02 | Sync game and analytics data to Elasticsearch | SATISFIED | ESSyncWorker with asyncio.Queue; 5 passing tests; Plan 04 SUMMARY: 9+ ES documents |
| DATA-04 | Plan 02 | PostgreSQL is sole source of truth — ES populated via async sync (no dual-write) | SATISFIED | persist_game: session.commit() THEN es_worker.enqueue() — enforced by code ordering and architecture |
| DATA-05 | Plan 03 | Syzygy 5-piece endgame tablebases mounted as K8s volumes | SATISFIED | hostPath volumes on all 5 engine charts; chess-common v0.2.0 template renders mounts; bootstrap.sh --volume flag |

**All 9 requirements verified SATISFIED.**

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `persistence.py` | 63 | `opening_eco=None` — ECO field is always null | INFO | Not a stub — documented as intentional deferral to Phase 4 ECO classification; field accepts null per D-05 schema; no data flow needed until Phase 4 |

No blocking or warning-level anti-patterns found.

### Human Verification Required

#### 1. Live Matchmaker Scheduling

**Test:** Query `/status` endpoint on the deployed matchmaker pod:
`kubectl exec -n chess-services deploy/matchmaker -- curl -s http://localhost:8000/status`
**Expected:** JSON with `status: running`, `engines: 5`, `total_games > 0`
**Why human:** Requires running K8s cluster with deployed services

#### 2. PostgreSQL Game Data

**Test:** Query PostgreSQL for games and moves:
`kubectl exec -n chess-infra chess-db-1 -- psql -U app -c "SELECT white, black, result, termination, move_count FROM games ORDER BY completed_at DESC LIMIT 5;"`
`kubectl exec -n chess-infra chess-db-1 -- psql -U app -c "SELECT move_san, eval_cp, depth FROM moves LIMIT 10;"`
**Expected:** Games with valid chess results; moves with valid SAN notation and eval_cp values
**Why human:** Requires live K8s cluster — Plan 04 SUMMARY documents prior verification evidence (7+ games, 674+ moves) before Docker daemon outage

#### 3. Elasticsearch Sync

**Test:** Query ES for synced game documents:
`kubectl exec -n chess-infra chess-es-default-0 -- curl -s http://localhost:9200/chess-games/_count`
**Expected:** Document count > 0 with white, black, result, avg_eval_cp fields
**Why human:** Requires live ES cluster — Plan 04 SUMMARY documents 9+ documents synced

### Gaps Summary

No gaps found. All observable truths verified, all artifacts exist and are substantive and wired, all data flows are connected, all 9 requirements are satisfied.

The only human verification items are for live K8s deployment confirmation, which was previously documented in Plan 04 SUMMARY (22+ games played, 674+ moves stored, 9+ ES documents synced) before a Docker daemon outage during the final verification step. The code-level evidence for all requirements is complete.

---

_Verified: 2026-04-04T13:30:00Z_
_Verifier: Claude (gsd-verifier)_
