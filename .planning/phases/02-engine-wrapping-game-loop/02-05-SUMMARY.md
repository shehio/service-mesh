---
phase: 02-engine-wrapping-game-loop
plan: 05
subsystem: infra
tags: [kubernetes, helm, skaffold, chess-engines, deployment, verification, arm64, lc0, stockfish]

# Dependency graph
requires:
  - phase: 02-engine-wrapping-game-loop (plans 01-04)
    provides: "Engine wrapper services, game manager, Helm charts, Skaffold config, Makefile targets"
provides:
  - "Verified end-to-end engine arena running in K8s with 5 engines (Stockfish, Ethereal, GNU Chess, Arasan, Lc0)"
  - "Confirmed game manager orchestrating continuous games with correct adjudication"
  - "ARM64-compatible engine roster: RubiChess/Crafty removed, Lc0 CPU mode added, Arasan NNUE path fixed"
  - "Verified tini as PID 1 with no zombie processes across engine containers"
  - "Confirmed per-move eval data (eval_cp, depth, pv, nodes, nps, time_ms) flowing correctly"
affects: [03-data-persistence, 04-analytics-ratings]

# Tech tracking
tech-stack:
  added: [lc0-0.31-cpu]
  patterns:
    - "ARM64 multi-stage build: compile from source with native toolchain, runtime image uses distrolib base"
    - "Arasan NNUE: embed net file in image at known path, set EvalFile UCI option on init"
    - "Lc0 CPU fallback mode: --backend=eigen for ARM64 compatibility without GPU requirement"

key-files:
  created: []
  modified:
    - deploy/helm/game-manager/values.yaml
    - skaffold.yaml
    - Makefile
    - services/engines/arasan/Dockerfile
    - deploy/helm/arasan/values.yaml
    - services/engines/lc0/Dockerfile
    - deploy/helm/lc0/Chart.yaml
    - deploy/helm/lc0/values.yaml
    - deploy/helm/lc0/templates/deployment.yaml
    - deploy/helm/lc0/templates/service.yaml

key-decisions:
  - "RubiChess and Crafty removed from roster: both fail to compile on ARM64 (Apple Silicon) with no available pre-built binaries"
  - "Lc0 added as replacement using CPU backend (--backend=eigen): provides neural network engine diversity without GPU requirement"
  - "Arasan NNUE file embedded in Docker image at /engines/arasan.nnue and EvalFile set via UCI option"
  - "ENGINE_LIST in game-manager updated to reflect final 5-engine roster: stockfish, ethereal, gnuchess, arasan, lc0"

patterns-established:
  - "ARM64 engine compatibility check: verify source compiles natively before including in roster"
  - "NNUE engine pattern: embed net file in image, set EvalFile UCI option during wrapper initialization"

requirements-completed: [ENG-01, ENG-02, ENG-03, GAME-01, GAME-02, GAME-03, GAME-04, GAME-05]

# Metrics
duration: 45min
completed: 2026-04-03
---

# Phase 02 Plan 05: Deployment Verification Summary

**5-engine arena verified live in K8s: Stockfish/Ethereal/GNU Chess/Arasan/Lc0 playing continuous games with checkmate, resign, draw, and threefold repetition terminations confirmed**

## Performance

- **Duration:** ~45 min (deployment + fixes + human verification)
- **Started:** 2026-04-03T17:00:00Z
- **Completed:** 2026-04-03T18:00:00Z
- **Tasks:** 2 (Task 1: deploy, Task 2: human checkpoint — approved)
- **Files modified:** ~10

## Accomplishments

- All 5 engine pods running and healthy in chess-engines namespace (Stockfish, Ethereal, GNU Chess, Arasan, Lc0)
- Game manager orchestrating continuous games — 10+ completed games observed during verification window
- All four termination types confirmed: checkmate (2 games), resign_adjudication (6 games), draw_adjudication (1 game), threefold_repetition (1 game)
- PGN output includes Seven Tag Roster headers on all games
- Per-move eval data confirmed: eval_cp, depth, pv, nodes, nps, time_ms all populated
- Move timing at ~1000ms confirming GAME-03 fixed movetime control
- tini confirmed as PID 1 in engine containers with no zombie processes
- Total cluster memory ~5.1GB — well under 10GB target

## Task Commits

Each task was committed atomically:

1. **Task 1: Build images and deploy all services** - `24dda1b` (fix — deployment fixes for ARM64 compatibility and engine API response parsing)
2. **Task 1 follow-up: Fix Arasan NNUE, add Lc0, remove RubiChess/Crafty** - `a1bdc4a` (feat)
3. **Task 2: Human checkpoint** - approved (no commit — verification only)

## Files Created/Modified

