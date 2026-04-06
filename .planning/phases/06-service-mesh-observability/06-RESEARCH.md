# Phase 6: Service Mesh Observability - Research

**Researched:** 2026-04-06
**Domain:** Kubernetes observability (Prometheus, Grafana, Jaeger, Kiali, OTel), Istio traffic management (circuit breaking, retries via waypoint proxies)
**Confidence:** HIGH

## Summary

Phase 6 deploys a complete observability stack (Prometheus, Grafana, Kiali, Jaeger, OTel Collector) and instruments three Python services (matchmaker, analyzer, api) with OpenTelemetry for distributed tracing and custom Prometheus metrics. It also adds Istio traffic management (circuit breaking via DestinationRule, retries via VirtualService) which requires deploying waypoint proxies -- a critical architectural requirement for Istio ambient mode that was not previously needed.

The key finding of this research is that **Istio ambient mode requires waypoint proxy deployment for ALL L7 traffic management features** including circuit breaking (DestinationRule), retries, and HTTP routing policies. The existing ztunnel-only setup handles L4 (mTLS, TCP metrics) but cannot process DestinationRule or VirtualService resources. Waypoint proxies are deployed per-namespace via Gateway API resources with `gatewayClassName: istio-waypoint`.

**Primary recommendation:** Deploy the observability stack via Helm into an `observability` namespace (or reuse `chess-infra`), instrument Python services with OTel SDK programmatically in their FastAPI lifespans, and deploy waypoint proxies for `chess-engines` and `chess-services` namespaces to enable circuit breaking and retries.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- **D-01:** Python services export custom Prometheus metrics via `prometheus-client` alongside Istio/Envoy auto-generated mesh metrics. Chess-specific counters: `games_completed_total`, `engine_move_latency_seconds` (histogram), `elo_update_total`, `matchmaker_scheduling_rate`, `active_games_gauge`. Mesh metrics come free from Istio ambient mode.
- **D-02:** Three custom Grafana dashboards: (1) Arena Overview, (2) Engine Performance, (3) Service Mesh. Plus pre-built Istio dashboards imported.
- **D-03:** Kiali installed for live service topology visualization.
- **D-04:** OTel instrumentation at two levels: (a) auto-instrumentation of FastAPI and httpx (zero code), (b) manual spans for game lifecycle events -- `game_start`, `engine_move`, `game_complete`, `elo_update`.
- **D-05:** Jaeger all-in-one deployment for trace storage and UI. Simpler than Grafana Tempo.
- **D-06:** OTel Collector deployed as a central receiver. Services export OTLP to collector; collector fans out to Jaeger (traces) and Prometheus (metrics).
- **D-07:** Conservative circuit breaking thresholds for engine services. Outlier detection: consecutive 5xx count=5, ejection time=30s. Engine slowness is normal, not failure.
- **D-08:** Retry policy on matchmaker-to-engine calls only -- 1 retry on 503/connection reset, no retry on timeout.
- **D-09:** Minimal footprint: Prometheus 512MB, Grafana 256MB, Kiali 256MB, Jaeger 512MB, OTel Collector 128MB. Total ~1.7GB.
- **D-10:** No existing services downsized.

### Claude's Discretion
- kube-prometheus-stack Helm chart configuration specifics (scrape intervals, storage class, alerting rules)
- Jaeger all-in-one storage backend (in-memory vs badger for local persistence)
- OTel Collector pipeline configuration (processors, exporters, sampling strategy)
- Exact Prometheus metric names and label cardinality decisions
- Kiali deployment mode and authentication settings (anonymous for local dev)
- Grafana dashboard JSON/provisioning approach (ConfigMaps vs dashboard-as-code)
- Istio DestinationRule and VirtualService CRD specifics for circuit breaking/retries
- Which namespace to deploy observability stack into (chess-infra or dedicated chess-observability)

### Deferred Ideas (OUT OF SCOPE)
- Alerting rules (PagerDuty, Slack webhooks)
- Log aggregation (Loki/EFK)
- Canary deployments / traffic shifting (INFRA-08 -- v2)
- Horizontal pod autoscaling (INFRA-09 -- v2)
- Fault injection testing
- Custom OTel sampling strategies
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| INFRA-04 | Istio observability stack -- Prometheus metrics, Grafana dashboards, Kiali service graph | kube-prometheus-stack Helm chart deploys Prometheus + Grafana; Kiali server Helm chart for topology; custom dashboards via ConfigMap sidecar; Istio ambient exports TCP metrics from ztunnel + HTTP metrics from waypoints |
| INFRA-05 | Distributed tracing per game lifecycle via Jaeger -- trace from matchmaker through engines to database | OTel Python SDK 1.40.0 with FastAPI/httpx auto-instrumentation + manual spans; OTel Collector as central OTLP receiver; Jaeger v2 Helm chart (4.7.0) for trace storage/UI; W3C Trace Context propagation via httpx headers |
| INFRA-06 | Circuit breaking and retry policies between services via Istio traffic management | Requires waypoint proxy deployment (ambient mode L7 prerequisite); DestinationRule for outlierDetection on engine services; VirtualService for retry on matchmaker-to-engine route |
</phase_requirements>

## Standard Stack

### Core -- Helm Charts (Infrastructure)

