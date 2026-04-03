# Phase 1: Foundation & Infrastructure - Context

**Gathered:** 2026-04-03
**Status:** Ready for planning

<domain>
## Phase Boundary

A running local Kubernetes cluster (k3d) with Istio ambient mode service mesh, PostgreSQL (CloudNativePG), Elasticsearch 8.x (ECK), Gateway API ingress, and deployment scaffolding (Helm library chart, Skaffold, Makefile). A test service validates the full pipeline end-to-end. Resource usage stays under 6GB for infrastructure on a 16GB machine.

</domain>

<decisions>
## Implementation Decisions

### Cluster & Namespace Layout
- **D-01:** k3d cluster with 1 server + 2 agent nodes (3 nodes total)
- **D-02:** Namespaces organized by layer: chess-infra (databases, ES), chess-engines (all engine pods), chess-services (matchmaker, analyzer, API), chess-dashboard (frontend)
- **D-03:** Istio mTLS set to STRICT from day one — no PERMISSIVE phase
- **D-04:** Gateway API CRDs and a basic HTTPRoute set up in Phase 1 to validate Istio gateway integration early

### Resource Budgeting
- **D-05:** Total machine RAM is 16GB — infrastructure must stay under 6GB to leave headroom for engine pods and OS
- **D-06:** PostgreSQL: single replica via CloudNativePG, 256MB request / 512MB limit
- **D-07:** Elasticsearch: single node, 1GB JVM heap (~2GB total with off-heap), index.number_of_replicas: 0
- **D-08:** No HA replicas for any stateful service in local dev — single instances only

### Helm Chart Structure
- **D-09:** Library chart pattern — a shared `chess-common` library chart with templates for probes, resources, labels, common env vars
- **D-10:** Each service gets a thin chart that imports the library chart
- **D-11:** Charts live in `deploy/helm/` directory (deploy/helm/chess-common/, deploy/helm/postgresql/, etc.) — separate from application code
- **D-12:** Operators (CloudNativePG, ECK) installed via automated bootstrap script, not manual steps

### Dev Workflow & Scaffolding
- **D-13:** Skaffold for local dev workflow — watches code, rebuilds images, redeploys to k3d automatically
- **D-14:** k3d local registry (registry.localhost:5000) for Docker images — no Docker Hub dependency
- **D-15:** Top-level Makefile as the universal entrypoint: `make up`, `make down`, `make status`, `make logs` — calls scripts/Skaffold underneath
- **D-16:** Bootstrap script is idempotent — safe to re-run, checks if cluster/operators already exist before creating
- **D-17:** Multi-stage Docker builds with BuildKit cache mounts for uv/pip — fast rebuilds critical for 5-6 engine images
- **D-18:** A minimal FastAPI "hello world" test service deployed via library chart + Skaffold to validate the full pipeline: build -> push to k3d registry -> Helm deploy -> Istio mesh -> connects to PG + ES. Removed after validation.

### Claude's Discretion
- Exact k3d cluster configuration flags and port mappings
- Istio installation profile and ambient mode configuration details
- CloudNativePG Cluster CRD specifics (storage class, backup config)
- ECK Elasticsearch CRD specifics beyond the sizing decisions above
- Skaffold.yaml configuration structure
- Makefile target organization and script naming
- Test service implementation details

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

No external specs — requirements are fully captured in decisions above and the following project files:

### Project-level
- `.planning/REQUIREMENTS.md` — INFRA-01, INFRA-02, INFRA-03 acceptance criteria
- `.planning/research/ARCHITECTURE.md` — Architecture research findings
- `.planning/research/STACK.md` — Technology stack research and version compatibility
- `.planning/research/PITFALLS.md` — Known pitfalls for the chosen stack

### Technology references (from CLAUDE.md)
- `CLAUDE.md` §Technology Stack — Version compatibility matrix, recommended versions, alternatives considered
- `CLAUDE.md` §Docker Image Strategy — Multi-stage build pattern, engine container pattern
- `CLAUDE.md` §Version Compatibility Matrix — Istio/k3d/ES/PG version requirements

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- None — greenfield project, only CLAUDE.md exists in the repo

### Established Patterns
- None yet — Phase 1 establishes the foundational patterns all later phases build on

### Integration Points
- k3d cluster is the foundation for all subsequent service deployments
- Helm library chart (chess-common) will be imported by every service chart in Phase 2+
- Skaffold config will be extended with new service modules in each phase
- Makefile targets will grow as services are added
- Namespaces (chess-infra, chess-engines, chess-services, chess-dashboard) are the deployment targets for all later phases

</code_context>

<specifics>
## Specific Ideas

No specific requirements — open to standard approaches for the infrastructure tooling. The key constraint is the 16GB machine RAM budget driving all sizing decisions.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 01-foundation-infrastructure*
*Context gathered: 2026-04-03*
