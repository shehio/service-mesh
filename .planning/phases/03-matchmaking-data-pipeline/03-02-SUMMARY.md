---
phase: 03-matchmaking-data-pipeline
plan: 02
subsystem: database
tags: [sqlalchemy, asyncpg, alembic, elasticsearch, postgresql, persistence, async]

# Dependency graph
requires:
  - phase: 02-engine-wrapping-game-loop
    provides: GameState/MoveRecord Pydantic models and GameRunner game loop
provides:
  - SQLAlchemy async ORM models (GameModel, MoveModel) matching D-05 schema
  - Async engine factory with asyncpg driver
  - Alembic async migration environment for schema management
  - ESSyncWorker background queue with exponential backoff retry
  - persist_game() function (PG commit then ES enqueue)
  - GAMES_INDEX_MAPPING for chess-games ES index
affects: [03-matchmaking-data-pipeline, 04-analysis-rating, 05-api-dashboard]

# Tech tracking
tech-stack:
  added: [sqlalchemy-asyncio, asyncpg, alembic, elasticsearch-async, pydantic-settings, pytest-asyncio]
  patterns: [async-orm-session-factory, queue-based-es-sync, single-transaction-batch-persist]

key-files:
  created:
    - services/matchmaker/src/db/models.py
    - services/matchmaker/src/db/engine.py
    - services/matchmaker/src/db/session.py
    - services/matchmaker/src/es/indexer.py
    - services/matchmaker/src/es/mapping.py
    - services/matchmaker/src/es/client.py
    - services/matchmaker/src/persistence.py
    - services/matchmaker/alembic/env.py
    - services/matchmaker/alembic.ini
    - services/matchmaker/pyproject.toml
    - services/matchmaker/tests/test_persistence.py
    - services/matchmaker/tests/test_es_sync.py
  modified:
    - .gitignore

key-decisions:
  - "expire_on_commit=False in session factory prevents DetachedInstanceError after commit"
  - "MagicMock for session.add (sync) + AsyncMock for session.commit (async) avoids coroutine warnings in tests"
  - "datetime.now(timezone.utc) instead of deprecated datetime.utcnow() for timestamp parsing"

patterns-established:
  - "Async session factory pattern: create_db_engine() + create_session_factory() with expire_on_commit=False"
  - "PG-first persistence: persist_game() commits PG then enqueues ES (never dual-write)"
  - "ES sync worker: asyncio.Queue with exponential backoff (2^attempt) and max_retries drop"
  - "Duck-typed test fixtures: SimpleNamespace instead of importing production models for unit tests"

requirements-completed: [DATA-01, DATA-02, DATA-03, DATA-04]

# Metrics
duration: 10min
completed: 2026-04-04
---

# Phase 03 Plan 02: Data Pipeline Summary

**SQLAlchemy async ORM models (games + moves) with Alembic migrations, transactional persistence to PostgreSQL, and background ES sync worker with retry queue**

## Performance

- **Duration:** 10 min
- **Started:** 2026-04-04T10:58:06Z
- **Completed:** 2026-04-04T11:08:44Z
- **Tasks:** 2
- **Files modified:** 20

## Accomplishments
- GameModel and MoveModel ORM classes matching D-05 normalized schema exactly (UUID PK, JSONB time_control, BigInteger nodes/nps)
- Async Alembic migration environment with target_metadata from Base for autogenerate support
- persist_game() writes game + all moves in single PG transaction, then enqueues ES document (PG source of truth per D-04)
- ESSyncWorker with asyncio.Queue, exponential backoff retry, and graceful drop after max_retries
- 10 unit tests covering persistence correctness and ES worker behavior (all passing)

## Task Commits

Each task was committed atomically:

1. **Task 1: Create SQLAlchemy ORM models, async engine, and Alembic setup** - `5d8aa45` (feat)
2. **Task 2: Create ES sync worker, persistence layer, and data pipeline tests** - `8682bb0` (feat)