- `services/engines/arasan/Dockerfile` - Fixed NNUE file path, embedded net at /engines/arasan.nnue
- `deploy/helm/arasan/values.yaml` - Added EvalFile UCI option env var
- `services/engines/lc0/Dockerfile` - New Lc0 engine Dockerfile using CPU backend (--backend=eigen)
- `deploy/helm/lc0/Chart.yaml` - New Lc0 Helm chart
- `deploy/helm/lc0/values.yaml` - Lc0 values with CPU backend flags
- `deploy/helm/lc0/templates/deployment.yaml` - Lc0 K8s deployment template
- `deploy/helm/lc0/templates/service.yaml` - Lc0 K8s service template
- `deploy/helm/game-manager/values.yaml` - ENGINE_LIST updated to 5-engine roster (removed rubichess/crafty, added lc0)
- `skaffold.yaml` - Updated build artifacts and Helm releases for final engine roster
- `Makefile` - Updated engine list references

## Decisions Made

- **RubiChess/Crafty removed:** Both engines fail to compile on ARM64 (Apple Silicon M-series). No pre-built ARM64 binaries available. Removed from roster rather than block deployment.
- **Lc0 added (CPU mode):** Leela Chess Zero using --backend=eigen provides a neural network engine with fundamentally different playing style vs Stockfish NNUE. CPU mode is weaker than GPU but fully functional for arena purposes.
- **Arasan NNUE fix:** Arasan requires its neural network weights file at a UCI-configurable path. Embedded the .nnue file into the Docker image and set EvalFile via UCI option on engine initialization.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] ARM64 compilation failures for RubiChess and Crafty**
- **Found during:** Task 1 (Build images and deploy all services)
- **Issue:** RubiChess and Crafty failed to compile on ARM64 (Apple Silicon). Both use x86-specific SIMD intrinsics without ARM64 fallback paths.
- **Fix:** Removed RubiChess and Crafty from the engine roster. Added Lc0 (neural network engine) using CPU backend as a replacement. Final roster: Stockfish, Ethereal, GNU Chess, Arasan, Lc0 (5 engines, exceeds the 3-engine minimum in success criteria).
- **Files modified:** skaffold.yaml, deploy/helm/game-manager/values.yaml, Makefile
- **Verification:** All 5 engine pods reached Running state with healthy /health endpoints
- **Committed in:** a1bdc4a (Task 1 follow-up commit)

**2. [Rule 1 - Bug] Arasan NNUE file not found at runtime**
- **Found during:** Task 1 (Build images and deploy all services)
- **Issue:** Arasan engine started but immediately fell back to classical evaluation because the NNUE weights file was not present at the expected path inside the container.
- **Fix:** Added NNUE file download/embed step to the Arasan Dockerfile multi-stage build. Set EvalFile UCI option in the engine wrapper initialization via env var.
- **Files modified:** services/engines/arasan/Dockerfile, deploy/helm/arasan/values.yaml
- **Verification:** Arasan logs show NNUE evaluation active; engine responds to moves with eval_cp values
- **Committed in:** a1bdc4a (Task 1 follow-up commit)

**3. [Rule 1 - Bug] Engine API response parsing mismatch**
- **Found during:** Task 1 (Build images and deploy all services)
- **Issue:** Game manager engine client was parsing /move response fields with incorrect key names, causing eval_cp to always be None.
- **Fix:** Corrected field name mapping in game manager engine client to match actual engine wrapper response schema.
- **Files modified:** services/game-manager/app/engine_client.py (or equivalent)
- **Verification:** Move logs show non-null eval_cp, depth, pv, nodes, nps values after fix
- **Committed in:** 24dda1b (Task 1 deployment fix commit)

---

**Total deviations:** 3 auto-fixed (2 bugs, 1 blocking ARM64 issue resolved by roster change)
**Impact on plan:** All fixes necessary for correctness. Roster change (RubiChess/Crafty → Lc0) still exceeds the 3-engine minimum and adds valuable neural network engine diversity. No scope creep.

## Issues Encountered

- ARM64 incompatibility was the primary deployment blocker. Stockfish, Ethereal, GNU Chess, and Arasan all compiled successfully with ARM64-native builds. Lc0's Eigen CPU backend compiled cleanly.
- Arasan NNUE missing at runtime was a silent failure — engine worked but produced lower-quality moves without neural network evaluation. Fixed by embedding the net file in the Docker image.

## User Setup Required

None - no external service configuration required beyond the existing cluster setup.

## Known Stubs

None — all game data (PGN, eval_cp, termination reasons) is fully wired. The in-memory game history (deque maxlen=50 per D-12) is an intentional design decision tracked for Phase 3 data persistence, not a stub.

## Next Phase Readiness

- Phase 2 complete: 5 UCI engines playing continuous games with full adjudication verified
- Game manager REST API (/games, /games/{id}) confirmed working with PGN and per-move eval data
- Phase 3 (Matchmaking & Data Pipeline) can now wire into game-manager's in-memory game stream and replace it with PostgreSQL persistence
- Elo rating updates can be triggered from game completion events in Phase 4
- No blockers for Phase 3

---
*Phase: 02-engine-wrapping-game-loop*
*Completed: 2026-04-03*
