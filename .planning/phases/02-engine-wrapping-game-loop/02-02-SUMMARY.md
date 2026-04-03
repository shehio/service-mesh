---
phase: 02-engine-wrapping-game-loop
plan: 02
subsystem: game-manager
tags: [game-loop, adjudication, chess, fastapi, python-chess]
dependency_graph:
  requires: [engine-wrapper-rest-api]
  provides: [game-orchestration, adjudication-engine, game-rest-api, pgn-generation]
  affects: [matchmaker, game-recorder]
tech_stack:
  added: [python-chess, httpx]
  patterns: [async-game-loop, eval-normalization, score-adjudication, background-task-lifespan]
key_files:
  created:
    - services/game-manager/src/__init__.py
    - services/game-manager/src/models.py
    - services/game-manager/src/adjudication.py
    - services/game-manager/src/game.py
    - services/game-manager/src/main.py
    - services/game-manager/pyproject.toml
    - services/game-manager/Dockerfile
  modified: []
decisions:
  - "Eval normalization locked: all eval_cp values stored in white's perspective (negate black's moves)"
  - "Score adjudication checked after each complete move pair (both white and black have moved)"
  - "Resign adjudication uses latest eval (prefers black's as most recent in pair)"
  - "Simple rotation pairing: all combinations then reversed colors, cycling continuously"
  - "Completed games stored in deque(maxlen=50) for in-memory REST serving"
metrics:
  duration: 5min
  completed: "2026-04-03T16:31:13Z"
  tasks_completed: 2
  tasks_total: 2
  files_created: 7
  files_modified: 0
---

# Phase 02 Plan 02: Game Manager Service with Full Adjudication Summary

Game manager service orchestrating complete chess games between engine services via httpx, with all 9 game-ending conditions handled by AdjudicationEngine, PGN generation via python-chess, and background continuous play loop served through FastAPI REST endpoints.

## What Was Built

### Task 1: Game Models and Adjudication Engine (6792168)

Created Pydantic v2 data models and the complete adjudication system:

- **models.py** (8 model classes): EngineEndpoint, TimeControl, AdjudicationConfig, GameConfig, MoveRecord, GameResult, GameState, GameSummary
- **adjudication.py** (AdjudicationEngine class): Handles all 9 terminal conditions in correct priority order:
  1. Checkmate (definitive)
  2. Stalemate (definitive)
  3. Fivefold repetition (auto-draw)
  4. Seventy-five move rule (auto-draw)
  5. Insufficient material
  6. Threefold repetition (claimed on behalf of engine)
  7. Fifty-move rule (claimed on behalf of engine)
  8. Draw adjudication (score-based, per D-13: 10cp/10moves/after move 40)
  9. Resign adjudication (score-based, per D-14: -500cp/5moves/after move 40)

### Task 2: Game Runner, FastAPI App, and Dockerfile (32bcf61)

Created the game loop orchestrator, REST API, and container packaging:

- **game.py** (GameRunner class): Async game loop that calls engine `/move` endpoints via httpx, validates moves with python-chess, normalizes eval to white's perspective, tracks clocks for classical time control, generates PGN with Seven Tag Roster
- **main.py** (FastAPI app): Background game loop via lifespan/asyncio, REST endpoints (`/health`, `/games`, `/games/{id}`, `/status`), all thresholds configurable via env vars, in-memory game history in deque
- **pyproject.toml**: Dependencies: fastapi, uvicorn, python-chess, httpx
- **Dockerfile**: Multi-stage with uv builder, tini for signals, USER 1001 non-root

## Decisions Made

| Decision | Rationale |
|----------|-----------|
| Eval normalization: negate black's eval_cp | Locked convention: all stored/adjudicated values from white's perspective |
| Score adjudication after move pairs | Both white and black evals needed for accurate draw/resign detection |
| Resign uses latest eval (prefer black's) | Most recent eval in completed pair is most accurate signal |
| Rotation pairing: combinations + reversed | Ensures all engines play each other with both colors before repeating |
| deque(maxlen=50) for history | In-memory per D-12, bounded to prevent unbounded growth |
| Time forfeit as separate termination | Classical time control needs distinct handling from board rules |

## Deviations from Plan

None - plan executed exactly as written.

## Verification Results

- All Python source files parse without syntax errors
- All 9 game-ending conditions present in adjudication.py
- GameRunner uses httpx.AsyncClient to POST to engine /move endpoint
- chess.Board() created and moves validated with is_legal()
- Eval normalization: `-raw_eval_cp` for black moves confirmed
- Draw adjudication defaults: 10cp, 10 moves, after move 40 (D-13)
- Resignation defaults: -500cp, 5 moves, after move 40 (D-14)
- All thresholds configurable via env vars (D-15)
- PGN Seven Tag Roster headers present
- Background game loop via asyncio.create_task in lifespan
- Dockerfile has tini, USER 1001, ENTRYPOINT ["tini", "--"]

## Known Stubs

None. All functionality is fully implemented with real logic. The game manager depends on engine service REST APIs being available at runtime (engine services from Plan 01), but contains no placeholder data or mock implementations.

## Self-Check: PASSED

All 7 created files verified on disk. Both task commits (6792168, 32bcf61) verified in git log.
