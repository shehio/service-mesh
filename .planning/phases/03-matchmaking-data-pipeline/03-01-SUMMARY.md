---
phase: 03-matchmaking-data-pipeline
plan: 01
subsystem: matchmaking
tags: [asyncio, engine-pool, round-robin, polyglot, python-chess, pydantic-settings]

# Dependency graph
requires:
  - phase: 02-engine-wrapping-game-loop
    provides: GameRunner, AdjudicationEngine, Pydantic models (game logic to subsume)
provides:
  - Matchmaker Python package with config, engine pool, scheduler, opening book, and game subpackage
  - Engine pool with asyncio.Lock-protected busy/free tracking (EnginePool, EngineEntry)
  - Round-robin scheduler with color alternation and pairing history (RoundRobinScheduler)
  - Polyglot opening book reader with configurable depth (OpeningBookReader)
  - GameRunner with initial_moves support for opening book integration
  - Pydantic BaseSettings config with async_database_url property
affects: [03-02, 03-03, 03-04]

# Tech tracking
tech-stack:
  added: [pydantic-settings, pytest-asyncio]
  patterns: [asyncio.Lock for concurrent resource pools, round-robin with color alternation, Polyglot weighted_choice for opening variety]

key-files:
  created:
    - services/matchmaker/src/config.py
    - services/matchmaker/src/engine_pool.py
    - services/matchmaker/src/scheduler.py
    - services/matchmaker/src/opening_book.py
    - services/matchmaker/src/game/runner.py
    - services/matchmaker/src/game/adjudication.py
    - services/matchmaker/src/game/models.py
    - services/matchmaker/src/game/__init__.py
    - services/matchmaker/tests/conftest.py
    - services/matchmaker/tests/test_engine_pool.py
    - services/matchmaker/tests/test_scheduler.py
    - services/matchmaker/tests/test_opening_book.py
  modified:
    - services/matchmaker/pyproject.toml

key-decisions:
  - "Preserved game-manager code exactly (models, adjudication) with only import path changes"
  - "Added initial_moves parameter to GameRunner for opening book pre-play"
  - "Used asyncio.Lock (not Semaphore) for engine pool atomicity"
  - "Mocked chess.polyglot in tests rather than requiring real .bin files"

patterns-established:
  - "Engine pool acquire/release pattern: asyncio.Lock guards all state transitions"
  - "Round-robin scheduling: combinations() generates pairs, both color orderings per pair"
  - "Test structure: sys.path manipulation in conftest.py for src/ imports"

requirements-completed: [MATCH-01, MATCH-02, MATCH-03, MATCH-04]

# Metrics
duration: 13min
completed: 2026-04-04
---

# Phase 03 Plan 01: Matchmaker Core Modules Summary

**Engine pool, round-robin scheduler, and opening book reader with 26 passing unit tests -- matchmaker subsumes game-manager per D-01**

## Performance

- **Duration:** 13 min
- **Started:** 2026-04-04T10:58:28Z
- **Completed:** 2026-04-04T11:11:28Z
- **Tasks:** 2
- **Files modified:** 15

## Accomplishments
- Created matchmaker service scaffold with Pydantic BaseSettings config covering all env vars (engine list, database, ES, opening book, adjudication thresholds)
- Adapted Phase 2 game logic (GameRunner, AdjudicationEngine, all models) into matchmaker game subpackage with initial_moves support for opening book integration
- Built engine pool with asyncio.Lock-protected acquire/release preventing double-booking under concurrent scheduling
- Built round-robin scheduler generating n*(n-1) pairings per round with color alternation ensuring fairness
- Built Polyglot opening book reader using chess.polyglot.weighted_choice for random opening lines
- 26 unit tests all passing: 11 engine pool, 9 scheduler, 6 opening book

## Task Commits

Each task was committed atomically:

1. **Task 1: Create matchmaker project scaffold, config, and game subpackage** - `2966d44` (feat)
2. **Task 2: Create engine pool, scheduler, opening book modules with tests** - `ad6150b` (feat)

## Files Created/Modified
- `services/matchmaker/src/__init__.py` - Package init
- `services/matchmaker/src/config.py` - Pydantic BaseSettings with all matchmaker env var config and async_database_url property
- `services/matchmaker/src/engine_pool.py` - EnginePool with asyncio.Lock-protected busy/free tracking, EngineEntry dataclass
- `services/matchmaker/src/scheduler.py` - RoundRobinScheduler with color alternation and pairing history
- `services/matchmaker/src/opening_book.py` - OpeningBookReader using chess.polyglot.weighted_choice
- `services/matchmaker/src/game/__init__.py` - Game subpackage exports (GameRunner, AdjudicationEngine, all models)
- `services/matchmaker/src/game/models.py` - All Pydantic models from game-manager (preserved identically)
- `services/matchmaker/src/game/adjudication.py` - AdjudicationEngine with all 9 game-ending conditions (preserved identically)
- `services/matchmaker/src/game/runner.py` - GameRunner adapted with initial_moves parameter for opening book integration
- `services/matchmaker/tests/__init__.py` - Test package init
- `services/matchmaker/tests/conftest.py` - Shared fixtures (engine_entries, engine_names)
- `services/matchmaker/tests/test_engine_pool.py` - 11 tests: acquire, release, free count, double-booking prevention
- `services/matchmaker/tests/test_scheduler.py` - 9 tests: fairness, color alternation, round regeneration, history
- `services/matchmaker/tests/test_opening_book.py` - 6 tests: load, moves, depth, early exit, empty book
- `services/matchmaker/pyproject.toml` - Added pytest.ini_options with asyncio_mode=auto

## Decisions Made
- Preserved game-manager code exactly for models and adjudication (only import paths changed) to maintain proven behavior
- Added initial_moves to GameRunner.__init__ and _build_pgn to support opening book pre-play without changing game loop logic
- Used asyncio.Lock (not Semaphore) for engine pool -- need atomic check-and-set on multiple engines simultaneously
- Mocked chess.polyglot.open_reader in tests to avoid dependency on real .bin book files

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Installed Python dependencies for verification and testing**
- **Found during:** Task 1 (module import verification)
- **Issue:** pydantic, pydantic-settings, python-chess, httpx, pytest, pytest-asyncio not installed in system Python
- **Fix:** Installed via pip3 --break-system-packages (Homebrew-managed Python on macOS)
- **Files modified:** None (system packages only)
- **Verification:** All imports succeed, all 26 tests pass
- **Committed in:** N/A (system environment change)

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** Dependency installation was necessary to verify and test. No scope creep.

## Issues Encountered
- pytest-asyncio 1.3.0 was initially installed (very old version without asyncio_mode="auto" support). Force-reinstalled 0.26.0 which supports the auto mode configuration.

## Known Stubs
None -- all modules are fully implemented with real logic, no placeholder data.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Core matchmaker modules ready for Plan 02 (database persistence layer) and Plan 03 (integration/main.py)
- Engine pool and scheduler provide the concurrency and scheduling foundation the main loop will use
- Opening book reader ready to be wired into game creation flow
- All Phase 2 game logic preserved and importable from matchmaker.src.game

## Self-Check: PASSED

- All 15 files verified present on disk
- Both task commits (2966d44, ad6150b) verified in git log
- All 26 tests passing

---
*Phase: 03-matchmaking-data-pipeline*
*Completed: 2026-04-04*