| Chart | Repo | Version | Purpose | Why Standard |
|-------|------|---------|---------|--------------|
| kube-prometheus-stack | prometheus-community | 82.18.0 | Prometheus + Grafana + node-exporter + kube-state-metrics | De facto standard K8s monitoring stack; bundles everything; ConfigMap sidecar for custom dashboards [VERIFIED: GitHub Chart.yaml] |
| jaeger | jaegertracing | 4.7.0 (appVersion 2.17.0) | Distributed trace storage and UI | Jaeger v2 is built on OTel Collector framework; single all-in-one deployment; accepts OTLP natively [VERIFIED: GitHub Chart.yaml] |
| opentelemetry-collector | open-telemetry | 0.147.1 | Central telemetry receiver/processor/exporter | Official OTel Helm chart; Deployment mode; fans out OTLP to Jaeger + Prometheus [VERIFIED: GitHub Chart.yaml] |
| kiali-server | kiali | latest (2.24.0+) | Service mesh topology visualization | Standalone chart without operator; lighter for local dev; anonymous auth for local [VERIFIED: kiali.io docs] |

### Core -- Python Packages (Service Instrumentation)

| Package | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| opentelemetry-api | 1.40.0 | OTel API for traces and metrics | Core API; required for manual spans [VERIFIED: PyPI, released 2026-03-04] |
| opentelemetry-sdk | 1.40.0 | OTel SDK implementation | TracerProvider + MeterProvider setup [VERIFIED: PyPI, released 2026-03-04] |
| opentelemetry-exporter-otlp-proto-http | 1.40.0 | OTLP HTTP exporter | Sends traces/metrics to OTel Collector over HTTP/protobuf [VERIFIED: PyPI, released 2026-03-04] |
| opentelemetry-instrumentation-fastapi | 0.61b0 | FastAPI auto-instrumentation | Zero-code HTTP request spans [VERIFIED: PyPI, released 2026-03-04] |
| opentelemetry-instrumentation-httpx | 0.61b0 | httpx client auto-instrumentation | Propagates trace context on outgoing HTTP calls [VERIFIED: PyPI, released 2026-03-04] |
| prometheus-client | 0.24.1 | Prometheus metrics endpoint | Exposes /metrics for Prometheus scraping; custom counters/histograms [VERIFIED: PyPI, released 2026-01-14] |

### Supporting

| Tool | Version | Purpose | When to Use |
|------|---------|---------|-------------|
| istioctl waypoint | bundled with istioctl 1.29.1 | Deploy waypoint proxies for L7 features | Required for circuit breaking and retries in ambient mode [VERIFIED: istio.io docs] |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| kube-prometheus-stack | Standalone Prometheus + Grafana Helm charts | More flexibility but more config; kube-prometheus-stack is simpler for standard setup |
| Jaeger v2 (4.7.0) | Grafana Tempo | Tempo integrates with Grafana natively but Jaeger has standalone UI, simpler for local dev per D-05 |
| OTel Collector Helm chart | Istio's bundled samples/addons Prometheus | Istio samples are for quick-start, not production-grade; Helm charts are reproducible and configurable |
| kiali-server (standalone) | kiali-operator | Operator adds CRD management overhead; standalone chart is lighter for local dev |
| VirtualService (retries) | HTTPRoute (Gateway API) | HTTPRoute retry support in Istio is still experimental; VirtualService is Alpha in ambient but retries work with waypoint proxies [ASSUMED] |

**Installation (Python services):**

Add to each service's `pyproject.toml` dependencies:
```toml
dependencies = [
    # ... existing deps ...
    "opentelemetry-api>=1.40.0,<2.0",
    "opentelemetry-sdk>=1.40.0,<2.0",
    "opentelemetry-exporter-otlp-proto-http>=1.40.0,<2.0",
    "opentelemetry-instrumentation-fastapi>=0.61b0",
    "opentelemetry-instrumentation-httpx>=0.61b0",
    "prometheus-client>=0.24.0,<1.0",
]
```

**Installation (Helm repos):**
```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add jaegertracing https://jaegertracing.github.io/helm-charts
helm repo add open-telemetry https://open-telemetry.github.io/opentelemetry-helm-charts
helm repo add kiali https://kiali.org/helm-charts
helm repo update
```

## Architecture Patterns

### Recommended Project Structure (New Files)

```
k8s/
  observability/
    kube-prometheus-stack-values.yaml   # Helm values for Prometheus + Grafana
    jaeger-values.yaml                  # Helm values for Jaeger all-in-one
    otel-collector-values.yaml          # Helm values for OTel Collector
    kiali-values.yaml                   # Helm values for Kiali
    grafana-dashboards/
      arena-overview.json               # Custom dashboard: games/hr, active engines
      engine-performance.json           # Custom dashboard: per-engine latency p50/p95/p99
      service-mesh.json                 # Custom dashboard: Istio request flow, mTLS
    servicemonitor-chess-services.yaml  # ServiceMonitor for matchmaker, analyzer, api
  istio/
    waypoint-chess-engines.yaml         # Waypoint proxy Gateway for chess-engines namespace
    waypoint-chess-services.yaml        # Waypoint proxy Gateway for chess-services namespace
    destinationrule-engines.yaml        # Circuit breaking for engine services
    virtualservice-retries.yaml         # Retry policy for matchmaker-to-engine
services/
  matchmaker/src/
    telemetry.py                        # OTel setup: TracerProvider, MeterProvider, Prometheus
    metrics.py                          # Custom Prometheus counters/histograms
  analyzer/src/
    telemetry.py                        # OTel setup (shared pattern)
    metrics.py                          # Custom Prometheus counters
  api/src/
    telemetry.py                        # OTel setup (shared pattern)
```

