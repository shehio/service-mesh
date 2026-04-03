---
phase: 01-foundation-infrastructure
plan: 03
subsystem: infra
tags: [helm, library-chart, fastapi, skaffold, docker, test-service, k3d-registry, istio-ambient]

# Dependency graph
requires:
  - phase: 01-01
    provides: k3d cluster, namespaces, Istio ambient mesh, bootstrap script, Makefile
  - phase: 01-02
    provides: CloudNativePG PostgreSQL 17, ECK Elasticsearch 8.17, PG secret in chess-services
provides:
  - chess-common Helm library chart with reusable deployment/service/configmap templates
  - Test service validating full infrastructure pipeline (Docker build, k3d registry, Helm deploy, Istio mesh, cross-namespace DB connectivity)
  - Skaffold configuration for build-push-deploy workflow
  - Validated end-to-end pipeline through Istio mTLS with secret-based PostgreSQL auth
affects: [02-engine-services, 03-matchmaking, 04-analytics, 05-api-dashboard]

# Tech tracking
tech-stack:
  added: [helm-library-chart, fastapi-0.135, uvicorn-0.34, asyncpg-0.31, httpx-0.28, skaffold, docker-multi-stage]
  patterns: [helm-library-chart-pattern, multi-stage-dockerfile, skaffold-k3d-registry-workflow, mixed-env-value-valueFrom]

key-files:
  created:
    - deploy/helm/chess-common/Chart.yaml
    - deploy/helm/chess-common/values.yaml
    - deploy/helm/chess-common/templates/_helpers.tpl
    - deploy/helm/chess-common/templates/_deployment.tpl
    - deploy/helm/chess-common/templates/_service.tpl
    - deploy/helm/chess-common/templates/_configmap.tpl
    - deploy/helm/test-service/Chart.yaml
    - deploy/helm/test-service/values.yaml
    - deploy/helm/test-service/templates/deployment.yaml
    - deploy/helm/test-service/templates/service.yaml
    - services/test-service/Dockerfile
    - services/test-service/pyproject.toml
    - services/test-service/src/main.py
    - skaffold.yaml
  modified:
    - k8s/elasticsearch/cluster.yaml
    - scripts/bootstrap.sh

key-decisions:
  - "Registry port 5050 instead of 5000 (macOS AirPlay conflict on port 5000)"
  - "k3d-chess-registry hostname for in-cluster image pulls (k3d naming convention)"
  - "ECK TLS disabled with custom readiness probe on port 9200 (local dev simplicity)"
  - "Dockerfile uses numeric UID for runAsNonRoot compatibility with K8s security context"
  - "Istio CNI paths configured for k3s filesystem layout"

patterns-established:
  - "Helm library chart pattern: chess-common defines named templates, consuming charts include them with one-liner template files"
  - "Multi-stage Docker build: builder stage with uv for fast installs, slim runtime stage with non-root user"
  - "Skaffold build-push-deploy: local build, push to k3d registry, Helm deploy to namespace"
  - "Mixed env handling: _deployment.tpl supports both plain value and valueFrom.secretKeyRef entries"
  - "Infrastructure validation: test-service pattern for verifying cross-namespace connectivity through Istio mesh"

requirements-completed: [INFRA-01, INFRA-02, INFRA-03]

# Metrics
duration: 45min
completed: 2026-04-03
---

# Phase 1 Plan 3: Helm Library Chart, Test Service, and Full Pipeline Validation Summary

**chess-common Helm library chart with reusable templates, FastAPI test service validating Docker-to-k3d-registry-to-Helm-to-Istio-mesh pipeline, confirmed PostgreSQL and Elasticsearch cross-namespace connectivity through mTLS at ~4.2GB RAM**

## Performance

- **Duration:** ~45 min (including human verification and runtime fixes)
- **Started:** 2026-04-03T09:02:37Z
- **Completed:** 2026-04-03T11:28:00Z
- **Tasks:** 3 (2 auto + 1 checkpoint:human-verify)
- **Files created:** 15
- **Files modified:** 2

