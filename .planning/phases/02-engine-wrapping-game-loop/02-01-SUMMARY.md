---
phase: 02-engine-wrapping-game-loop
plan: 01
subsystem: engine
tags: [python-chess, fastapi, uci, docker, stockfish, ethereal, gnuchess, arasan, rubichess, crafty, tini]

# Dependency graph
requires:
  - phase: 01-foundation-infrastructure
    provides: Docker multi-stage build pattern, non-root UID 1001, k3d registry
provides:
  - Shared engine wrapper FastAPI service (models, engine manager, REST endpoints)
  - 6 multi-stage Dockerfiles building UCI engines from source
  - Engine API contract (POST /move, GET /health, GET /info)
  - EngineManager class for UCI lifecycle management
affects: [02-02, 02-03, 02-04, 02-05, game-manager, matchmaker, analyzer]

# Tech tracking
tech-stack:
  added: [python-chess 1.11.x, fastapi, pydantic v2, tini]
  patterns: [run_in_executor for blocking UCI calls, 3-stage Docker build, UCI wrapper script for non-UCI engines]

key-files:
  created:
    - services/engine-wrapper/src/main.py
    - services/engine-wrapper/src/engine.py
    - services/engine-wrapper/src/models.py
    - services/engine-wrapper/src/__init__.py
    - services/engine-wrapper/pyproject.toml
    - services/engine-wrapper/Dockerfile.stockfish
    - services/engine-wrapper/Dockerfile.ethereal
    - services/engine-wrapper/Dockerfile.gnuchess
    - services/engine-wrapper/Dockerfile.arasan
    - services/engine-wrapper/Dockerfile.rubichess
    - services/engine-wrapper/Dockerfile.crafty
  modified: []

key-decisions:
  - "Used run_in_executor (Option A) for async-safe UCI analysis -- SimpleEngine is thread-safe, avoids async protocol complexity"
  - "3-stage Docker builds: engine-builder + python-builder + runtime for minimal image size"
  - "GNU Chess UCI wrapper script created in builder stage with chmod +x, copied to runtime"
  - "Engine name/version parsed from UCI id string by splitting on last space"

patterns-established:
  - "Engine wrapper pattern: shared Python codebase, per-engine Dockerfile, ENV-based configuration"
  - "run_in_executor pattern: all blocking chess.engine calls wrapped for FastAPI async safety"
  - "tini as ENTRYPOINT for signal forwarding in all engine containers"

requirements-completed: [ENG-01, ENG-02, ENG-03, ENG-04]

# Metrics
duration: 4min
completed: 2026-04-03
---

# Phase 2 Plan 1: Engine Wrapper & Dockerfiles Summary

**Shared FastAPI + python-chess UCI wrapper service with 6 multi-stage Dockerfiles building Stockfish, Ethereal, GNU Chess, Arasan, RubiChess, and Crafty from source**

## Performance

- **Duration:** 4 min
- **Started:** 2026-04-03T16:25:55Z
- **Completed:** 2026-04-03T16:29:42Z
- **Tasks:** 2
- **Files modified:** 11

## Accomplishments
- Shared engine wrapper with Pydantic v2 models, EngineManager lifecycle class, and FastAPI REST endpoints
- All UCI analysis calls wrapped with run_in_executor to keep FastAPI event loop non-blocking
- 6 multi-stage Dockerfiles (engine-builder + python-builder + runtime) with tini for SIGTERM forwarding
- GNU Chess UCI wrapper script for xboard-to-UCI protocol bridging

## Task Commits

Each task was committed atomically:

1. **Task 1: Create shared engine wrapper Python service** - `6792168` (feat)
2. **Task 2: Create Dockerfiles for all 6 UCI engines** - `569be61` (feat)

## Files Created/Modified
- `services/engine-wrapper/src/models.py` - Pydantic v2 request/response models (MoveRequest, MoveResponse, HealthResponse, InfoResponse)
- `services/engine-wrapper/src/engine.py` - EngineManager: UCI lifecycle, async-safe analysis via run_in_executor, ENGINE_OPTIONS config
- `services/engine-wrapper/src/main.py` - FastAPI app with POST /move, GET /health, GET /info endpoints and lifespan management
- `services/engine-wrapper/src/__init__.py` - Package init
- `services/engine-wrapper/pyproject.toml` - Dependencies: fastapi, uvicorn, python-chess
- `services/engine-wrapper/Dockerfile.stockfish` - Stockfish 18 from sf_18 tag, x86-64-modern
- `services/engine-wrapper/Dockerfile.ethereal` - Ethereal from source
- `services/engine-wrapper/Dockerfile.gnuchess` - GNU Chess 6.2.9 with UCI wrapper script
- `services/engine-wrapper/Dockerfile.arasan` - Arasan with dynamic binary detection
- `services/engine-wrapper/Dockerfile.rubichess` - RubiChess from source
- `services/engine-wrapper/Dockerfile.crafty` - Crafty 25 with unix-gcc target

## Decisions Made
- Used run_in_executor (Option A) over async protocol (Option B) for UCI analysis wrapping -- SimpleEngine is thread-safe, well-documented, and avoids the less-documented UciProtocol API surface
- 3-stage Docker build pattern (engine-builder + python-builder + runtime) to keep images minimal while supporting complex engine compilation
- GNU Chess UCI adapter via shell wrapper script (`gnuchess --uci`) -- simplest approach since GNU Chess supports UCI via command-line flag
- Engine name/version extraction splits UCI id on last space, falling back to "unknown" version when no version number is present

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Known Stubs

None - all endpoints are fully wired to the EngineManager with real UCI engine communication.

## Next Phase Readiness
- Engine wrapper service ready for Helm chart creation (02-02) and Skaffold integration
- POST /move contract established for game manager service to consume
- All 6 Dockerfiles ready for k3d local registry builds
- ENGINE_PATH, ENGINE_NAME, ENGINE_OPTIONS env vars ready for Helm values configuration

## Self-Check: PASSED

All 11 created files verified present. Both task commits (6792168, 569be61) verified in git log.

---
*Phase: 02-engine-wrapping-game-loop*
*Completed: 2026-04-03*
