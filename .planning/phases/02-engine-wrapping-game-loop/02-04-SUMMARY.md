---
phase: 02-engine-wrapping-game-loop
plan: 04
subsystem: infra
tags: [helm, skaffold, k3d, kubernetes, makefile, deployment]

# Dependency graph
requires:
  - phase: 01-foundation-infrastructure
    provides: "chess-common library chart, k3d registry, namespaces, skaffold base config"
  - phase: 02-engine-wrapping-game-loop (plans 01, 02)
    provides: "Engine wrapper service code, Dockerfiles, game manager service code"
provides:
  - "Game manager Helm chart with ENGINE_LIST and adjudication env vars"
  - "Skaffold config building all 8 images (test-service + 6 engines + game-manager)"
  - "Engine-specific Helm charts (stockfish, ethereal, gnuchess, arasan, rubichess, crafty)"
  - "Makefile targets for engine and game management workflows"
affects: [03-data-persistence, 04-analytics-ratings]

# Tech tracking
tech-stack:
  added: []
  patterns: ["Per-engine Helm chart consuming chess-common library chart", "Skaffold dual-hostname registry pattern (push vs pull)", "Shared engine-wrapper build context with per-engine Dockerfiles"]

key-files:
  created:
    - deploy/helm/game-manager/Chart.yaml
    - deploy/helm/game-manager/values.yaml
    - deploy/helm/game-manager/templates/deployment.yaml
    - deploy/helm/game-manager/templates/service.yaml
    - deploy/helm/stockfish/Chart.yaml
    - deploy/helm/stockfish/values.yaml
    - deploy/helm/ethereal/Chart.yaml
    - deploy/helm/ethereal/values.yaml
    - deploy/helm/gnuchess/Chart.yaml
    - deploy/helm/gnuchess/values.yaml
    - deploy/helm/arasan/Chart.yaml
    - deploy/helm/arasan/values.yaml
    - deploy/helm/rubichess/Chart.yaml
    - deploy/helm/rubichess/values.yaml
    - deploy/helm/crafty/Chart.yaml
    - deploy/helm/crafty/values.yaml
  modified:
    - skaffold.yaml
    - Makefile

key-decisions:
  - "ENGINE_LIST uses full Kubernetes DNS names ({engine}.chess-engines.svc.cluster.local:8000) for cross-namespace resolution"
  - "All adjudication thresholds (draw/resign) exposed as env vars with sensible defaults from D-13/D-14"
  - "Engine Helm charts created alongside Skaffold config for consistent deployment"

patterns-established:
  - "Engine Helm chart pattern: Chart.yaml depends on chess-common, templates delegate to chess-common, values.yaml sets image/resources/env"
  - "Skaffold registry pattern: build pushes to registry.localhost:5050, Helm values pull from k3d-chess-registry:5050"
  - "Makefile engine workflow: engine-logs, engine-status for per-engine debugging; deploy-engines for full stack deployment"

requirements-completed: [ENG-01, GAME-01]

# Metrics
duration: 2min
completed: 2026-04-03
---

# Phase 02 Plan 04: Helm Charts, Skaffold Config, and Makefile Targets Summary

**Game manager Helm chart with 6-engine ENGINE_LIST, Skaffold building all 8 images with dual-hostname registry, and Makefile engine workflow targets**

## Performance

- **Duration:** 2 min
- **Started:** 2026-04-03T16:43:43Z
- **Completed:** 2026-04-03T16:44:59Z
- **Tasks:** 2
- **Files modified:** 35

## Accomplishments
- Game manager Helm chart created with ENGINE_LIST referencing all 6 engine DNS names and configurable adjudication thresholds
- Skaffold config updated with 8 build artifacts (test-service + 6 engines + game-manager) and 8 Helm releases deploying to correct namespaces
- Engine-specific Helm charts created for all 6 engines (stockfish, ethereal, gnuchess, arasan, rubichess, crafty)
- Makefile extended with engine-logs, game-logs, engine-status, game-status, deploy-engines, and helm-deps targets

## Task Commits

Each task was committed atomically:

1. **Task 1: Create game manager Helm chart** - `1f31927` (feat)
2. **Task 2: Update Skaffold config and Makefile for all services** - `6f39668` (feat)

## Files Created/Modified
- `deploy/helm/game-manager/Chart.yaml` - Helm chart depending on chess-common library
- `deploy/helm/game-manager/values.yaml` - Image, resources, probes, ENGINE_LIST with all 6 engines, adjudication env vars
- `deploy/helm/game-manager/templates/deployment.yaml` - Delegates to chess-common.deployment
- `deploy/helm/game-manager/templates/service.yaml` - Delegates to chess-common.service
- `deploy/helm/{stockfish,ethereal,gnuchess,arasan,rubichess,crafty}/Chart.yaml` - Per-engine Helm charts
- `deploy/helm/{stockfish,ethereal,gnuchess,arasan,rubichess,crafty}/values.yaml` - Per-engine values
- `deploy/helm/{stockfish,ethereal,gnuchess,arasan,rubichess,crafty}/templates/` - Per-engine deployment and service templates
- `skaffold.yaml` - 8 build artifacts and 8 Helm releases with dual-hostname registry comments
- `Makefile` - 6 new targets for engine/game workflow

## Decisions Made
- ENGINE_LIST uses full Kubernetes DNS names (e.g., stockfish.chess-engines.svc.cluster.local:8000) for reliable cross-namespace service discovery
- All adjudication thresholds (DRAW_SCORE_THRESHOLD, DRAW_MOVE_COUNT, DRAW_MIN_MOVE, RESIGN_SCORE_THRESHOLD, RESIGN_MOVE_COUNT, RESIGN_MIN_MOVE) exposed as env vars per D-15
- Engine Helm charts created in the same commit as Skaffold config to ensure deployment consistency

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## User Setup Required
None - no external service configuration required.

## Known Stubs
None - all values are production-ready defaults wired through Helm values and env vars.

## Next Phase Readiness
- All 7 services (6 engines + game manager) can be built and deployed via `skaffold run`
- Helm dependency update available via `make helm-deps`
- Engine debugging available via `make engine-logs ENGINE=stockfish` and `make engine-status`
- Game monitoring available via `make game-logs` and `make game-status`
- Ready for Phase 3 data persistence integration (game manager currently uses in-memory storage)

## Self-Check: PASSED

All 6 key files verified present on disk. Both task commits (1f31927, 6f39668) verified in git log.

---
*Phase: 02-engine-wrapping-game-loop*
*Completed: 2026-04-03*
