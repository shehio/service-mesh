# Technology Stack

**Project:** Chess Engine Arena on Kubernetes/Istio Service Mesh
**Domain:** Chess Engine Arena / Kubernetes Service Mesh
**Researched:** 2026-04-03
**Overall Confidence:** HIGH

---

## Recommended Stack

### Container Orchestration & Service Mesh

| Technology | Version | Purpose | Why Recommended | Confidence |
|------------|---------|---------|-----------------|------------|
| Kubernetes (via k3d) | 1.31+ | Container orchestration | k3d wraps k3s in Docker containers: fastest startup (~20s), lowest resource usage (~512MB), multi-node clusters trivially. Istio has official k3d setup docs. Better than minikube (heavier VM-based) or kind (no built-in ingress, slower networking). | HIGH |
| Istio (ambient mode) | 1.29.x | Service mesh: mTLS, observability, traffic control | Latest supported release (1.29.1, March 2026). Ambient mode reached GA/Stable in 1.24 -- use it over sidecar mode. Ambient eliminates per-pod sidecar overhead (up to 90% resource savings), no pod restarts needed to add to mesh, ztunnel handles L4 automatically. For a learning project, ambient is the modern path forward. | HIGH |
| Helm | 4.x | Package management for K8s | Helm 4 (Nov 2025) brings server-side apply, WebAssembly plugins, kstatus resource watching. Use a library chart for shared microservice templates to DRY up 5-6 engine services. | HIGH |
| Istio Gateway API | (bundled with Istio) | Ingress and traffic routing | Gateway API is the Kubernetes-standard replacement for Ingress. Istio implements it natively. Use instead of legacy Istio VirtualService where possible. | HIGH |

### Python Runtime & Framework

| Technology | Version | Purpose | Why Recommended | Confidence |
|------------|---------|---------|-----------------|------------|
| Python | 3.13.x | Runtime for all custom services | Mature for production in 2026, all major libraries support it, good async performance. Use `python:3.13-slim-bookworm` as Docker base. 3.12 is fallback if any library lags. Avoid 3.14 (too new, ecosystem not fully caught up). | HIGH |
| FastAPI | 0.135.x | REST API framework for all services | De facto standard for Python microservices. Async-native, auto-generated OpenAPI docs, Pydantic v2 validation (50x faster than v1). Python 3.10+ required (we exceed this). Surpassed Flask in GitHub stars late 2025. | HIGH |
| Pydantic | 2.12.x | Data validation and settings | FastAPI's validation layer. Use `pydantic-settings` for environment-based config (BaseSettings + .env files). v2 is required -- v1 support deprecated in FastAPI. | HIGH |
| Uvicorn | 0.34.x | ASGI server | Standard production server for FastAPI. Use `--workers` for multiprocess or pair with Gunicorn for process management in containers. | HIGH |
| uv | 0.9.x | Python package/project manager | 10-100x faster than pip. Replaces pip, pip-tools, virtualenv, and pyenv in one tool. Use `uv pip install` in Dockerfiles for dramatically faster builds. Supports pyproject.toml and lockfiles. The 2026 community consensus choice for application projects. | HIGH |

### Chess Domain Libraries

| Technology | Version | Purpose | Why Recommended | Confidence |
|------------|---------|---------|-----------------|------------|
| python-chess | 1.11.2 | Board representation, move validation, PGN, UCI communication | The definitive Python chess library. Provides `chess.engine.SimpleEngine.popen_uci()` for UCI engine communication, async support via asyncio, PGN reading/writing, Syzygy tablebase probing, FEN/SAN parsing. Thread-safe SimpleEngine class. No serious alternative exists. | HIGH |
| elote | 1.1.x | Elo/Glicko-2 rating calculations | Implements Elo, Glicko-1, Glicko-2, and TrueSkill. Built-in Arena concept for batch matchup processing. Use Glicko-2 over plain Elo -- reaches correct ratings faster, includes rating deviation and volatility metrics that add dashboard value. | MEDIUM |

### Chess Engines (Wrapped as Microservices)

