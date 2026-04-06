# Phase 6: Service Mesh Observability - Context

**Gathered:** 2026-04-06
**Status:** Ready for planning

<domain>
## Phase Boundary

Full Istio observability stack with distributed tracing per game lifecycle, custom metrics dashboards, and production-grade traffic management. Deploys Prometheus, Grafana, Kiali, Jaeger, and OTel Collector. Instruments Python services with OpenTelemetry for game-level tracing. Adds circuit breaking and retry policies via Istio traffic management. No new application features, no schema changes, no new user-facing endpoints.

</domain>

<decisions>
## Implementation Decisions

### Metrics & Dashboards
- **D-01:** Python services (matchmaker, analyzer, api) export custom Prometheus metrics via `prometheus-client` alongside Istio/Envoy auto-generated mesh metrics. Chess-specific counters: `games_completed_total`, `engine_move_latency_seconds` (histogram), `elo_update_total`, `matchmaker_scheduling_rate`, `active_games_gauge`. Mesh metrics (request rate, latency, errors) come free from Istio ambient mode.
- **D-02:** Three custom Grafana dashboards: (1) Arena Overview — games/hour, active engines, matchmaker scheduling rate, (2) Engine Performance — per-engine move latency p50/p95/p99, error rates, pod restarts, (3) Service Mesh — Istio request flow, mTLS status, error budget. Pre-built Istio dashboards (Envoy, mesh, control plane) imported as well.
- **D-03:** Kiali installed for live service topology visualization — shows traffic flow between matchmaker, engines, analyzer, api, dashboard, databases. Satisfies INFRA-04 success criterion #2.

### Distributed Tracing
- **D-04:** OTel instrumentation at two levels: (a) auto-instrumentation of FastAPI and httpx (request-level spans with zero code), (b) manual spans for key game lifecycle events — `game_start`, `engine_move` (per move), `game_complete`, `elo_update`. This enables end-to-end trace from matchmaker pairing through engine moves to database recording (INFRA-05 criterion).
- **D-05:** Jaeger all-in-one deployment for trace storage and UI. Simpler than Grafana Tempo for local dev, standalone UI, lighter resource footprint. CLAUDE.md recommendation for simpler local option.
- **D-06:** OTel Collector deployed as a central receiver — services export OTLP to collector, collector fans out to Jaeger (traces) and Prometheus (metrics). Single egress point for all telemetry.

### Traffic Management
- **D-07:** Conservative circuit breaking thresholds for engine services. High outlier detection (consecutive 5xx count=5, ejection time=30s). Engine slowness is normal behavior (UCI analysis is CPU-bound, 1-5s per move), not failure. Only eject truly unresponsive pods.
- **D-08:** Retry policy on matchmaker-to-engine calls only — 1 retry on 503/connection reset, no retry on timeout (moves are non-idempotent mid-game). Other service pairs (api-to-matchmaker, api-to-PG/ES) already have app-level error handling and don't need mesh-level retries.

### Resource Budget
- **D-09:** Minimal footprint for observability stack: Prometheus 512MB limit with 15-day retention, Grafana 256MB, Kiali 256MB, Jaeger all-in-one 512MB, OTel Collector 128MB. Total ~1.7GB added. Fits within 16GB machine budget without downsizing existing services.
- **D-10:** No existing services downsized. Current allocations preserved. If resource pressure emerges during deployment verification, address then (trim ES heap from 1GB to 512MB as first fallback).

### Claude's Discretion
- kube-prometheus-stack Helm chart configuration specifics (scrape intervals, storage class, alerting rules)
- Jaeger all-in-one storage backend (in-memory vs badger for local persistence)
- OTel Collector pipeline configuration (processors, exporters, sampling strategy)
- Exact Prometheus metric names and label cardinality decisions
- Kiali deployment mode and authentication settings (anonymous for local dev)
- Grafana dashboard JSON/provisioning approach (ConfigMaps vs dashboard-as-code)
- Istio DestinationRule and VirtualService CRD specifics for circuit breaking/retries
- Which namespace to deploy observability stack into (chess-infra or dedicated chess-observability)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project-level (requirements + roadmap)
- `.planning/REQUIREMENTS.md` — INFRA-04, INFRA-05, INFRA-06 acceptance criteria (the 3 requirements this phase delivers)
- `.planning/ROADMAP.md` — Phase 6 goal, depends-on Phase 5, success criteria (4 criteria)
- `.planning/PROJECT.md` — Core value, constraints, key decisions table

### Technology references (CLAUDE.md sections)
- `CLAUDE.md` §Observability Stack — OpenTelemetry Python SDK 1.40.0, kube-prometheus-stack, Grafana, Kiali, Jaeger or Tempo
- `CLAUDE.md` §Version Compatibility Matrix — Istio 1.29.x compatibility requirements
- `CLAUDE.md` §Stack Patterns by Service — Transport column (REST for all services, relevant for trace propagation)

