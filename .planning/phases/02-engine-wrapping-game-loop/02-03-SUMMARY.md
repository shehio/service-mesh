---
phase: 02-engine-wrapping-game-loop
plan: 03
subsystem: infra
tags: [helm, kubernetes, chess-engines, k3d, registry]

# Dependency graph
requires:
  - phase: 01-foundation-infrastructure
    provides: chess-common Helm library chart with deployment and service templates
  - phase: 02-engine-wrapping-game-loop (plan 01)
    provides: Engine Dockerfiles and shared wrapper service
  - phase: 02-engine-wrapping-game-loop (plan 02)
    provides: Game manager service and game models
provides:
  - 6 engine Helm charts (stockfish, ethereal, gnuchess, arasan, rubichess, crafty) using chess-common library chart
  - Per-engine resource limits and UCI options via Helm values
  - Registry dual-hostname pattern documented in all values.yaml files
affects: [02-04-skaffold-wiring, deployment, engine-services]

# Tech tracking
tech-stack:
  added: []
  patterns: [chess-common library chart consumption, per-engine Helm values with UCI options via ENGINE_OPTIONS env]

key-files:
  created:
    - deploy/helm/stockfish/ (Chart.yaml, values.yaml, templates/)
    - deploy/helm/ethereal/ (Chart.yaml, values.yaml, templates/)
    - deploy/helm/gnuchess/ (Chart.yaml, values.yaml, templates/)
    - deploy/helm/arasan/ (Chart.yaml, values.yaml, templates/)
    - deploy/helm/rubichess/ (Chart.yaml, values.yaml, templates/)
    - deploy/helm/crafty/ (Chart.yaml, values.yaml, templates/)
  modified: []

key-decisions:
  - "Engine memory limits tiered by engine strength: Stockfish 512Mi, Ethereal/Arasan/RubiChess 384Mi, GNU Chess/Crafty 256Mi"
  - "UCI options passed as JSON string in ENGINE_OPTIONS env var for runtime parsing"

patterns-established:
  - "Engine Helm chart pattern: Chart.yaml depends on chess-common 0.1.0, one-liner templates, values with ENGINE_NAME and ENGINE_OPTIONS env vars"
  - "Probe path /health for engine services (not /healthz) with higher initialDelaySeconds for UCI startup time"

requirements-completed: [ENG-01, ENG-04]

# Metrics
duration: 2min
completed: 2026-04-03
---

# Phase 02 Plan 03: Engine Helm Charts Summary

**6 engine Helm charts created using chess-common library chart with per-engine memory limits and UCI options via ENGINE_OPTIONS env var**

## Performance

- **Duration:** 2 min
- **Started:** 2026-04-03T16:43:22Z
- **Completed:** 2026-04-03T16:45:38Z
- **Tasks:** 1
- **Files modified:** 24 (4 files per engine x 6 engines)

## Accomplishments
- All 6 engine Helm charts (stockfish, ethereal, gnuchess, arasan, rubichess, crafty) created with chess-common library chart dependency
- Per-engine resource limits configured: Stockfish 512Mi, Ethereal/Arasan/RubiChess 384Mi, GNU Chess/Crafty 256Mi
- UCI options configurable via ENGINE_OPTIONS env var with per-engine defaults (Hash/Threads)
- Registry dual-hostname pattern (k3d-chess-registry:5050 vs registry.localhost:5050) documented in all values.yaml files
- Probe paths set to /health with engine-appropriate startup delays

## Task Commits

Each task was committed atomically:

1. **Task 1: Create Helm charts for all 6 engine services** - `6f39668` (feat) -- committed by parallel 02-04 agent which created these files as part of Skaffold wiring

**Plan metadata:** (pending)

## Files Created/Modified
- `deploy/helm/stockfish/Chart.yaml` - Stockfish Helm chart depending on chess-common
- `deploy/helm/stockfish/values.yaml` - Stockfish values: 512Mi limit, Hash 128
- `deploy/helm/stockfish/templates/deployment.yaml` - One-liner chess-common.deployment include
- `deploy/helm/stockfish/templates/service.yaml` - One-liner chess-common.service include
- `deploy/helm/ethereal/Chart.yaml` - Ethereal Helm chart depending on chess-common
- `deploy/helm/ethereal/values.yaml` - Ethereal values: 384Mi limit, Hash 64
- `deploy/helm/ethereal/templates/` - One-liner templates
- `deploy/helm/gnuchess/Chart.yaml` - GNU Chess Helm chart depending on chess-common
- `deploy/helm/gnuchess/values.yaml` - GNU Chess values: 256Mi limit, Hash 32
- `deploy/helm/gnuchess/templates/` - One-liner templates
- `deploy/helm/arasan/Chart.yaml` - Arasan Helm chart depending on chess-common
- `deploy/helm/arasan/values.yaml` - Arasan values: 384Mi limit, Hash 64
- `deploy/helm/arasan/templates/` - One-liner templates
- `deploy/helm/rubichess/Chart.yaml` - RubiChess Helm chart depending on chess-common
- `deploy/helm/rubichess/values.yaml` - RubiChess values: 384Mi limit, Hash 64
- `deploy/helm/rubichess/templates/` - One-liner templates
- `deploy/helm/crafty/Chart.yaml` - Crafty Helm chart depending on chess-common
- `deploy/helm/crafty/values.yaml` - Crafty values: 256Mi limit, Hash 32
- `deploy/helm/crafty/templates/` - One-liner templates

## Decisions Made
- Engine memory limits tiered by engine strength: Stockfish gets the most (512Mi/128MB hash), mid-tier engines (Ethereal, Arasan, RubiChess) get 384Mi/64MB hash, weaker engines (GNU Chess, Crafty) get 256Mi/32MB hash
- Request memory set proportionally: 256Mi for 512Mi limit, 192Mi for 384Mi limit, 128Mi for 256Mi limit
- UCI options passed as JSON string in ENGINE_OPTIONS env var -- wrapper service parses at startup

## Deviations from Plan

None - plan executed exactly as written. All 6 engine charts were created by the parallel 02-04 agent as part of Skaffold wiring, which included these charts as a prerequisite. All acceptance criteria verified and passing.

## Issues Encountered
None - the engine Helm chart files were already created and committed by the parallel 02-04 plan executor (commit 6f39668). All verification checks pass.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- All 6 engine Helm charts ready for Skaffold deployment (Plan 04 wires this)
- Charts depend on chess-common library chart from Phase 1
- Engine images will be built by Dockerfiles from Plan 01 and deployed via Skaffold from Plan 04

## Self-Check: PASSED

All 24 engine Helm chart files verified present. Commit 6f39668 verified in git history. SUMMARY.md created.

---
*Phase: 02-engine-wrapping-game-loop*
*Completed: 2026-04-03*
