---
phase: 03-matchmaking-data-pipeline
plan: 03
subsystem: matchmaking
tags: [fastapi-lifespan, helm, skaffold, syzygy, docker, kubernetes, deployment]

# Dependency graph
requires:
  - phase: 03-matchmaking-data-pipeline
    provides: Engine pool, scheduler, opening book (Plan 01), DB models, ES sync, persistence (Plan 02)
provides:
  - Matchmaker FastAPI main.py wiring all modules via lifespan (engine pool, scheduler, DB, ES, opening book)
  - Multi-stage Dockerfile with tini, alembic support, non-root user
  - Matchmaker Helm chart with chess-common v0.2.0 library dependency
  - chess-common v0.2.0 with optional volume and volumeMount support
  - Syzygy tablebase volume mounts for all 5 engine Helm charts
  - Updated Skaffold config replacing game-manager with matchmaker
  - k3d bootstrap with host volume mount for Syzygy tablebases
  - Makefile targets for matchmaker logs, status, syzygy download, DB migration
affects: [03-04, 04-analysis-rating, 05-api-dashboard]

# Tech tracking
tech-stack:
  added: []
  patterns: [fastapi-lifespan-wiring, helm-library-chart-volumes, k3d-hostpath-volume-mount, concurrent-asyncio-matchmaking]

key-files:
  created:
    - services/matchmaker/src/main.py
    - services/matchmaker/Dockerfile
    - deploy/helm/matchmaker/Chart.yaml
    - deploy/helm/matchmaker/values.yaml
    - deploy/helm/matchmaker/templates/deployment.yaml
    - deploy/helm/matchmaker/templates/service.yaml
  modified:
    - deploy/helm/chess-common/Chart.yaml
    - deploy/helm/chess-common/templates/_deployment.tpl
    - deploy/helm/stockfish/Chart.yaml
    - deploy/helm/stockfish/values.yaml
    - deploy/helm/ethereal/Chart.yaml
    - deploy/helm/ethereal/values.yaml
    - deploy/helm/gnuchess/Chart.yaml
    - deploy/helm/gnuchess/values.yaml
    - deploy/helm/arasan/Chart.yaml
    - deploy/helm/arasan/values.yaml
    - deploy/helm/lc0/Chart.yaml
    - deploy/helm/lc0/values.yaml
    - deploy/helm/game-manager/Chart.yaml
    - skaffold.yaml
    - scripts/bootstrap.sh
    - Makefile

key-decisions:
  - "GNU Chess SyzygyPath omitted from ENGINE_OPTIONS (xboard protocol, no Syzygy support) but volume still mounted for consistency"
  - "chess-common bumped to v0.2.0 (volume support is a feature addition)"
  - "All engine Chart.yaml files updated to reference chess-common v0.2.0"
  - "game-manager Chart.yaml also updated to chess-common v0.2.0 for compatibility if deployed"
  - "Makefile helm-deps target updated to list current engines (lc0, matchmaker) instead of removed ones (rubichess, crafty, game-manager)"

patterns-established:
  - "Lifespan wiring pattern: Settings -> parse engines -> create DB/ES/book -> create pool/scheduler -> start background tasks -> yield -> cleanup"
  - "Volume support in chess-common: optional .Values.volumes and .Values.volumeMounts blocks"
  - "k3d volume mount pattern: --volume host_path:container_path@all for shared data across nodes"
  - "Concurrent game scheduling: free_count() check -> create_task per pair -> gather all -> sleep"

requirements-completed: [MATCH-01, DATA-05]

# Metrics
duration: 17min
completed: 2026-04-04
---

# Phase 03 Plan 03: Matchmaker Service Wiring and Deployment Summary

**FastAPI matchmaker with lifespan-wired engine pool, DB, and ES -- deployed via Helm/Skaffold with Syzygy tablebase volume mounts on all engine pods**

## Performance

- **Duration:** 17 min
- **Started:** 2026-04-04T11:18:17Z
- **Completed:** 2026-04-04T11:36:05Z
- **Tasks:** 2
- **Files modified:** 22

