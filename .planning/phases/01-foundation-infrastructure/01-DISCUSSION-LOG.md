# Phase 1: Foundation & Infrastructure - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-03
**Phase:** 01-foundation-infrastructure
**Areas discussed:** Cluster & namespace layout, Resource budgeting, Helm chart structure, Dev workflow & scaffolding

---

## Cluster & Namespace Layout

### Namespace Organization

| Option | Description | Selected |
|--------|-------------|----------|
| By layer | 3-4 namespaces: chess-infra, chess-engines, chess-services, chess-dashboard. Clean Istio mTLS boundaries per layer. | ✓ |
| Flat / single namespace | Everything in one 'chess-arena' namespace. Simpler but coarser policies. | |
| Per-service | Each service gets its own namespace. Maximum isolation but heavy overhead. | |

**User's choice:** By layer
**Notes:** None

### k3d Node Count

| Option | Description | Selected |
|--------|-------------|----------|
| 1 server + 2 agents | 3 nodes total. Enough to test pod scheduling without wasting RAM. | ✓ |
| 1 server + 1 agent | Minimal 2-node cluster. Lower RAM. | |
| Single node | Lowest resources. No multi-node testing. | |

**User's choice:** 1 server + 2 agents
**Notes:** None

### Istio mTLS Mode

| Option | Description | Selected |
|--------|-------------|----------|
| STRICT from day one | Enforces mTLS everywhere. Catches misconfigurations early. | ✓ |
| PERMISSIVE initially | Easier debugging during setup. Risk of forgetting to flip. | |

**User's choice:** STRICT from day one
**Notes:** None

### Gateway API Ingress Timing

| Option | Description | Selected |
|--------|-------------|----------|
| Set up now | Install Gateway API CRDs and basic HTTPRoute. Validates early. | ✓ |
| Defer to Phase 5 | No external access needed until dashboard. | |

**User's choice:** Set up now
**Notes:** None

---

## Resource Budgeting

### Machine RAM

| Option | Description | Selected |
|--------|-------------|----------|
| 16GB total | Tight — need careful budgeting. ~10-12GB usable after OS. | ✓ |
| 32GB total | Comfortable — generous limits possible. | |
| 64GB+ total | Plenty of headroom. | |

**User's choice:** 16GB total machine RAM
**Notes:** This constrains all sizing decisions throughout the project.

### PostgreSQL Sizing

| Option | Description | Selected |
|--------|-------------|----------|
| Single replica, 512MB limit | 256MB request, 512MB limit. Enough for game records. | ✓ |
| Single replica, 1GB limit | More headroom for large query caches. | |
| You decide | Claude picks based on budget. | |

**User's choice:** Single replica, 512MB limit
**Notes:** None

### Elasticsearch Sizing

| Option | Description | Selected |
|--------|-------------|----------|
| Single node, 1GB heap | ~2GB total. Minimum viable for analytics. No replicas. | ✓ |
| Single node, 512MB heap | ~1.2GB total. Very lean. May hit OOM. | |
| You decide | Claude picks based on remaining budget. | |

**User's choice:** Single node, 1GB heap
**Notes:** None

---

## Helm Chart Structure

### Chart Organization

| Option | Description | Selected |
|--------|-------------|----------|
| Library chart + per-service | Shared chess-common library. Each service imports it. DRYs up 10+ services. | ✓ |
| Umbrella chart | Single chart with subcharts. One install but tighter coupling. | |
| Fully independent charts | No shared templates. Maximum independence but copy-paste. | |

**User's choice:** Library chart + per-service
**Notes:** None

### Chart Source Location

| Option | Description | Selected |
|--------|-------------|----------|
| deploy/helm/ directory | Keeps deployment config separate from application code. | ✓ |
| Co-located with service code | Chart lives next to the code it deploys. | |
| You decide | Claude picks based on Skaffold integration. | |

**User's choice:** deploy/helm/ directory
**Notes:** None

### Operator Installation

| Option | Description | Selected |
|--------|-------------|----------|
| Automated via setup script | One command from nothing to ready. | ✓ |
| Documented manual steps | README with step-by-step commands. | |

**User's choice:** Automated via setup script
**Notes:** None

---

## Dev Workflow & Scaffolding

### Development Workflow Tool

| Option | Description | Selected |
|--------|-------------|----------|
| Skaffold | Watches code, rebuilds, redeploys. CLI-first, Helm-native. | ✓ |
| Makefile + manual kubectl | Make targets for explicit build/deploy. | |
| You decide | Claude picks best integration. | |

**User's choice:** Skaffold
**Notes:** None

### Test Service in Phase 1

| Option | Description | Selected |
|--------|-------------|----------|
| Include test service | Minimal FastAPI service validates full pipeline. Deleted after. | ✓ |
| Infrastructure only | Just cluster, mesh, databases. kubectl exec for validation. | |
| You decide | Claude picks based on success criteria. | |

**User's choice:** Include test service
**Notes:** None

### Makefile vs Scripts

| Option | Description | Selected |
|--------|-------------|----------|
| Makefile as entrypoint | make up/down/status/logs. Universal, discoverable. | ✓ |
| Scripts only | Called directly. Simpler but less discoverable. | |
| You decide | Claude picks what fits best. | |

**User's choice:** Makefile as entrypoint
**Notes:** None

### Docker Image Handling

| Option | Description | Selected |
|--------|-------------|----------|
| k3d local registry | registry.localhost:5000. Works with Skaffold natively. | ✓ |
| k3d image import | Build locally, import to nodes. Simpler but less realistic. | |

**User's choice:** k3d local registry
**Notes:** None

### Build Cache Strategy

| Option | Description | Selected |
|--------|-------------|----------|
| Multi-stage Docker + BuildKit cache | Cache mounts for uv/pip. Fast rebuilds. Critical with 5-6 images. | ✓ |
| Basic Dockerfiles, optimize later | Simple files, optimize in Phase 2. | |
| You decide | Claude picks based on Skaffold + registry setup. | |

**User's choice:** Multi-stage Docker + BuildKit cache
**Notes:** None

---

## Claude's Discretion

- Setup script idempotency approach (user signaled "ready for execution" — Claude defaulting to idempotent)
- Exact k3d cluster configuration flags and port mappings
- Istio installation profile and ambient mode configuration details
- CloudNativePG and ECK CRD specifics beyond sizing
- Skaffold.yaml structure
- Makefile target organization
- Test service implementation details

## Deferred Ideas

None — discussion stayed within phase scope