## Accomplishments
- chess-common Helm library chart with deployment, service, configmap, and helpers templates supporting mixed env value/valueFrom entries
- FastAPI test-service with /healthz, /test/pg, /test/es endpoints deployed via Helm through the library chart pattern
- Full infrastructure pipeline validated end-to-end: Docker multi-stage build -> k3d registry push -> Helm deploy -> Istio ambient mesh enrollment -> cross-namespace mTLS -> secret-based PostgreSQL auth -> database connectivity
- Resource usage confirmed at ~4.2GB total (well under 6GB budget)
- Skaffold configuration for build-push-deploy developer workflow

## Task Commits

Each task was committed atomically:

1. **Task 1A: Create chess-common Helm library chart and test-service chart** - `3154df9` (feat)
2. **Task 1B: Create FastAPI test service, Dockerfile, and Skaffold config** - `e0f885a` (feat)
3. **Task 2: Runtime fixes discovered during human-verify deployment** - `8aa155b` (fix)

## Files Created/Modified
- `deploy/helm/chess-common/Chart.yaml` - Library chart metadata (type: library)
- `deploy/helm/chess-common/values.yaml` - Default values with resource limits, probes, Istio port naming
- `deploy/helm/chess-common/templates/_helpers.tpl` - Standard Helm helpers (name, fullname, labels, selectorLabels)
- `deploy/helm/chess-common/templates/_deployment.tpl` - Reusable deployment template with probes, resources, securityContext
- `deploy/helm/chess-common/templates/_service.tpl` - Reusable service template with Istio port naming (http-api)
- `deploy/helm/chess-common/templates/_configmap.tpl` - Reusable configmap template
- `deploy/helm/test-service/Chart.yaml` - Application chart importing chess-common as dependency
- `deploy/helm/test-service/values.yaml` - Test service values with PG/ES connection config, chess-db-app secretKeyRef
- `deploy/helm/test-service/templates/deployment.yaml` - One-liner including chess-common.deployment
- `deploy/helm/test-service/templates/service.yaml` - One-liner including chess-common.service
- `services/test-service/Dockerfile` - Multi-stage build (python:3.13-slim-bookworm, uv, non-root user)
- `services/test-service/pyproject.toml` - Python deps (fastapi, uvicorn, asyncpg, httpx)
- `services/test-service/src/main.py` - FastAPI app with /healthz, /test/pg, /test/es endpoints
- `services/test-service/src/__init__.py` - Python package init
- `skaffold.yaml` - Build-push-deploy config for k3d registry workflow
- `k8s/elasticsearch/cluster.yaml` (modified) - TLS disabled, custom readiness probe, env-based ES_JAVA_OPTS
- `scripts/bootstrap.sh` (modified) - Istio CNI path fixes for k3s

## Decisions Made
- **Registry port 5050:** macOS AirPlay/AirDrop uses port 5000, causing conflicts with k3d registry. Changed to port 5050.
- **k3d-chess-registry hostname:** k3d uses `k3d-{name}` naming for in-cluster registry resolution. Used `k3d-chess-registry:5050` for image references inside the cluster.
- **ECK TLS disabled:** Disabled TLS in Elasticsearch and added custom readiness probe on port 9200 for local dev simplicity.
- **Numeric UID in Dockerfile:** K8s `runAsNonRoot` requires numeric UID, not username. Used `USER 1000` instead of `USER app`.
- **Istio CNI for k3s:** k3s uses different filesystem paths than standard K8s. Configured Istio CNI with correct k3s paths.
- **ES_JAVA_OPTS as env:** ECK does not accept ES_JAVA_OPTS in the config section. Moved to container env vars.
- **discovery.type removed:** ECK manages discovery settings internally. Explicit `discovery.type: single-node` conflicts with ECK operator.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Registry port conflict on macOS**
- **Found during:** Task 2 (deployment verification)
- **Issue:** macOS AirPlay uses port 5000, conflicting with k3d registry on `registry.localhost:5000`
- **Fix:** Changed registry port to 5050 in k3d cluster config and all image references
- **Files modified:** skaffold.yaml, deploy/helm/test-service/values.yaml, bootstrap scripts
- **Verification:** Docker push to port 5050 succeeds, pod pulls images correctly
- **Committed in:** 8aa155b