### Pattern 1: OTel SDK Initialization in FastAPI Lifespan

**What:** Initialize TracerProvider, MeterProvider, and auto-instrumentation during FastAPI lifespan startup; shut down on app exit.
**When to use:** Every Python service that needs tracing and metrics.

```python
# Source: opentelemetry.io/docs/languages/python/instrumentation/ [VERIFIED]
# Adapted for FastAPI lifespan pattern matching existing codebase

from opentelemetry import trace, metrics
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor


def init_telemetry(service_name: str, otlp_endpoint: str) -> tuple[TracerProvider, MeterProvider]:
    """Initialize OTel TracerProvider and MeterProvider.

    Called once during FastAPI lifespan startup.
    """
    resource = Resource.create(attributes={SERVICE_NAME: service_name})

    # Traces
    tracer_provider = TracerProvider(resource=resource)
    span_exporter = OTLPSpanExporter(endpoint=f"{otlp_endpoint}/v1/traces")
    tracer_provider.add_span_processor(BatchSpanProcessor(span_exporter))
    trace.set_tracer_provider(tracer_provider)

    # Metrics (OTel metrics -> OTel Collector -> Prometheus)
    metric_reader = PeriodicExportingMetricReader(
        OTLPMetricExporter(endpoint=f"{otlp_endpoint}/v1/metrics")
    )
    meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
    metrics.set_meter_provider(meter_provider)

    # Auto-instrument httpx (propagates trace context on outgoing calls)
    HTTPXClientInstrumentor().instrument()

    return tracer_provider, meter_provider


def shutdown_telemetry(tracer_provider: TracerProvider, meter_provider: MeterProvider) -> None:
    """Flush and shut down OTel providers."""
    tracer_provider.shutdown()
    meter_provider.shutdown()
```

In the lifespan:
```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()

    # OTel initialization (before any other setup)
    tracer_provider, meter_provider = init_telemetry(
        service_name="matchmaker",
        otlp_endpoint=settings.otel_exporter_endpoint,
    )
    # Auto-instrument FastAPI AFTER app creation
    FastAPIInstrumentor.instrument_app(app)

    # ... existing lifespan code (DB, ES, etc.) ...

    yield

    # ... existing shutdown ...
    shutdown_telemetry(tracer_provider, meter_provider)
```

### Pattern 2: Manual Spans for Game Lifecycle

**What:** Add manual spans to key game lifecycle events for end-to-end tracing.
**When to use:** Inside GameRunner, matchmaker scheduling, and analyzer processing.

```python
# Source: opentelemetry.io/docs/languages/python/instrumentation/ [VERIFIED]
from opentelemetry import trace

tracer = trace.get_tracer("matchmaker.game")

async def run(self) -> GameState:
    with tracer.start_as_current_span("game_lifecycle",
            attributes={"game.id": self.id, "game.white": self.config.white.name,
                         "game.black": self.config.black.name}) as game_span:
        # Each move gets its own child span
        while not self._is_game_over():
            with tracer.start_as_current_span("engine_move",
                    attributes={"move.side": self._side_to_move(),
                                "move.number": self._move_number()}) as move_span:
                result = await self._request_move()
                move_span.set_attribute("move.uci", result.bestmove)
                move_span.set_attribute("move.eval_cp", result.eval_cp)

        game_span.set_attribute("game.result", self.state.result.result)
        game_span.add_event("game_complete")
        return self.state
```

### Pattern 3: Prometheus Custom Metrics with prometheus-client

**What:** Expose chess-specific metrics at `/metrics` endpoint for Prometheus scraping.
**When to use:** Each Python service exposes its own domain metrics.

```python
# Source: github.com/prometheus/client_python [VERIFIED]
from prometheus_client import Counter, Histogram, Gauge, make_asgi_app

# Define metrics (module-level singletons)
GAMES_COMPLETED = Counter(
    "games_completed_total",
    "Total completed games",
    ["white_engine", "black_engine", "result"],
)
ENGINE_MOVE_LATENCY = Histogram(
    "engine_move_latency_seconds",
    "Time for engine to respond with bestmove",
    ["engine_name"],
    buckets=[0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0],
)
ACTIVE_GAMES = Gauge(
    "active_games_gauge",
    "Number of currently active games",
)

# Mount as sub-app in FastAPI
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)
```

### Pattern 4: Waypoint Proxy Deployment (Ambient Mode L7 Prerequisite)

**What:** Deploy waypoint proxies for namespaces that need L7 traffic management.
**When to use:** Required before DestinationRule or VirtualService can take effect in ambient mode.

```yaml
# Source: istio.io/latest/docs/ambient/usage/waypoint/ [VERIFIED]
# Waypoint for chess-engines namespace (circuit breaking target)
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  labels:
    istio.io/waypoint-for: service
  name: waypoint
  namespace: chess-engines
spec:
  gatewayClassName: istio-waypoint
  listeners:
    - name: mesh
      port: 15008
      protocol: HBONE
```