| Engine | Version | License | GPU Required | Notes | Confidence |
|--------|---------|---------|-------------|-------|------------|
| Stockfish | 18 (Jan 2026) | GPL-3.0 | No (CPU NNUE) | Strongest open-source engine. +46 Elo over v17. New SFNNv10 architecture with threat inputs. Shared Memory feature ideal for container deployments. Build from source in Docker (multi-stage). | HIGH |
| Lc0 (Leela Chess Zero) | 0.31.x | GPL-3.0 | GPU preferred (CPU fallback) | Neural network engine. Fundamentally different style from Stockfish. Docker images exist for CUDA/cuDNN. CPU backend available but significantly weaker. For local dev, CPU mode is fine; GPU optional. | HIGH |
| Ethereal | Latest | GPL-3.0 | No | Strong open-source UCI engine. Different search/eval approach from Stockfish. Free and containerizable. | MEDIUM |
| GNU Chess | 6.2.x | GPL-3.0 | No | Classic engine. Weaker than modern NNUE engines but adds variety to matchups. Easy to containerize. | MEDIUM |
| Crafty | Latest | GPL-2.0 | No | Long-established UCI engine. Weaker but historically significant. Adds diversity. | LOW |

**Note on Komodo:** Komodo/Dragon is commercial (not open-source). Latest free version is very old (v9). Use only if you purchase a license. Recommend replacing with Ethereal or another open-source engine.

### Database Layer

| Technology | Version | Purpose | Why Recommended | Confidence |
|------------|---------|---------|-----------------|------------|
| PostgreSQL | 17.x | Game records, Elo history, structured data | Latest stable (17.7). Overhauled VACUUM, JSON_TABLE(), improved logical replication. Rock-solid for relational game data (moves, results, metadata, PGN storage). | HIGH |
| CloudNativePG | 1.29.x | PostgreSQL Kubernetes operator | CNCF Sandbox project. Community standard for Postgres on K8s. Handles failover, backups, rolling updates declaratively. Far better than raw StatefulSet management. Supports PostgreSQL 17. | HIGH |
| SQLAlchemy | 2.0.48 | Python ORM and database toolkit | Standard Python ORM. Native async support with `AsyncSession`. Use `postgresql+asyncpg://` connection string for async FastAPI integration. SQLAlchemy 2.1 beta available but stick with 2.0.x for stability. | HIGH |
| asyncpg | 0.31.0 | Async PostgreSQL driver | 5x faster than psycopg3 in benchmarks. Designed ground-up for asyncio. The recommended async driver for SQLAlchemy + PostgreSQL. | HIGH |
| Alembic | 1.18.4 | Database migrations | By SQLAlchemy's author. Autogenerate from models, supports async. Bulk reflection via PostgreSQL batched queries in latest version. | HIGH |

### Search & Analytics Layer

| Technology | Version | Purpose | Why Recommended | Confidence |
|------------|---------|---------|-----------------|------------|
| Elasticsearch | 8.x (8.17+) | Analytics, search, aggregations | Use 8.x, NOT 9.x. ES 9 requires upgrading the entire Elastic Stack simultaneously, has breaking TLS changes, and the Python client v9 won't work against ES 8. For a greenfield project, 8.x is stable and the ECK operator fully supports it. Upgrade to 9 later when ecosystem stabilizes. | HIGH |
| elasticsearch-py | 8.17.x | Python Elasticsearch client | Must match server major version. Use `elasticsearch[async]` for async support with FastAPI. Do NOT use v9.x client against v8.x server -- it will fail. | HIGH |
| ECK Operator | 2.x (latest 2.x) | Elasticsearch on Kubernetes | Official Elastic operator. Manages deployment, upgrades, scaling. ECK 3.0+ is for ES 9.x; stick with ECK 2.x for ES 8.x. | HIGH |

### Observability Stack

| Technology | Version | Purpose | Why Recommended | Confidence |
|------------|---------|---------|-----------------|------------|
| OpenTelemetry Python SDK | 1.40.0 | Distributed tracing, metrics from Python services | Industry standard. Istio's Envoy proxies export OTLP traces natively. Python services propagate trace context via OTel SDK. Use `opentelemetry-instrumentation-fastapi` for automatic FastAPI instrumentation. | HIGH |
| Prometheus | (via kube-prometheus-stack) | Metrics collection | Bundled in kube-prometheus-stack Helm chart. Istio exports metrics to Prometheus by default. PromQL for querying. | HIGH |
| Grafana | (via kube-prometheus-stack) | Dashboards and visualization | Pre-built Istio dashboards available. Custom dashboards for chess arena metrics (games/hour, engine performance, Elo trends). | HIGH |
| Kiali | (bundled with Istio) | Service mesh visualization | Shows service topology, traffic flow, error rates. Essential for understanding mesh behavior during learning. | HIGH |
| Jaeger or Tempo | Latest | Distributed trace storage/UI | Jaeger is simpler to set up locally; Grafana Tempo if you want Grafana-native trace viewing. Either integrates with OTel Collector. | MEDIUM |

