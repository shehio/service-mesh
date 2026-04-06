# Phase 6: Service Mesh Observability - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-06
**Phase:** 06-service-mesh-observability
**Areas discussed:** Metrics & dashboards, Distributed tracing, Traffic management, Resource budget

---

## Metrics & Dashboards

| Option | Description | Selected |
|--------|-------------|----------|
| Custom + mesh (Recommended) | Add prometheus-client to services with chess-specific counters. Istio provides request rate/latency/error automatically. | ✓ |
| Mesh metrics only | Zero code changes. Rely on Istio auto-generated metrics only. | |

**User's choice:** Custom + mesh
**Notes:** None

| Option | Description | Selected |
|--------|-------------|----------|
| 3 dashboards (Recommended) | Arena Overview, Engine Performance, Service Mesh. Plus pre-built Istio dashboards. | ✓ |
| 1 combined dashboard | Single dashboard mixing chess and mesh metrics. | |
| Istio defaults only | Import pre-built Istio/Envoy dashboards only. | |

**User's choice:** 3 dashboards
**Notes:** None

| Option | Description | Selected |
|--------|-------------|----------|
| Yes, install Kiali (Recommended) | Live service graph with traffic flow. ~256MB RAM. | ✓ |
| Skip Kiali | Save ~256MB. Rely on Grafana only. | |

**User's choice:** Yes, install Kiali
**Notes:** None

---

## Distributed Tracing

| Option | Description | Selected |
|--------|-------------|----------|
| Game lifecycle spans (Recommended) | Auto-instrument FastAPI + httpx. Manual spans for game_start, engine_move, game_complete, elo_update. | ✓ |
| Auto-instrumentation only | Request-level spans only. No game semantic spans. | |
| Full manual spans | Deep spans for everything. Maximum visibility but significant code changes. | |

**User's choice:** Game lifecycle spans
**Notes:** None

| Option | Description | Selected |
|--------|-------------|----------|
| Jaeger (Recommended) | Standalone, simple UI, all-in-one mode. Lighter for local dev. | ✓ |
| Grafana Tempo | Unified Grafana experience. Heavier, needs object storage. | |
| You decide | Let Claude pick during planning. | |

**User's choice:** Jaeger
**Notes:** None

---

## Traffic Management

| Option | Description | Selected |
|--------|-------------|----------|
| Conservative thresholds (Recommended) | High outlier detection (5xx count=5, ejection 30s). Engine slowness is normal. | ✓ |
| Aggressive thresholds | Quick ejection (count=2, ejection 60s). Risk of false positives. | |
| You decide | Let Claude set thresholds during planning. | |

**User's choice:** Conservative thresholds
**Notes:** None

| Option | Description | Selected |
|--------|-------------|----------|
| Matchmaker→engine only (Recommended) | 1 retry on 503/reset. No retry on timeout (non-idempotent). | ✓ |
| All service pairs | Retry on every east-west call. Risk of retry storms. | |
| You decide | Let Claude determine per pair during planning. | |

**User's choice:** Matchmaker→engine only
**Notes:** None

---

## Resource Budget

| Option | Description | Selected |
|--------|-------------|----------|
| Minimal footprint (Recommended) | Prometheus 512MB, Grafana 256MB, Kiali 256MB, Jaeger 512MB, OTel Collector 128MB. ~1.7GB total. | ✓ |
| Comfortable footprint | Prometheus 1GB, Grafana 512MB, Kiali 512MB, Jaeger 1GB. ~3.2GB total. | |
| You decide | Let Claude optimize during planning. | |

**User's choice:** Minimal footprint
**Notes:** None

| Option | Description | Selected |
|--------|-------------|----------|
| No downsizing (Recommended) | Keep all current allocations. Address pressure during deployment verification. | ✓ |
| Trim ES heap | Reduce ES from 1GB to 512MB JVM heap. | |
| Run fewer engines | Drop 1-2 weaker engines. | |

**User's choice:** No downsizing
**Notes:** None

---

## Claude's Discretion

- kube-prometheus-stack Helm chart configuration
- Jaeger storage backend choice
- OTel Collector pipeline config
- Prometheus metric names and label cardinality
- Kiali deployment mode
- Grafana dashboard provisioning approach
- Istio DestinationRule/VirtualService CRD specifics
- Observability namespace decision

## Deferred Ideas

- Alerting rules (production-grade, beyond local dev)
- Log aggregation (Loki/EFK)
- Canary deployments / traffic shifting (v2)
- HPA (v2)
- Fault injection testing
- Custom OTel sampling strategies