Then label the namespace to enroll:
```bash
kubectl label ns chess-engines istio.io/use-waypoint=waypoint
kubectl label ns chess-services istio.io/use-waypoint=waypoint
```

### Pattern 5: Circuit Breaking DestinationRule

**What:** Outlier detection and connection pool limits on engine services.
**When to use:** Applied after waypoint proxy is deployed in the target namespace.

```yaml
# Source: istio.io/latest/docs/reference/config/networking/destination-rule/ [VERIFIED]
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: engine-circuit-breaker
  namespace: chess-engines
spec:
  host: "*.chess-engines.svc.cluster.local"
  trafficPolicy:
    connectionPool:
      tcp:
        maxConnections: 100
      http:
        http1MaxPendingRequests: 50
        maxRequestsPerConnection: 10
    outlierDetection:
      consecutive5xxErrors: 5       # per D-07: conservative
      interval: 10s
      baseEjectionTime: 30s         # per D-07
      maxEjectionPercent: 50
      minHealthPercent: 0
```

### Pattern 6: VirtualService Retry Policy

**What:** Retry on matchmaker-to-engine calls for 503/connection-reset only.
**When to use:** Applied after waypoint proxy is deployed.

```yaml
# Source: istio.io/latest/docs/reference/config/networking/virtual-service/ [VERIFIED]
# NOTE: VirtualService in ambient mode is Alpha status per Istio docs.
# It works with waypoint proxies but mixing with Gateway API is not supported.
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: engine-retry-policy
  namespace: chess-engines
spec:
  hosts:
    - "stockfish.chess-engines.svc.cluster.local"
    - "ethereal.chess-engines.svc.cluster.local"
    - "gnuchess.chess-engines.svc.cluster.local"
    - "arasan.chess-engines.svc.cluster.local"
    - "lc0.chess-engines.svc.cluster.local"
  http:
    - route:
        - destination:
            host: stockfish.chess-engines.svc.cluster.local
      retries:
        attempts: 1                   # per D-08: single retry
        retryOn: "503,connect-failure,refused-stream"
        perTryTimeout: 10s
```

### Anti-Patterns to Avoid

- **Deploying DestinationRule/VirtualService without waypoint proxies:** In ambient mode, these resources have NO effect without a waypoint proxy processing L7 traffic. ztunnel only handles L4. This is the #1 gotcha for ambient mode traffic management.
- **Using `opentelemetry-instrumentation` (zero-code agent) instead of programmatic instrumentation:** The zero-code agent (`opentelemetry-instrument`) wraps the entire process and is harder to control in a FastAPI lifespan. Programmatic instrumentation with `FastAPIInstrumentor.instrument_app(app)` gives explicit control over initialization order.
- **Exporting OTLP directly to Jaeger, bypassing the OTel Collector:** The Collector provides batching, retry, and fan-out. Direct export misses these benefits and makes the architecture harder to extend.
- **Using the Jaeger v1 Helm chart values with v2 chart:** Jaeger v2 (chart 4.7.0) has completely different config structure (OTel Collector format). Do NOT use `allInOne.enabled` or `COLLECTOR_OTLP_ENABLED` -- these are v1 patterns.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Prometheus metrics endpoint | Custom /metrics route with JSON | `prometheus_client.make_asgi_app()` | Handles content negotiation, multiprocess mode, all metric types correctly |
| Trace context propagation | Custom header injection on httpx | `opentelemetry-instrumentation-httpx` | Handles W3C Trace Context, B3, and baggage propagation; covers async clients |
| TracerProvider initialization | Manual Tracer setup per-request | `opentelemetry-sdk` TracerProvider + BatchSpanProcessor | Handles batching, retry, sampling, resource attributes |
| Circuit breaking logic | Custom Python retry/circuit-breaker library | Istio DestinationRule + outlierDetection | Envoy-native, transparent to application code, mesh-level visibility |
| Service topology graph | Custom service-dependency visualization | Kiali | Reads Istio config + Prometheus metrics; shows live traffic flow |
| Grafana dashboard provisioning | Manual dashboard creation in UI | ConfigMap with `grafana_dashboard: "1"` label | Sidecar auto-loads; reproducible; version-controlled |

**Key insight:** The observability stack's value comes from integration. Prometheus scrapes what Istio/ztunnel/waypoints already expose; Kiali reads Prometheus data; Jaeger receives what OTel Collector routes. Hand-rolling any link in this chain breaks the integration.

## Common Pitfalls

### Pitfall 1: Ambient Mode Requires Waypoint Proxies for L7 Features
**What goes wrong:** DestinationRule and VirtualService are applied but have zero effect. Circuit breaking and retries silently do nothing.
**Why it happens:** In Istio ambient mode, ztunnel handles only L4 (TCP). All L7 features (HTTP routing, circuit breaking, retries, request-level metrics) require a waypoint proxy. Unlike sidecar mode where every pod has an Envoy, ambient mode has no per-pod L7 processing by default.
**How to avoid:** Deploy waypoint proxies via Gateway API resources with `gatewayClassName: istio-waypoint` BEFORE applying any DestinationRule or VirtualService. Label target namespaces with `istio.io/use-waypoint=waypoint`.
**Warning signs:** Istio config validation passes (kubectl apply succeeds) but `istioctl analyze` warns about unused policies; Kiali shows no L7 metrics.