### Web Dashboard (Frontend)

| Technology | Version | Purpose | Why Recommended | Confidence |
|------------|---------|---------|-----------------|------------|
| React | 19.x (19.2.4) | Frontend SPA framework | Stable, massive ecosystem, React Compiler reduces manual memoization. Dashboard needs: game replay, live board, charts, tables -- React handles all well. | HIGH |
| react-chessboard | 5.10.0 | Chessboard UI component | Most actively maintained React chessboard (updated Feb 2026). Responsive, customizable, FEN-driven. Handles game replay display. | MEDIUM |
| chess.js | 1.x | Client-side move validation and PGN parsing | Complements react-chessboard for client-side game logic. Lightweight. | MEDIUM |
| Recharts or Chart.js | Latest | Data visualization (Elo charts, opening stats) | Recharts is React-native and declarative. Chart.js via react-chartjs-2 is more flexible. Either works -- pick one. Recharts recommended for simpler React integration. | MEDIUM |
| Vite | 6.x | Build tooling | Standard React build tool in 2026. Fast HMR, ESM-native. Replaced Create React App entirely. | HIGH |
| TypeScript | 5.x | Type safety | Non-negotiable for dashboard code. Catches bugs early, better IDE experience. | HIGH |

### Inter-Service Communication

| Technology | Version | Purpose | Why Recommended | Confidence |
|------------|---------|---------|-----------------|------------|
| gRPC (grpcio) | 1.78+ | Engine-to-matchmaker and internal service communication | Binary serialization via protobuf, streaming support, lower latency than REST. Istio handles gRPC load balancing and observability natively. Use for internal service-to-service calls (matchmaker -> engine, analyzer -> engine). | HIGH |
| REST (FastAPI) | -- | External API and dashboard backend | REST for the public-facing API and dashboard. OpenAPI spec auto-generated. Use for human-facing endpoints. | HIGH |
| Protocol Buffers | 3.x | gRPC serialization | Define chess-specific message types (Position, Move, EngineResult, GameRecord). Shared .proto files across services. | HIGH |

**Pattern:** gRPC for internal service mesh communication, REST for external API. This is the standard microservices pattern in 2026 and plays to Istio's strengths.

### Development & CI Tools

| Tool | Version | Purpose | Notes | Confidence |
|------|---------|---------|-------|------------|
| k3d | 5.x | Local K8s cluster management | Wraps k3s in Docker. `k3d cluster create arena --servers 1 --agents 3` for a 4-node cluster in seconds. | HIGH |
| Skaffold | 2.x | Local K8s development workflow | Watches code, rebuilds images, redeploys automatically. Mature community, Helm support. Preferred over Tilt for CLI-first workflow. Tilt has nicer UI but Starlark config adds learning overhead. | MEDIUM |
| Docker | 27.x | Container runtime | Multi-stage builds: builder stage compiles wheels, runtime stage uses slim image. Target < 150MB per service image. | HIGH |
| pytest | 9.x | Python testing | With pytest-asyncio for async test support, pytest-docker for integration tests with containers. | HIGH |
| httpx | 0.28.x | Async HTTP test client | FastAPI's recommended test client. Async-native, HTTP/2 support. Use for integration testing service endpoints. | HIGH |
| Ruff | Latest | Python linting and formatting | Replaces flake8, black, isort in one tool. Written in Rust, extremely fast. The 2026 standard for Python linting. | HIGH |
| mypy | Latest | Static type checking | Type safety for Python services. Use strict mode. | HIGH |
| pre-commit | Latest | Git hook management | Run ruff, mypy, pytest on commit. Catches issues before they reach CI. | MEDIUM |

---

## Docker Image Strategy

### Multi-Stage Build Pattern

