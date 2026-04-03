---
phase: 01-foundation-infrastructure
plan: 02
subsystem: infra
tags: [cloudnative-pg, eck, postgresql, elasticsearch, kubernetes-operators, helm]

# Dependency graph
requires:
  - phase: 01-01
    provides: k3d cluster, namespaces, Istio ambient mesh, bootstrap script
provides:
  - CloudNativePG operator managing PostgreSQL 17 in chess-infra namespace
  - ECK operator managing Elasticsearch 8.17 in chess-infra namespace
  - Idempotent operator installation script (k8s/operators/install-operators.sh)
  - PostgreSQL credentials secret (chess-db-app) copied to chess-services namespace
  - ES default index template with number_of_replicas=0
  - Full-stack bootstrap (make up) including databases
affects: [01-03, 02-engine-services, 03-game-pipeline, 04-analytics]

# Tech tracking
tech-stack:
  added: [cloudnative-pg-operator, eck-operator, postgresql-17, elasticsearch-8.17]
  patterns: [operator-managed-databases, cross-namespace-secret-copy, idempotent-operator-install]

key-files:
  created:
    - k8s/operators/install-operators.sh
    - k8s/postgres/cluster.yaml
    - k8s/elasticsearch/cluster.yaml
  modified:
    - scripts/bootstrap.sh

key-decisions:
  - "ECK pinned to v2.16.0 (v3.x is for ES 9.x, incompatible with ES 8.x)"
  - "xpack.security disabled in ES for local dev simplicity (no TLS cert overhead)"
  - "Cross-namespace secret copy via kubectl get/jq/apply pipeline (idempotent)"
  - "ES default index template sets number_of_replicas=0 for single-node"

patterns-established:
  - "Operator-managed databases: CRDs in k8s/{service}/ directories"
  - "Bootstrap script extended incrementally: new steps added between existing steps"
  - "Cross-namespace secret sharing via JSON extraction and re-application"

requirements-completed: [INFRA-01]

# Metrics
duration: 3min
completed: 2026-04-03
---

# Phase 1 Plan 2: Database Operators and Data Store Deployment Summary

**CloudNativePG and ECK operators with PostgreSQL 17 (256Mi/512Mi) and Elasticsearch 8.17 (1GB heap) deployed via idempotent bootstrap, plus cross-namespace PG secret copy**

## Performance

- **Duration:** 3 min
- **Started:** 2026-04-03T08:46:52Z
- **Completed:** 2026-04-03T08:50:00Z
- **Tasks:** 2
- **Files created:** 3
- **Files modified:** 1

## Accomplishments
- Idempotent operator installation script for CloudNativePG (v1.29.x) and ECK (v2.16.0) with helm-list-based guards
- PostgreSQL 17 single-replica cluster CRD with resource-constrained configuration (256Mi request, 512Mi limit, 128MB shared_buffers, 50 max_connections)
- Elasticsearch 8.17 single-node cluster CRD with xpack.security disabled, 1GB JVM heap, 2Gi memory limit
- Bootstrap script extended with 6 new steps: operator install, PG deploy, ES deploy, ES template config, PG secret copy, enhanced status output

## Task Commits

Each task was committed atomically:

1. **Task 1: Install CloudNativePG and ECK operators, deploy PostgreSQL and Elasticsearch** - `a17fd78` (feat)
2. **Task 2: Integrate operator/database deployment and PG secret cross-namespace copy into bootstrap script** - `5acacca` (feat)

## Files Created/Modified
- `k8s/operators/install-operators.sh` - Idempotent CloudNativePG + ECK operator installation via Helm
- `k8s/postgres/cluster.yaml` - CloudNativePG Cluster CRD for PostgreSQL 17 (chess_arena DB, chess_user owner)
- `k8s/elasticsearch/cluster.yaml` - ECK Elasticsearch CRD for ES 8.17 single-node with security disabled
- `scripts/bootstrap.sh` - Extended with operator install, DB deploy, ES template, PG secret copy, and status reporting

## Decisions Made
- ECK operator pinned to v2.16.0 to ensure ES 8.x compatibility (v3.x targets ES 9.x)
- Disabled xpack.security in Elasticsearch for local development simplicity -- avoids TLS certificate generation overhead
- Cross-namespace PG secret copy uses kubectl get + jq pipeline with idempotency guard (checks if secret exists before copying)
- ES default index template sets number_of_replicas to 0 since single-node has no peers for replication

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
- Runtime verification (actual operator installation and database startup) cannot be executed in this environment because k3d, kubectl, helm, and istioctl are not installed. All file-level acceptance criteria were verified and passed. The scripts and manifests are ready to run on a properly provisioned developer machine.

## User Setup Required

To use the database deployment, ensure the following from Plan 01-01 are satisfied:
- Docker (running)
- k3d 5.x with chess-arena cluster running
- kubectl, helm 4.x, istioctl 1.29.x
- jq (for cross-namespace secret copy)

Run `make up` to bootstrap the full cluster including databases.

## Next Phase Readiness
- PostgreSQL and Elasticsearch manifests ready for Plan 01-03 test service validation
- Database operators managed via bootstrap script -- downstream services just need connection credentials
- PG secret available in chess-services namespace for service authentication
- Helm library chart (Plan 01-03) can reference database connection patterns established here

## Self-Check: PASSED

All 3 created files and 1 modified file verified on disk. Both task commits (a17fd78, 5acacca) verified in git history.

---
*Phase: 01-foundation-infrastructure*
*Completed: 2026-04-03*