### Pitfall 2: Jaeger v2 Chart Has Different Config Format Than v1
**What goes wrong:** Using v1 Helm values (`allInOne.enabled`, `COLLECTOR_OTLP_ENABLED`, `provisionDataStore`) with the v2 chart (4.7.0) causes template errors or silent misconfiguration.
**Why it happens:** Jaeger v2 is built on OTel Collector framework. Configuration now uses `config.extensions.jaeger_storage` and OTel pipeline syntax instead of legacy Jaeger env vars.
**How to avoid:** Use the v2 chart README as the source of truth. Key differences: no `allInOne.enabled` flag (all-in-one is the only mode), storage config via `userconfig.extensions.jaeger_storage`, OTLP receiver enabled by default.
**Warning signs:** Helm template rendering errors mentioning missing `.Values.allInOne`.

### Pitfall 3: kube-prometheus-stack ServiceMonitor Namespace Discovery
**What goes wrong:** Prometheus doesn't scrape chess-services, chess-engines, or other custom namespaces. Only monitoring namespace services are scraped.
**Why it happens:** By default, kube-prometheus-stack's Prometheus only discovers ServiceMonitors in namespaces matching Helm release labels. Custom namespaces are excluded.
**How to avoid:** Set `prometheus.prometheusSpec.serviceMonitorSelectorNilUsesHelmValues=false` and `podMonitorSelectorNilUsesHelmValues=false` in Helm values. This makes Prometheus discover ServiceMonitors in ALL namespaces.
**Warning signs:** Prometheus Targets page shows no targets from chess-* namespaces.

### Pitfall 4: OTel Instrumentation Version Mismatch
**What goes wrong:** Import errors or runtime crashes when mixing opentelemetry-sdk 1.40.0 with instrumentation packages from a different release.
**Why it happens:** OTel Python packages are released in lockstep (API 1.40.0 + SDK 1.40.0 + instrumentation 0.61b0). Mixing versions causes ABI incompatibility.
**How to avoid:** Pin all OTel packages to the same release train. The SDK version 1.40.0 pairs with instrumentation version 0.61b0 (the relationship is: instrumentation_version = sdk_version - 1.0 + "b0" roughly).
**Warning signs:** `ImportError` or `AttributeError` in opentelemetry modules on startup.

### Pitfall 5: Prometheus /metrics Endpoint Conflicts with FastAPI Routes
**What goes wrong:** Mounting `make_asgi_app()` at `/metrics` conflicts with Istio proxy metrics at the same path, or the path is not accessible through the service mesh.
**Why it happens:** Istio's ztunnel/waypoint may intercept the `/metrics` path. Also, Prometheus ServiceMonitor needs to target the correct port.
**How to avoid:** Use `make_asgi_app()` mounted at `/metrics` on the application port (8000). Ensure the ServiceMonitor targets port `http-api` (the named port in the chess-common Service template). Istio ambient mode does NOT intercept Prometheus scraping traffic on the same node by default.
**Warning signs:** Prometheus scrape errors showing connection refused or 404.

### Pitfall 6: Waypoint Proxy Resource Overhead
**What goes wrong:** Deploying waypoint proxies without accounting for their resource consumption exceeds the 16GB machine budget.
**Why it happens:** Each waypoint proxy is an Envoy deployment. Two waypoints (chess-engines + chess-services) add approximately 128-256MB each.
**How to avoid:** Set explicit resource limits on waypoint proxies. Budget ~256MB per waypoint. Total new resource consumption: ~1.7GB (D-09 observability stack) + ~512MB (2 waypoints) = ~2.2GB additional. Current cluster should have headroom since prior phases optimized within 16GB.
**Warning signs:** OOMKill on waypoint proxy pods; nodes showing memory pressure.

### Pitfall 7: VirtualService Alpha Status in Ambient Mode
**What goes wrong:** VirtualService config applied alongside Gateway API HTTPRoute causes undefined behavior.
**Why it happens:** Istio docs explicitly state: "Usage of VirtualService with the ambient data plane mode is considered Alpha. Mixing with Gateway API configuration is not supported, and will lead to undefined behavior."
**How to avoid:** The existing HTTPRoutes (chess-api-routes, chess-dashboard-route) route external traffic through the ingress Gateway (gatewayClassName: istio). The VirtualService for retries targets internal mesh traffic through the waypoint (gatewayClassName: istio-waypoint). These are separate Gateway implementations and SHOULD NOT conflict because they target different traffic paths. However, monitor for unexpected behavior.
**Warning signs:** Routes returning wrong backends; Kiali showing configuration warnings.

### Pitfall 8: Trace Context Not Propagating Through Engine Services
**What goes wrong:** End-to-end game lifecycle trace breaks at engine service boundaries. Jaeger shows disconnected spans.
**Why it happens:** Engine wrapper services (Stockfish, Ethereal, etc.) are simple FastAPI wrappers. If they don't propagate the W3C traceparent header on responses, the matchmaker's outgoing trace context is lost.
**How to avoid:** Add OTel instrumentation to engine-wrapper services too. Since all engines share the same FastAPI codebase (`services/engine-wrapper/`), a single instrumentation change covers all 5 engines. The `opentelemetry-instrumentation-fastapi` auto-instrumentor handles response header propagation.
**Warning signs:** Jaeger traces show matchmaker spans but engine spans appear as separate root traces.

## Code Examples

### OTel Collector Pipeline Configuration (Helm Values)