```dockerfile
# Stage 1: Builder
FROM python:3.13-slim-bookworm AS builder
RUN pip install uv
COPY pyproject.toml uv.lock ./
RUN uv pip install --system --no-cache -r pyproject.toml

# Stage 2: Runtime
FROM python:3.13-slim-bookworm AS runtime
RUN groupadd -r app && useradd -r -g app app
COPY --from=builder /usr/local/lib/python3.13/site-packages /usr/local/lib/python3.13/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin
COPY ./src ./src
USER app
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Engine Container Pattern

```dockerfile
# Stage 1: Build Stockfish from source
FROM ubuntu:24.04 AS builder
RUN apt-get update && apt-get install -y build-essential git
RUN git clone --depth 1 --branch sf_18 https://github.com/official-stockfish/Stockfish.git
WORKDIR /Stockfish/src
RUN make -j$(nproc) build ARCH=x86-64-avx2

# Stage 2: Runtime with Python wrapper
FROM python:3.13-slim-bookworm
COPY --from=builder /Stockfish/src/stockfish /usr/local/bin/stockfish
# ... install python-chess, FastAPI/gRPC wrapper ...
```

---

## Installation (Python Services)

```toml
# pyproject.toml -- core dependencies
[project]
requires-python = ">=3.13"
dependencies = [
    "fastapi>=0.135.0,<1.0",
    "uvicorn[standard]>=0.34.0",
    "pydantic>=2.12.0,<3.0",
    "pydantic-settings>=2.7.0",
    "sqlalchemy[asyncio]>=2.0.48",
    "asyncpg>=0.31.0",
    "alembic>=1.18.0",
    "elasticsearch[async]>=8.17.0,<9.0",
    "python-chess>=1.11.0",
    "grpcio>=1.78.0",
    "grpcio-tools>=1.78.0",
    "opentelemetry-api>=1.40.0",
    "opentelemetry-sdk>=1.40.0",
    "opentelemetry-instrumentation-fastapi>=0.49b0",
    "opentelemetry-exporter-otlp>=1.40.0",
    "httpx>=0.28.0",
    "elote>=1.1.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=9.0.0",
    "pytest-asyncio>=0.25.0",
    "pytest-cov>=6.0.0",
    "ruff>=0.11.0",
    "mypy>=1.15.0",
    "pre-commit>=4.0.0",
]
```

```bash
# Bootstrap
pip install uv
uv sync
```

---

## Alternatives Considered

| Category | Recommended | Alternative | Why Not |
|----------|-------------|-------------|---------|
| Local K8s | k3d | minikube | minikube is VM-based (heavier), slower startup, more RAM. k3d runs k3s in Docker -- lighter, faster, multi-node trivially. |
| Local K8s | k3d | kind | kind lacks built-in load balancer and ingress; requires more manual setup for Istio. k3d has official Istio docs. |
| Istio mode | Ambient | Sidecar | Sidecar adds per-pod Envoy proxy overhead (memory, CPU, restart coupling). Ambient is GA/Stable since 1.24, lower resource use, no pod restarts. For new projects: always ambient. |
| Python framework | FastAPI | Flask | Flask lacks native async, no built-in validation, no auto-generated OpenAPI. FastAPI is the 2026 standard for Python APIs. |
| Python framework | FastAPI | Django REST Framework | Django is full-framework overhead. Microservices need lightweight per-service frameworks. FastAPI fits microservice architecture naturally. |
| ORM | SQLAlchemy 2.0 | Tortoise ORM | SQLAlchemy is the de facto Python ORM with full async support in 2.0. Tortoise is async-native but smaller ecosystem, fewer contributors. |
| ORM | SQLAlchemy 2.0 | Django ORM | Tied to Django framework. Not usable in standalone microservices. |
| Async PG driver | asyncpg | psycopg3 (async) | asyncpg is 5x faster. Designed for asyncio from the ground up. SQLAlchemy's recommended async driver. |
| Package manager | uv | Poetry | uv is 10-100x faster. Handles everything Poetry does plus virtual environment management. Poetry fine for libraries, but uv is better for application projects. |
| Package manager | uv | pip + pip-tools | uv replaces both and is dramatically faster. Has lockfile support. |
| Search/Analytics | Elasticsearch 8.x | Elasticsearch 9.x | ES 9 requires full stack upgrade, Python client v9 breaks against v8, TLS cipher changes. Too early for greenfield -- stabilize on 8.x first. |
| Search/Analytics | Elasticsearch 8.x | OpenSearch | OpenSearch is a fork with different governance. ES 8.x has better Python ecosystem, ECK operator support, and Kibana. |
| K8s PG operator | CloudNativePG | Zalando Postgres Operator | CloudNativePG is CNCF Sandbox, more active community, better docs, simpler CRDs. Zalando operator is solid but CloudNativePG is the 2026 community standard. |
| Dev workflow | Skaffold | Tilt | Tilt has nicer browser UI but requires learning Starlark. Skaffold is CLI-native, mature, works with Helm and Docker directly. Better for experienced K8s users. |
| Frontend | React 19 | Vue 3 / Svelte | React has the largest ecosystem for chess components (react-chessboard, chess.js wrappers). More developers know React. Dashboard is not the core product -- use what has most ecosystem support. |
| Rating system | Glicko-2 (via elote) | Plain Elo | Glicko-2 converges faster, includes rating deviation and volatility. More interesting dashboard data. elote library handles both if you want to compare. |
| Tracing | OpenTelemetry | Zipkin | OTel is the CNCF standard. Istio exports OTLP natively. Zipkin is legacy. |

---

## What NOT to Use

| Technology | Why Not |
|------------|---------|
| **Elasticsearch 9.x** | Breaking changes with Python client, TLS cipher changes, requires full stack upgrade. Wait 6-12 months for ecosystem to stabilize. |
| **Pydantic v1** | Deprecated in FastAPI. v2 is 50x faster validation. No reason to use v1 in a greenfield project. |
| **Flask** | No native async, no auto OpenAPI, no built-in validation. FastAPI is strictly better for microservices. |
| **Django** | Full-framework overhead inappropriate for microservices. Brings ORM, admin, auth you don't need. |
| **pip (directly)** | Slow, no lockfile, no venv management. Use uv instead. |
| **Istio sidecar mode** | Adds unnecessary per-pod overhead. Ambient mode is GA/Stable and recommended for all new deployments. |
| **minikube with Docker driver** | Nonstandard bind mount paths cause Istio issues. Requires special platform flags. k3d avoids these entirely. |
| **Komodo Dragon** | Commercial, not open-source. Free version is ancient. Use Ethereal or other GPL engines instead. |
| **Create React App** | Deprecated and unmaintained. Use Vite. |
| **requests (Python library)** | Synchronous only. Use httpx for async support in an async-native codebase. |
| **Docker Compose for production** | Fine for local non-K8s dev, but this project IS a Kubernetes project. Use k3d + Helm from day one. |
| **REST for all inter-service communication** | gRPC is more efficient for internal calls. REST for external API is fine, but internal service-to-service should use gRPC with protobuf for lower latency and type safety. |

---

## Version Compatibility Matrix

| Component | Version | Requires | Notes |
|-----------|---------|----------|-------|
| Istio 1.29.x | K8s 1.31-1.35 | Envoy v1.37 | Use k3d with K8s 1.31+ |
| k3d 5.x | Docker 27.x | K8s 1.31 (default for k3s latest) | Confirm k3s bundled K8s version matches Istio requirement |
| FastAPI 0.135.x | Python 3.10+ | Pydantic 2.x | We use 3.13, exceeds minimum |
| SQLAlchemy 2.0.48 | Python 3.7+ | asyncpg for async PG | Install `sqlalchemy[asyncio]` for greenlet |
| elasticsearch-py 8.17.x | Python 3.10+ | ES server 8.x | MUST match server major version |
| python-chess 1.11.2 | Python 3.8+ | -- | No external deps |
| OpenTelemetry 1.40.0 | Python 3.9+ | -- | Use matching instrumentation package versions |
| CloudNativePG 1.29.x | K8s 1.27+ | PostgreSQL 12-17 | Supports PG 17 |
| ECK 2.x | K8s 1.27+ | ES 8.x | ECK 3.x is for ES 9.x -- don't use with ES 8 |
| React 19.2.x | Node 18+ | -- | Use with Vite 6.x |

---

## Stack Patterns by Service

| Service | Framework | Transport | Database | Notes |
|---------|-----------|-----------|----------|-------|
| **Engine Wrapper (x5-6)** | FastAPI + gRPC | gRPC (internal) | None (stateless) | Wraps UCI binary via python-chess. One container per engine. gRPC for matchmaker commands, optional REST health endpoint. |
| **Matchmaker** | FastAPI | gRPC (to engines), REST (to API) | PostgreSQL (schedule/state) | Orchestrates game matchups, sends positions to engines, collects results. Core orchestration service. |
| **Game Recorder** | FastAPI | gRPC (from matchmaker) | PostgreSQL | Persists completed games: PGN, moves, results, metadata. |
| **Analyzer** | FastAPI | gRPC (to engines for eval) | PostgreSQL + Elasticsearch | Post-game analysis: per-move evals, blunder detection, threefold repetition. Writes analytics to ES. |
| **Rating Service** | FastAPI | REST | PostgreSQL | Elo/Glicko-2 calculations. Updates after each game. Historical tracking. |
| **API Gateway** | FastAPI | REST (external) | PostgreSQL + ES (read) | Public REST API. Queries both PG and ES. Serves dashboard backend. |
| **Web Dashboard** | React 19 + Vite | HTTP (to API Gateway) | None (frontend) | SPA consuming REST API. Chessboard display, charts, game replay. |

---

## Sources

### Official Documentation (HIGH confidence)
- [Istio Supported Releases](https://istio.io/latest/docs/releases/supported-releases/) - Version compatibility matrix
- [Istio Ambient Mode](https://istio.io/latest/docs/overview/dataplane-modes/) - Sidecar vs ambient comparison
- [Istio Roadmap 2025-2026](https://istio.io/latest/blog/2025/roadmap/) - Future direction
- [Istio k3d Setup](https://istio.io/latest/docs/setup/platform-setup/k3d/) - Official k3d platform guide
- [FastAPI Release Notes](https://fastapi.tiangolo.com/release-notes/) - Version 0.135.x
- [python-chess Docs](https://python-chess.readthedocs.io/en/latest/) - Version 1.11.2
- [python-chess Engine Communication](https://python-chess.readthedocs.io/en/latest/engine.html) - UCI wrapper API
- [SQLAlchemy 2.0 Async](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html) - Async PostgreSQL patterns
- [Alembic Docs](https://alembic.sqlalchemy.org/) - Version 1.18.4
- [Pydantic Settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) - Environment-based config
- [OpenTelemetry Python](https://opentelemetry.io/docs/languages/python/) - SDK and instrumentation
- [Istio OpenTelemetry Integration](https://istio.io/latest/docs/tasks/observability/distributed-tracing/opentelemetry/) - Distributed tracing setup
- [CloudNativePG Releases](https://cloudnative-pg.io/releases/) - Version 1.29.x
- [Stockfish 18](https://stockfishchess.org/blog/2026/stockfish-18/) - Latest engine release
- [uv Documentation](https://docs.astral.sh/uv/) - Package manager

### Package Registries (HIGH confidence)
- [FastAPI on PyPI](https://pypi.org/project/fastapi/) - 0.135.1
- [SQLAlchemy on PyPI](https://pypi.org/project/SQLAlchemy/) - 2.0.48
- [asyncpg on PyPI](https://pypi.org/project/asyncpg/) - 0.31.0
- [elasticsearch-py on PyPI](https://pypi.org/project/elasticsearch/) - 8.17.x / 9.3.0
- [grpcio on PyPI](https://pypi.org/project/grpcio/) - 1.78.0
- [Pydantic on PyPI](https://pypi.org/project/pydantic/) - 2.12.x
- [react-chessboard on npm](https://www.npmjs.com/package/react-chessboard) - 5.10.0

### Community & Ecosystem (MEDIUM confidence)
- [Istio Ambient vs Sidecar Comparison](https://medium.com/@richardtrevorrow/istio-sidecar-vs-ambient-mode-6052ae035d1a)
- [Local K8s Showdown 2025](https://sanj.dev/post/2025-12-11-ultimate-local-kubernetes-showdown-2025)
- [Python Docker Base Image Guide (Feb 2026)](https://pythonspeed.com/articles/base-image-python-docker-images/)
- [Best Python Package Managers 2026](https://scopir.com/posts/best-python-package-managers-2026/)
- [kube-prometheus-stack on ArtifactHub](https://artifacthub.io/packages/helm/prometheus-community/kube-prometheus-stack)
- [elote Rating Systems](https://pypi.org/project/elote/) - Elo/Glicko-2 library
- [Glicko-2 System Specification](https://www.glicko.net/glicko/glicko2.html)