## Files Created/Modified
- `services/matchmaker/src/db/models.py` - SQLAlchemy ORM models for games and moves tables
- `services/matchmaker/src/db/engine.py` - Async engine factory with asyncpg and connection pool config
- `services/matchmaker/src/db/session.py` - FastAPI dependency for async database sessions
- `services/matchmaker/src/db/__init__.py` - DB package exports
- `services/matchmaker/src/es/indexer.py` - Background ES sync worker with asyncio.Queue and retry
- `services/matchmaker/src/es/mapping.py` - Elasticsearch index mapping for chess-games
- `services/matchmaker/src/es/client.py` - AsyncElasticsearch client factory
- `services/matchmaker/src/es/__init__.py` - ES package exports
- `services/matchmaker/src/persistence.py` - persist_game() function (PG write + ES enqueue)
- `services/matchmaker/alembic/env.py` - Async Alembic migration environment
- `services/matchmaker/alembic/script.py.mako` - Standard migration template
- `services/matchmaker/alembic.ini` - Alembic configuration with asyncpg URL
- `services/matchmaker/alembic/versions/.gitkeep` - Empty versions directory marker
- `services/matchmaker/pyproject.toml` - Matchmaker service dependencies
- `services/matchmaker/tests/test_persistence.py` - 5 tests for game persistence
- `services/matchmaker/tests/test_es_sync.py` - 5 tests for ES sync worker
- `.gitignore` - Added Python entries (__pycache__, .venv, *.egg-info)

## Decisions Made
- Used `expire_on_commit=False` in async session factory to prevent DetachedInstanceError when accessing model attributes after commit (Research Pitfall 3)
- Used `MagicMock` for synchronous `session.add()` and `AsyncMock` for async `session.commit()` to avoid "coroutine never awaited" warnings in tests
- Used `datetime.now(timezone.utc)` instead of deprecated `datetime.utcnow()` for timestamp fallback parsing
- Created `pyproject.toml` with all matchmaker dependencies (sqlalchemy[asyncio], asyncpg, alembic, elasticsearch[async], pydantic-settings) as blocking dependency for verification

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Created pyproject.toml and installed dependencies**
- **Found during:** Task 1 (verification)
- **Issue:** SQLAlchemy and other dependencies not installed; imports fail without them
- **Fix:** Created pyproject.toml with all matchmaker dependencies, created venv with uv, installed packages
- **Files modified:** services/matchmaker/pyproject.toml
- **Verification:** All imports succeed
- **Committed in:** 5d8aa45 (Task 1 commit)

**2. [Rule 1 - Bug] Fixed test_es_worker_stop race condition**
- **Found during:** Task 2 (test verification)
- **Issue:** Test asserted `_running is True` immediately after `create_task()` without yielding, before the worker loop set the flag
- **Fix:** Added `await asyncio.sleep(0.1)` to yield control to the task before assertion
- **Files modified:** services/matchmaker/tests/test_es_sync.py
- **Verification:** Test passes consistently
- **Committed in:** 8682bb0 (Task 2 commit)

**3. [Rule 1 - Bug] Fixed session mock coroutine warnings**
- **Found during:** Task 2 (test verification)
- **Issue:** AsyncMock makes session.add() a coroutine mock, but the real method is synchronous, causing "coroutine never awaited" warnings
- **Fix:** Used MagicMock for session with only commit as AsyncMock
- **Files modified:** services/matchmaker/tests/test_persistence.py
- **Verification:** Tests pass without warnings
- **Committed in:** 8682bb0 (Task 2 commit)

**4. [Rule 3 - Blocking] Added Python patterns to .gitignore**
- **Found during:** Task 2 (commit)
- **Issue:** __pycache__, .venv, and *.egg-info directories would be committed as untracked files
- **Fix:** Added standard Python gitignore entries
- **Files modified:** .gitignore
- **Verification:** git status clean of generated files
- **Committed in:** 8682bb0 (Task 2 commit)

---

**Total deviations:** 4 auto-fixed (2 bugs, 2 blocking)
**Impact on plan:** All auto-fixes necessary for correctness and clean operation. No scope creep.

## Issues Encountered
None beyond the auto-fixed deviations above.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- ORM models and persistence layer ready for matchmaker scheduler to call persist_game() after each completed game
- ES sync worker ready to be started as background task in matchmaker lifespan
- Alembic configured for migration autogeneration once PostgreSQL is accessible
- All data pipeline requirements (DATA-01 through DATA-04) satisfied with unit tests

## Self-Check: PASSED

- All 13 created files verified present on disk
- Commit 5d8aa45 (Task 1) verified in git log
- Commit 8682bb0 (Task 2) verified in git log
- 10/10 pytest tests passing

---
*Phase: 03-matchmaking-data-pipeline*
*Completed: 2026-04-04*