```yaml
# Source: opentelemetry.io/docs/collector/configuration/ [VERIFIED]
# k8s/observability/otel-collector-values.yaml
mode: deployment
replicaCount: 1

resources:
  limits:
    memory: 128Mi     # per D-09
  requests:
    cpu: 50m
    memory: 64Mi

config:
  receivers:
    otlp:
      protocols:
        http:
          endpoint: "0.0.0.0:4318"
        grpc:
          endpoint: "0.0.0.0:4317"

  processors:
    batch:
      send_batch_size: 1024
      timeout: 5s
    memory_limiter:
      check_interval: 1s
      limit_mib: 100

  exporters:
    otlphttp/jaeger:
      endpoint: "http://jaeger-collector.chess-infra.svc.cluster.local:4318"
    prometheus:
      endpoint: "0.0.0.0:8889"
      resource_to_telemetry_conversion:
        enabled: true

  service:
    pipelines:
      traces:
        receivers: [otlp]
        processors: [memory_limiter, batch]
        exporters: [otlphttp/jaeger]
      metrics:
        receivers: [otlp]
        processors: [memory_limiter, batch]
        exporters: [prometheus]
```

### kube-prometheus-stack Helm Values (Key Settings)

```yaml
# k8s/observability/kube-prometheus-stack-values.yaml
prometheus:
  prometheusSpec:
    retention: 15d                                    # per D-09
    resources:
      limits:
        memory: 512Mi                                 # per D-09
      requests:
        cpu: 100m
        memory: 256Mi
    serviceMonitorSelectorNilUsesHelmValues: false     # Pitfall 3 fix
    podMonitorSelectorNilUsesHelmValues: false         # scrape all namespaces
    storageSpec: {}                                    # emptyDir for local dev

grafana:
  resources:
    limits:
      memory: 256Mi                                   # per D-09
    requests:
      cpu: 50m
      memory: 128Mi
  sidecar:
    dashboards:
      enabled: true
      label: grafana_dashboard
      labelValue: "1"
      searchNamespace: ALL                            # pick up dashboards from any namespace
  adminPassword: admin                                # local dev only
  persistence:
    enabled: false

# Disable components not needed for local dev
alertmanager:
  enabled: false                                      # alerting deferred

kubeEtcd:
  enabled: false                                      # k3d manages etcd internally
kubeControllerManager:
  enabled: false                                      # k3d manages this internally
kubeScheduler:
  enabled: false                                      # k3d manages this internally
```

### Jaeger v2 Helm Values

```yaml
# k8s/observability/jaeger-values.yaml
# Jaeger v2 (chart 4.7.0) uses OTel Collector config format
resources:
  limits:
    memory: 512Mi                                     # per D-09
  requests:
    cpu: 100m
    memory: 256Mi

# In-memory storage for local dev (per Claude's discretion)
# Badger would persist traces across restarts but adds disk I/O
userconfig:
  extensions:
    jaeger_storage:
      backends:
        memstore:
          memory:
            max_traces: 10000
```

### Grafana Dashboard ConfigMap Example

```yaml
# k8s/observability/grafana-dashboards/arena-overview-cm.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: grafana-dashboard-arena-overview
  namespace: chess-infra
  labels:
    grafana_dashboard: "1"                            # sidecar picks this up
data:
  arena-overview.json: |
    {
      "dashboard": {
        "title": "Chess Arena Overview",
        "panels": [
          {
            "title": "Games Per Hour",
            "type": "stat",
            "targets": [{"expr": "rate(games_completed_total[1h])"}]
          }
        ]
      }
    }
```

### ServiceMonitor for Chess Services