### Phase 1 infrastructure (deployment foundation)
- `.planning/phases/01-foundation-infrastructure/01-CONTEXT.md` — D-01 (k3d 3-node), D-02 (namespace layout), D-03 (Istio ambient STRICT mTLS), D-05 (16GB RAM budget)
- `scripts/bootstrap.sh` — Idempotent cluster setup (extend for observability stack install)
- `k8s/istio/` — Existing Istio manifests (gateway, peer-authentication, httproutes)

### Phase 5 artifacts (service topology)
- `.planning/phases/05-api-dashboard/05-CONTEXT.md` — D-01 (api service topology), D-02 (dashboard nginx pod), service-per-concern pattern
- `deploy/helm/` — All existing Helm charts (matchmaker, analyzer, api, dashboard, engines) — reference for adding observability sidecars/config
- `skaffold.yaml` — Current build/deploy config to extend with observability components
- `Makefile` — Universal entrypoint to extend with observability targets

### Service code (instrumentation targets)
- `services/matchmaker/src/main.py` — Primary instrumentation target: lifespan, matchmaking loop, game runner spawning
- `services/matchmaker/src/game/` — GameRunner class: manual span insertion points for game lifecycle
- `services/analyzer/src/main.py` — Instrumentation target: lifespan, processor, Elo updates
- `services/api/src/main.py` — Instrumentation target: lifespan, query endpoints

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `deploy/helm/chess-common/` — Library chart v0.2.0; new observability Helm charts can import it for consistent labels/probes
- `scripts/bootstrap.sh` — Idempotent bootstrap pattern; extend with Helm install steps for kube-prometheus-stack, Kiali, Jaeger
- `Makefile` — Universal entrypoint; extend with `make grafana`, `make jaeger`, `make kiali` port-forward targets
- `k8s/istio/peer-authentication.yaml` — Existing STRICT mTLS policy; traffic management CRDs go alongside

### Established Patterns
- **Idempotent bootstrap** — All infra installed via check-before-create in bootstrap.sh (Phase 1 D-16)
- **Helm-based deployment** — Every component deployed via Helm chart (operators, services)
- **FastAPI lifespan for resource setup** — OTel SDK initialization fits naturally in the existing lifespan pattern
- **k3d dual-hostname registry** — `registry.localhost:5050` for push, `k3d-chess-registry:5050` for pull
- **Non-root UID 1001 + tini** — Container security baseline applies to any new pods
- **Namespace isolation** — chess-infra, chess-engines, chess-services, chess-dashboard already established

### Integration Points
- **Python services need OTel SDK added** — `opentelemetry-instrumentation-fastapi`, `opentelemetry-instrumentation-httpx`, `opentelemetry-api`, `opentelemetry-sdk` added to matchmaker/analyzer/api pyproject.toml
- **FastAPI lifespan extended** — OTel TracerProvider + MeterProvider initialization in each service's lifespan
- **bootstrap.sh extended** — Helm install for kube-prometheus-stack, Kiali, Jaeger, OTel Collector
- **Skaffold extended** — New Helm releases for observability components (or separate bootstrap since they're infra)
- **Istio CRDs added** — DestinationRule (circuit breaking) and VirtualService or retry annotations for traffic management
- **Prometheus ServiceMonitor CRDs** — Point Prometheus at each service's `/metrics` endpoint

</code_context>

<specifics>
## Specific Ideas

- **"Learning service mesh patterns"** (from PROJECT.md): Phase 6 is the culmination of the Istio learning goal — observability, traffic control, circuit breaking are the payoff
- **Game lifecycle as the trace story**: A single game traced end-to-end (matchmaker schedules → engine A moves → engine B moves → ... → game complete → PG write → ES sync → Elo update) is the showcase trace that proves INFRA-05
- **One-pod-per-concern enabling observability**: Phase 5's topology decision (D-01, specifics section) was explicitly motivated by making Phase 6's observability story cleaner — each service independently observable in Kiali/Grafana

</specifics>

<deferred>
## Deferred Ideas

- **Alerting rules** — Prometheus alerting (PagerDuty, Slack webhooks) is production-grade and beyond local dev scope
- **Log aggregation** (Loki/EFK) — structured logging to a central store; not in INFRA-04/05/06 requirements
- **Canary deployments / traffic shifting** (INFRA-08) — v2 requirement, not Phase 6
- **Horizontal pod autoscaling** (INFRA-09) — v2 requirement
- **Fault injection testing** — Istio fault injection for chaos engineering; interesting but not in requirements
- **Custom OTel sampling strategies** — Head-based or tail-based sampling; all-in-one Jaeger with full sampling is fine for local dev volume

None — discussion stayed within phase scope

</deferred>

---

*Phase: 06-service-mesh-observability*
*Context gathered: 2026-04-06*