## Accomplishments
- Created matchmaker main.py wiring all Plan 01 + Plan 02 modules in a FastAPI lifespan: engine pool, round-robin scheduler, opening book, PostgreSQL via async session factory, Elasticsearch sync worker, and concurrent matchmaking loop
- Created multi-stage Dockerfile following established game-manager pattern with tini, non-root user (UID 1001), and added alembic migration support
- Created matchmaker Helm chart with chess-common v0.2.0 dependency, DATABASE_URL from CloudNativePG secret, and all config env vars
- Added volume/volumeMount support to chess-common library chart (v0.2.0) for Syzygy tablebase hosting
- Configured SyzygyPath UCI option and hostPath volume mounts on all 5 engine Helm charts (Stockfish, Ethereal, GNU Chess, Arasan, Lc0)
- Updated Skaffold to build and deploy matchmaker (game-manager fully replaced per D-01)
- Updated k3d bootstrap with --volume flag mapping host Syzygy directory to all cluster nodes
- Added Makefile targets: matchmaker-logs, matchmaker-status, download-syzygy, db-migrate

## Task Commits

Each task was committed atomically:

1. **Task 1: Create main.py, pyproject.toml, and Dockerfile for matchmaker service** - `d55a4b5` (feat)
2. **Task 2: Create Helm chart, update chess-common with volume support, engine Syzygy configs, Skaffold, bootstrap, Makefile** - `1683720` (feat)

## Files Created/Modified
- `services/matchmaker/src/main.py` - FastAPI app with lifespan wiring engine pool, scheduler, DB, ES, opening book, and concurrent matchmaking loop
- `services/matchmaker/Dockerfile` - Multi-stage Docker build with tini, non-root user, alembic support
- `deploy/helm/matchmaker/Chart.yaml` - Matchmaker Helm chart depending on chess-common v0.2.0
- `deploy/helm/matchmaker/values.yaml` - Full env config including DB secret, ES URL, engine list, adjudication thresholds
- `deploy/helm/matchmaker/templates/deployment.yaml` - Uses chess-common.deployment template
- `deploy/helm/matchmaker/templates/service.yaml` - Uses chess-common.service template
- `deploy/helm/chess-common/Chart.yaml` - Bumped to v0.2.0
- `deploy/helm/chess-common/templates/_deployment.tpl` - Added optional volumeMounts and volumes support
- `deploy/helm/stockfish/Chart.yaml` - chess-common v0.2.0
- `deploy/helm/stockfish/values.yaml` - Added SyzygyPath UCI option and hostPath volume
- `deploy/helm/ethereal/Chart.yaml` - chess-common v0.2.0
- `deploy/helm/ethereal/values.yaml` - Added SyzygyPath UCI option and hostPath volume
- `deploy/helm/gnuchess/Chart.yaml` - chess-common v0.2.0
- `deploy/helm/gnuchess/values.yaml` - Added hostPath volume (no SyzygyPath in ENGINE_OPTIONS)
- `deploy/helm/arasan/Chart.yaml` - chess-common v0.2.0
- `deploy/helm/arasan/values.yaml` - Added SyzygyPath UCI option and hostPath volume
- `deploy/helm/lc0/Chart.yaml` - chess-common v0.2.0
- `deploy/helm/lc0/values.yaml` - Added SyzygyPath UCI option and hostPath volume
- `deploy/helm/game-manager/Chart.yaml` - Updated chess-common to v0.2.0
- `skaffold.yaml` - Replaced game-manager with matchmaker in build artifacts and helm releases
- `scripts/bootstrap.sh` - Added --volume for Syzygy host mount to all k3d nodes
- `Makefile` - Added matchmaker-logs, matchmaker-status, download-syzygy, db-migrate targets

## Decisions Made
- GNU Chess SyzygyPath omitted from ENGINE_OPTIONS because it uses xboard protocol internally and does not support Syzygy tablebases; volume still mounted for pattern consistency
- chess-common bumped to v0.2.0 since volume support is a feature addition (not just a patch)
- All engine Chart.yaml files updated to chess-common v0.2.0 (including game-manager for backward compatibility)
- Makefile helm-deps target updated to list active charts (lc0, matchmaker) instead of removed ones (rubichess, crafty)

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## Known Stubs
None -- all files are fully implemented with real configuration, no placeholder data.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Matchmaker service fully wired and deployable via `skaffold run`
- Database migrations ready via `make db-migrate` (after port-forwarding PG)
- Syzygy tablebases optional: run `make download-syzygy` then `make down && make up` to enable
- Ready for Plan 04 (integration testing) which validates the full deployment pipeline
- All Phase 3 core modules (Plans 01-03) complete: matchmaking, persistence, ES sync, deployment

## Self-Check: PASSED

- All 6 created files verified present on disk
- Both task commits (d55a4b5, 1683720) verified in git log
- 16 modified files verified via git log

---
*Phase: 03-matchmaking-data-pipeline*
*Completed: 2026-04-04*