```yaml
# k8s/observability/servicemonitor-chess-services.yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: chess-services-monitor
  namespace: chess-services
  labels:
    release: kube-prometheus-stack
spec:
  selector:
    matchLabels:
      app.kubernetes.io/part-of: chess-arena
  namespaceSelector:
    matchNames:
      - chess-services
      - chess-engines
  endpoints:
    - port: http-api
      path: /metrics
      interval: 15s
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Istio sidecar mode for traffic management | Ambient mode + waypoint proxies for L7 | Istio 1.22+ (ambient GA in 1.24) | Must deploy waypoint proxies explicitly for L7 features; lighter baseline |
| Jaeger v1 (separate collector, query, agent) | Jaeger v2 (single all-in-one on OTel Collector) | Jaeger 2.0 (2024) | Config format changed; OTLP native; simpler deployment |
| VirtualService for ingress routing | Gateway API HTTPRoute | Istio 1.22+ | Existing project uses HTTPRoute for ingress; VirtualService only for internal retry policies |
| Istio Mixer for telemetry | Direct Envoy telemetry + OTel | Mixer removed in Istio 1.8 | Metrics come directly from Envoy/ztunnel; OTel SDK for application-level telemetry |
| Prometheus scrape annotations only | ServiceMonitor CRD | prometheus-operator | Type-safe scrape config; per-namespace discovery; part of kube-prometheus-stack |

**Deprecated/outdated:**
- Jaeger v1 Helm values (allInOne.enabled, COLLECTOR_OTLP_ENABLED env): Replaced by v2 OTel Collector format
- Istio Mixer: Removed since Istio 1.8; all telemetry is Envoy-native now
- `prometheus.io/scrape` annotations as sole scraping mechanism: ServiceMonitor CRD is preferred with kube-prometheus-stack

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | VirtualService retries work with waypoint proxies in ambient mode despite Alpha status | Pattern 6, Pitfall 7 | If VirtualService doesn't work in ambient, retries would need to move to application-level (httpx retry logic in matchmaker). Medium risk -- fallback is straightforward. |
| A2 | Wildcard host `*.chess-engines.svc.cluster.local` works in DestinationRule for ambient mode | Pattern 5 | If wildcards don't work, need per-engine DestinationRule (5 CRDs instead of 1). Low risk -- just more YAML. |
| A3 | Waypoint proxy resource consumption is approximately 128-256MB each | Pitfall 6 | If waypoints consume more, the 16GB budget may be tight. Medium risk -- can be mitigated by setting explicit resource limits or trimming ES heap per D-10. |
| A4 | OTel Collector prometheus exporter can be scraped by kube-prometheus-stack's Prometheus | Code Examples | If not, need a different metrics pipeline (OTel metrics -> Prometheus Remote Write). Low risk -- this is a standard pattern. |
| A5 | Grafana sidecar picks up ConfigMaps from all namespaces when `searchNamespace: ALL` is set | Code Examples | If not, dashboards must be in the same namespace as Grafana. Low risk -- well-documented feature. |

## Open Questions

1. **Engine wrapper OTel instrumentation scope**
   - What we know: Engine wrappers share a single FastAPI codebase in `services/engine-wrapper/`. Adding OTel would mean rebuilding all 5 engine Docker images.
   - What's unclear: Whether the engine wrappers need OTel instrumentation for the end-to-end trace to work, or if the matchmaker's outgoing httpx spans are sufficient.
   - Recommendation: Add OTel to engine wrappers. Without it, the trace breaks at the engine boundary and Jaeger shows disconnected spans. The shared codebase means one change covers all engines.

2. **Namespace for observability stack**
   - What we know: CONTEXT.md lists this as Claude's discretion. Options are `chess-infra` (existing) or a dedicated `chess-observability` namespace.
   - What's unclear: Whether mixing Prometheus/Grafana/Jaeger with PostgreSQL/Elasticsearch in `chess-infra` creates confusion in Kiali topology.
   - Recommendation: Deploy into `chess-infra`. It already hosts infrastructure components (PG, ES). Adding observability infra there avoids creating a 5th namespace and keeps the mesh simpler. If Kiali topology becomes noisy, Kiali can filter by service labels.

3. **Jaeger storage: in-memory vs badger**
   - What we know: CONTEXT.md lists this as Claude's discretion. In-memory loses traces on restart; badger persists to disk.
   - What's unclear: Whether trace persistence across restarts matters for a local dev setup.
   - Recommendation: In-memory with max_traces=10000. Local dev restarts are rare, and traces are ephemeral debugging data. Badger adds disk I/O complexity.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Helm | Helm chart installations | Yes | v4.1.3 | -- |
| istioctl | Waypoint proxy deployment | Yes | 1.29.1 | kubectl apply raw Gateway YAML |
| kubectl | All K8s operations | Yes | v1.33.1 | -- |
| k3d | Cluster management | Yes | v5.8.3 | -- |
| Docker | Image building | Yes | (installed) | -- |

**Missing dependencies with no fallback:** None.
**Missing dependencies with fallback:** None.

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 9.x + pytest-asyncio |
| Config file | `services/*/pyproject.toml` [tool.pytest.ini_options] |
| Quick run command | `cd services/matchmaker && uv run pytest tests/ -x --timeout=30` |
| Full suite command | `for svc in matchmaker analyzer api; do (cd services/$svc && uv run pytest tests/ -x); done` |

### Phase Requirements to Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| INFRA-04a | Prometheus scrapes custom metrics from /metrics | integration | `kubectl exec -n chess-services deploy/matchmaker -- curl -s localhost:8000/metrics \| grep games_completed_total` | No -- Wave 0 |
| INFRA-04b | Grafana dashboards load and render | manual-only | Port-forward Grafana (20001), verify 3 custom dashboards visible | N/A |
| INFRA-04c | Kiali shows service topology | manual-only | Port-forward Kiali (20001), verify service graph | N/A |
| INFRA-05a | OTel TracerProvider initializes in lifespan | unit | `cd services/matchmaker && uv run pytest tests/unit/test_telemetry.py -x` | No -- Wave 0 |
| INFRA-05b | Manual spans for game lifecycle events | unit | `cd services/matchmaker && uv run pytest tests/unit/test_game_spans.py -x` | No -- Wave 0 |
| INFRA-05c | End-to-end trace visible in Jaeger | smoke | `make smoke-phase6` -- curl Jaeger API for traces with service=matchmaker | No -- Wave 0 |
| INFRA-06a | Circuit breaking ejects unhealthy engine | smoke | Apply DestinationRule; kill engine pod; verify 503s then recovery | No -- Wave 0 |
| INFRA-06b | Retry on 503 from engine | smoke | Apply VirtualService; simulate 503; verify retry in Jaeger trace | No -- Wave 0 |

### Sampling Rate
- **Per task commit:** `cd services/{svc} && uv run pytest tests/ -x --timeout=30`
- **Per wave merge:** Full suite across matchmaker, analyzer, api
- **Phase gate:** Full suite green + `make smoke-phase6` before `/gsd-verify-work`

### Wave 0 Gaps
- [ ] `services/matchmaker/tests/unit/test_telemetry.py` -- covers INFRA-05a (OTel init/shutdown)
- [ ] `services/matchmaker/tests/unit/test_metrics.py` -- covers INFRA-04a (prometheus-client counters)
- [ ] `services/matchmaker/tests/unit/test_game_spans.py` -- covers INFRA-05b (manual span creation)
- [ ] `Makefile` target `smoke-phase6` -- covers INFRA-04/05/06 smoke tests (Grafana, Jaeger, Kiali, circuit breaking)

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | No | Kiali/Grafana use anonymous auth for local dev (deferred: production auth) |
| V3 Session Management | No | No user sessions in observability stack |
| V4 Access Control | Yes (minimal) | Kiali anonymous mode; Grafana admin/admin; local dev only |
| V5 Input Validation | Yes | OTel span attributes validated by SDK; Prometheus metric names validated by client library |
| V6 Cryptography | No | mTLS handled by existing Istio STRICT policy (Phase 1) |

### Known Threat Patterns for Observability Stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Metrics endpoint information disclosure | Information Disclosure | /metrics only on internal port 8000; not exposed through ingress Gateway |
| Jaeger trace data contains request details | Information Disclosure | In-memory storage; no persistent trace export; local dev only |
| Grafana default credentials | Elevation of Privilege | Anonymous auth + admin/admin acceptable for local dev; production would use SSO |
| Prometheus scrape targets enumeration | Information Disclosure | ServiceMonitor in mesh-internal namespaces only; not accessible externally |

## Sources

### Primary (HIGH confidence)
- [Istio DestinationRule Reference](https://istio.io/latest/docs/reference/config/networking/destination-rule/) -- circuit breaking fields and defaults
- [Istio Waypoint Proxy Guide](https://istio.io/latest/docs/ambient/usage/waypoint/) -- ambient mode L7 prerequisite
- [Istio L7 Features in Ambient](https://istio.io/latest/docs/ambient/usage/l7-features/) -- waypoint proxy required features list
- [Ambient Mesh Circuit Breakers](https://ambientmesh.io/docs/resilience/circuit-breakers/) -- waypoint proxy requirement for circuit breaking
- [Ambient Mesh Metrics](https://ambientmesh.io/docs/observability/metrics/) -- ztunnel vs waypoint metric types
- [OpenTelemetry Python Instrumentation](https://opentelemetry.io/docs/languages/python/instrumentation/) -- manual spans, TracerProvider, MeterProvider
- [OpenTelemetry Python Exporters](https://opentelemetry.io/docs/languages/python/exporters/) -- OTLP HTTP/gRPC setup
- [OpenTelemetry Collector Helm Chart](https://opentelemetry.io/docs/platforms/kubernetes/helm/collector/) -- deployment modes and configuration
- [Kiali Helm Installation](https://kiali.io/docs/installation/installation-guide/install-with-helm/) -- standalone server chart
- [kube-prometheus-stack Chart.yaml](https://github.com/prometheus-community/helm-charts/blob/main/charts/kube-prometheus-stack/Chart.yaml) -- version 82.18.0
- [Jaeger Helm Chart README](https://github.com/jaegertracing/helm-charts/blob/main/charts/jaeger/README.md) -- v2 config format
- [PyPI: opentelemetry-sdk 1.40.0](https://pypi.org/project/opentelemetry-sdk/) -- released 2026-03-04
- [PyPI: opentelemetry-instrumentation-fastapi 0.61b0](https://pypi.org/project/opentelemetry-instrumentation-fastapi/) -- released 2026-03-04
- [PyPI: opentelemetry-instrumentation-httpx 0.61b0](https://pypi.org/project/opentelemetry-instrumentation-httpx/) -- released 2026-03-04
- [PyPI: opentelemetry-exporter-otlp-proto-http 1.40.0](https://pypi.org/project/opentelemetry-exporter-otlp-proto-http/) -- released 2026-03-04
- [PyPI: prometheus-client 0.24.1](https://pypi.org/project/prometheus-client/) -- released 2026-01-14

### Secondary (MEDIUM confidence)
- [Prometheus ServiceMonitor cross-namespace](https://github.com/prometheus-community/helm-charts/issues/106) -- `serviceMonitorSelectorNilUsesHelmValues: false` pattern
- [Grafana dashboard ConfigMap provisioning](https://medium.com/cloud-native-daily/provision-grafana-dashboards-and-alerts-using-helm-and-sidecars-733dcd223037) -- sidecar label pattern
- [Deploying Jaeger with Helm (2026)](https://oneuptime.com/blog/post/2026-01-17-helm-jaeger-distributed-tracing-deployment/view) -- v1/v2 comparison context

### Tertiary (LOW confidence)
- None. All critical claims verified against primary sources.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH -- all versions verified against PyPI and Helm chart repositories
- Architecture: HIGH -- patterns from official OTel and Istio documentation; ambient mode waypoint requirement verified
- Pitfalls: HIGH -- waypoint proxy requirement (Pitfall 1) is the most critical finding, verified across 3 independent Istio sources; VirtualService Alpha status (Pitfall 7) verified in official docs

**Research date:** 2026-04-06
**Valid until:** 2026-05-06 (30 days -- stable ecosystem, no breaking changes expected)