**2. [Rule 3 - Blocking] Istio CNI paths incorrect for k3s**
- **Found during:** Task 2 (deployment verification)
- **Issue:** Istio CNI plugin uses standard K8s paths that don't exist in k3s filesystem layout
- **Fix:** Configured correct k3s CNI paths in Istio installation
- **Files modified:** scripts/bootstrap.sh
- **Verification:** Istio ambient mode enrolls pods correctly
- **Committed in:** 8aa155b

**3. [Rule 3 - Blocking] ECK Elasticsearch configuration conflicts**
- **Found during:** Task 2 (deployment verification)
- **Issue:** `discovery.type: single-node` conflicts with ECK operator (ECK manages discovery), `ES_JAVA_OPTS` not valid in config section, TLS enabled by default causing connectivity issues
- **Fix:** Removed discovery.type, moved ES_JAVA_OPTS to env, disabled TLS, added custom readiness probe on port 9200
- **Files modified:** k8s/elasticsearch/cluster.yaml
- **Verification:** ES cluster health returns green, test-service /test/es returns connected
- **Committed in:** 8aa155b

**4. [Rule 3 - Blocking] Dockerfile runAsNonRoot incompatibility**
- **Found during:** Task 2 (deployment verification)
- **Issue:** K8s `runAsNonRoot` security context requires numeric UID, `USER app` username causes pod rejection
- **Fix:** Changed Dockerfile to use numeric UID (`USER 1000`)
- **Files modified:** services/test-service/Dockerfile
- **Verification:** Pod starts successfully with runAsNonRoot: true
- **Committed in:** 8aa155b

**5. [Rule 1 - Bug] istioctl version command hanging**
- **Found during:** Task 2 (deployment verification)
- **Issue:** `istioctl version` hangs when trying to reach remote cluster components
- **Fix:** Added timeout and `--remote=false` flag to istioctl version checks
- **Files modified:** scripts/bootstrap.sh
- **Verification:** Bootstrap script completes without hanging
- **Committed in:** 8aa155b

---

**Total deviations:** 5 auto-fixed (4 blocking, 1 bug)
**Impact on plan:** All fixes were necessary for the infrastructure pipeline to function in the actual k3d + Istio + ECK runtime environment. These are typical runtime integration issues that could not be caught in static file verification. No scope creep.

## Issues Encountered
- All issues above were discovered during Task 2 human-verify checkpoint when deploying to the actual k3d cluster. The plan's static verification (helm lint, file checks) passed correctly; these were runtime integration issues specific to k3s/macOS/ECK behavior.

## User Setup Required

None - no external service configuration required. All infrastructure is self-contained in the k3d cluster.

## Next Phase Readiness
- chess-common library chart ready for all future service Helm charts (engine wrappers, matchmaker, analyzer, API, etc.)
- Full pipeline proven: any new service can follow the test-service pattern (FastAPI + Dockerfile + Helm chart importing chess-common)
- PostgreSQL and Elasticsearch connectivity confirmed through Istio mTLS mesh
- Skaffold workflow ready for iterative development of Phase 2 engine services
- Infrastructure RAM at ~4.2GB leaves headroom for engine service pods in Phase 2
- Phase 1 complete: k3d cluster + Istio ambient + PostgreSQL + Elasticsearch + Helm library chart + validated pipeline

## Self-Check: PASSED

All 15 created files and 2 modified files verified on disk. All 3 task commits (3154df9, e0f885a, 8aa155b) verified in git history.

---
*Phase: 01-foundation-infrastructure*
*Completed: 2026-04-03*
