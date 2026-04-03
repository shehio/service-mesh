---
phase: 01-foundation-infrastructure
plan: 01
subsystem: infra
tags: [k3d, kubernetes, istio, ambient-mode, mtls, gateway-api, makefile]

# Dependency graph
requires: []
provides:
  - k3d cluster with 3 nodes and local registry at registry.localhost:5000
  - Istio ambient mode service mesh with ztunnel
  - 4 namespaces (chess-infra, chess-engines, chess-services, chess-dashboard) enrolled in ambient mesh
  - STRICT mTLS enforcement across all chess namespaces and istio-system
  - Gateway API with Istio Gateway and placeholder HTTPRoute
  - Makefile-driven developer workflow (make up/down/status)
  - Idempotent bootstrap and teardown scripts
affects: [01-02, 01-03, 02-engine-services, 03-game-pipeline]

# Tech tracking
tech-stack:
  added: [k3d, istio-ambient, gateway-api-v1.2.1, kubectl]
  patterns: [idempotent-bootstrap, variable-driven-scripts, makefile-entrypoint]

key-files:
  created:
    - scripts/bootstrap.sh
    - scripts/teardown.sh
    - k8s/namespaces.yaml
    - k8s/istio/peer-authentication.yaml
    - k8s/istio/gateway.yaml
    - k8s/istio/httproute.yaml
    - Makefile
  modified: []

key-decisions:
  - "Used shell variable for cluster/registry names (DRY, single point of change)"
  - "Added app.kubernetes.io/part-of: chess-arena label to namespaces for grouping"
  - "Mesh-wide PeerAuthentication in istio-system plus per-namespace for defense in depth"

patterns-established:
  - "Idempotent scripts: check-before-create pattern for all infrastructure resources"
  - "Makefile as universal developer entrypoint with self-documenting help target"
  - "Color-coded output with info/warn/error helper functions in bash scripts"
  - "K8s manifests in k8s/ directory, organized by subsystem (istio/, namespaces)"

requirements-completed: [INFRA-02, INFRA-03]

# Metrics
duration: 5min
completed: 2026-04-03
---

# Phase 1 Plan 1: K8s Cluster + Istio Ambient Mode Summary

**Idempotent k3d cluster bootstrap with Istio ambient mesh, 4 namespaces with STRICT mTLS, Gateway API, and Makefile-driven developer workflow**

## Performance

- **Duration:** 5 min
- **Started:** 2026-04-03T08:37:52Z
- **Completed:** 2026-04-03T08:43:45Z
- **Tasks:** 2
- **Files created:** 7

## Accomplishments
- Idempotent bootstrap script that provisions k3d cluster (1 server + 2 agents), local Docker registry, Istio in ambient mode, Gateway API CRDs, namespaces, and security policies
- Clean teardown script that removes cluster and registry
- Four namespaces (chess-infra, chess-engines, chess-services, chess-dashboard) enrolled in Istio ambient mesh with STRICT mTLS
- Gateway API configured with Istio Gateway and placeholder HTTPRoute
- Makefile with 7 developer-facing targets (help, up, down, status, logs, clean, resource-check)

## Task Commits

Each task was committed atomically:

1. **Task 1: Create bootstrap script, teardown script, and namespace/Istio manifests** - `c6d87d1` (feat)
2. **Task 2: Create Makefile with developer workflow targets** - `13eb954` (feat)

## Files Created/Modified
- `scripts/bootstrap.sh` - Idempotent cluster + Istio + namespace setup with prerequisite checking
- `scripts/teardown.sh` - Clean cluster and registry removal
- `k8s/namespaces.yaml` - 4 namespace definitions with ambient mesh labels
- `k8s/istio/peer-authentication.yaml` - STRICT mTLS policy (5 resources: istio-system + 4 chess namespaces)
- `k8s/istio/gateway.yaml` - Istio Gateway via Gateway API
- `k8s/istio/httproute.yaml` - Placeholder HTTPRoute for gateway validation
- `Makefile` - Developer entrypoint with self-documenting targets

## Decisions Made
- Used shell variables (`CLUSTER_NAME`, `REGISTRY_NAME`) instead of hardcoded strings for maintainability
- Added `app.kubernetes.io/part-of: chess-arena` label to all namespaces for Kubernetes-standard grouping
- Created mesh-wide PeerAuthentication in istio-system in addition to per-namespace policies for defense in depth
- Set `.DEFAULT_GOAL := help` in Makefile so running bare `make` shows available targets
- Disabled Traefik in k3d (`--disable=traefik@server:0`) since Istio Gateway replaces it

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
- Runtime verification (actual cluster creation) could not be executed in this environment because k3d, kubectl, helm, and istioctl are not installed. All file-level acceptance criteria were verified and passed. The scripts are ready to run on a properly provisioned developer machine.

## User Setup Required

To use the bootstrap script, the following tools must be installed:
- Docker (running)
- k3d 5.x
- kubectl
- helm 4.x
- istioctl 1.29.x

Run `make up` to bootstrap the full cluster.

## Next Phase Readiness
- Cluster infrastructure scripts ready for Plans 01-02 (database operators) and 01-03 (Helm charts, Skaffold, test service)
- Namespace layout established for all subsequent service deployments
- Gateway API ready to receive HTTPRoutes from future services
- Makefile extensible with additional targets as services are added

## Self-Check: PASSED

All 7 created files verified on disk. Both task commits (c6d87d1, 13eb954) verified in git history.

---
*Phase: 01-foundation-infrastructure*
*Completed: 2026-04-03*
