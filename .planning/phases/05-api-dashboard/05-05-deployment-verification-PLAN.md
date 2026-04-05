---
phase: 05-api-dashboard
plan: 05
type: execute
wave: 3
depends_on:
  - 05-01
  - 05-02
  - 05-03
  - 05-04
files_modified:
  - services/dashboard/Dockerfile
  - services/dashboard/nginx.conf
  - deploy/helm/api/Chart.yaml
  - deploy/helm/api/values.yaml
  - deploy/helm/api/templates/deployment.yaml
  - deploy/helm/api/templates/service.yaml
  - deploy/helm/dashboard/Chart.yaml
  - deploy/helm/dashboard/values.yaml
  - deploy/helm/dashboard/templates/deployment.yaml
  - deploy/helm/dashboard/templates/service.yaml
  - skaffold.yaml
  - k8s/istio/httproute.yaml
  - k8s/istio/httproute-dashboard.yaml
  - Makefile
autonomous: false

requirements:
  - API-01
  - API-02
  - API-03
  - API-04
  - API-05
  - DASH-01
  - DASH-02
  - DASH-03
  - DASH-04
  - DASH-05

must_haves:
  truths:
    - "services/dashboard/Dockerfile is multi-stage: node:22-slim builder + nginx:alpine runtime, non-root, port 8080 (RESEARCH.md Pattern 14)"
    - "deploy/helm/api/ imports chess-common v0.2.0 and deploys to chess-services namespace with port 8080, /health liveness, /ready readiness"
    - "deploy/helm/dashboard/ imports chess-common v0.2.0 and deploys to chess-dashboard namespace with port 8080, /healthz probe"
    - "k8s/istio/httproute.yaml routes /api/* to api.chess-services.svc.cluster.local:8080 (Pitfall 7 — placeholder REPLACED)"
    - "k8s/istio/httproute-dashboard.yaml routes /* to dashboard.chess-dashboard.svc.cluster.local:8080"
    - "skaffold.yaml has new artifacts: registry.localhost:5050/api and registry.localhost:5050/dashboard, plus corresponding helm releases"
    - "Makefile target `smoke-phase5` curls the Istio Gateway and verifies /api/v1/health returns 200 and / returns HTML"
    - "Human checkpoint confirms end-to-end: /live shows active games ticking, /games lists completed games, click-through to /games/:id replay works"
  artifacts:
    - path: "services/dashboard/Dockerfile"
      provides: "Multi-stage dashboard image (Node build -> nginx:alpine runtime), non-root, listen 8080"
      contains: "nginx:alpine"
    - path: "services/dashboard/nginx.conf"
      provides: "SPA fallback (try_files $uri /index.html), gzip, /healthz 200 endpoint, listens on 8080"
      contains: "try_files"
    - path: "deploy/helm/api/Chart.yaml"
      provides: "Helm chart depending on chess-common 0.2.0"
      contains: "chess-common"
    - path: "deploy/helm/api/values.yaml"
      provides: "image: k3d-chess-registry:5050/api, port 8080, /health + /ready probes, DATABASE_URL and ELASTICSEARCH_URL + MATCHMAKER_URL env vars"
      contains: "k3d-chess-registry:5050/api"
    - path: "deploy/helm/dashboard/Chart.yaml"
      provides: "Helm chart depending on chess-common 0.2.0"
      contains: "chess-common"
    - path: "deploy/helm/dashboard/values.yaml"
      provides: "image: k3d-chess-registry:5050/dashboard, port 8080, /healthz probe"
      contains: "k3d-chess-registry:5050/dashboard"
    - path: "k8s/istio/httproute.yaml"
      provides: "Rewritten HTTPRoute in chess-services routing /api/* to api service on port 8080"
      contains: "chess-services"
    - path: "k8s/istio/httproute-dashboard.yaml"
      provides: "NEW HTTPRoute in chess-dashboard routing /* to dashboard service on port 8080"
      contains: "chess-dashboard"
    - path: "skaffold.yaml"
      provides: "Two new artifacts + two new helm releases: api and dashboard"
      contains: "registry.localhost:5050/api"
    - path: "Makefile"
      provides: "smoke-phase5 target + api-logs / dashboard-logs convenience targets"
      contains: "smoke-phase5"
  key_links:
    - from: "skaffold.yaml"
      to: "services/api/Dockerfile"
      via: "artifacts[].context"
      pattern: "services/api"
    - from: "skaffold.yaml"
      to: "services/dashboard/Dockerfile"
      via: "artifacts[].context"
      pattern: "services/dashboard"
    - from: "k8s/istio/httproute.yaml"
      to: "deploy/helm/api/"
      via: "backendRefs: name: api, port: 8080"
      pattern: "name: api"
    - from: "k8s/istio/httproute-dashboard.yaml"
      to: "deploy/helm/dashboard/"
      via: "backendRefs: name: dashboard, port: 8080"
      pattern: "name: dashboard"
---

<objective>
Ship the deployment glue: dashboard multi-stage Dockerfile (Node build -> nginx:alpine), api + dashboard Helm charts importing chess-common, Skaffold additions for both services, Istio HTTPRoute rewrite (Pitfall 7 — replace the placeholder), Makefile smoke target, and human checkpoint validating the full Phase 5 flow on the live k3d cluster.

This is Wave 3 — it depends on every other plan. It has a blocking `checkpoint:human-verify` at the end because the core DASH success criterion ("Open /live in browser during active matchmaking, see boards tick") requires visual confirmation.

Purpose: Turn 4 plans worth of code into a running, reachable system on the local k3d cluster that the user can open in a browser. Every Phase 5 requirement (API-01..05, DASH-01..05) flips from "implemented" to "validated in cluster".

Output:
- Dashboard Docker image building successfully
- Two Helm charts (api + dashboard) installable via Skaffold
- Istio HTTPRoute correctly routing /api/* and /*
- `make smoke-phase5` passing against a live cluster
- Human verification checkpoint ensuring DASH-01 live view works
</objective>

<execution_context>
@$HOME/.claude/get-shit-done/workflows/execute-plan.md
@$HOME/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@.planning/PROJECT.md
@.planning/ROADMAP.md
@.planning/phases/05-api-dashboard/05-CONTEXT.md
@.planning/phases/05-api-dashboard/05-RESEARCH.md
@.planning/phases/05-api-dashboard/05-VALIDATION.md
@CLAUDE.md
@deploy/helm/analyzer/Chart.yaml
@deploy/helm/analyzer/values.yaml
@deploy/helm/analyzer/templates/deployment.yaml
@deploy/helm/analyzer/templates/service.yaml
@deploy/helm/chess-common/Chart.yaml
@deploy/helm/chess-common/values.yaml
@deploy/helm/chess-common/templates/_deployment.tpl
@skaffold.yaml
@k8s/istio/httproute.yaml
@k8s/namespaces.yaml

<interfaces>
<!-- Key existing configuration the executor mirrors. Extracted from codebase. -->

From deploy/helm/analyzer/Chart.yaml (template to clone):
```yaml
apiVersion: v2
name: analyzer
description: Analyzer service — Elo ratings and ECO classification for completed games
type: application
version: 0.1.0
dependencies:
  - name: chess-common
    version: "0.2.0"
    repository: "file://../chess-common"
```

From deploy/helm/analyzer/values.yaml (template to clone — change image, port, env for api):
```yaml
image:
  repository: k3d-chess-registry:5050/analyzer
  tag: latest
  pullPolicy: Always
replicaCount: 1
service:
  type: ClusterIP
  port: 8000
  portName: http-api
resources:
  requests:
    cpu: "50m"
    memory: "256Mi"
  limits:
    memory: "512Mi"
probes:
  liveness:
    path: /health
    port: 8000
    ...
  readiness:
    path: /ready
    port: 8000
    ...
env:
  - name: DATABASE_URL
    valueFrom:
      secretKeyRef:
        name: chess-db-app
        key: uri
```

From deploy/helm/analyzer/templates/{deployment,service}.yaml (one-liners — do the same for api and dashboard):
```yaml
{{- include "chess-common.deployment" . }}
```

From k8s/istio/httproute.yaml (CURRENT placeholder — Pitfall 7 MUST replace this):
```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: chess-routes
  namespace: chess-services
spec:
  parentRefs:
    - name: chess-gateway
      namespace: istio-system
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /healthz
      backendRefs:
        - name: placeholder
          port: 80
```

From k8s/namespaces.yaml — both namespaces already have the ambient label:
```yaml
chess-services   (istio.io/dataplane-mode: ambient)
chess-dashboard  (istio.io/dataplane-mode: ambient)
```

From skaffold.yaml (artifact + release pattern to extend):
```yaml
  artifacts:
    - image: registry.localhost:5050/analyzer
      context: services/analyzer
      docker:
        dockerfile: Dockerfile
  ...
deploy:
  helm:
    releases:
      - name: analyzer
        chartPath: deploy/helm/analyzer
        namespace: chess-services
        createNamespace: false
        valuesFiles:
          - deploy/helm/analyzer/values.yaml
```
</interfaces>
</context>

<tasks>

<task type="auto">
  <name>Task 1: Dashboard Dockerfile + nginx.conf + api Helm chart + dashboard Helm chart</name>
  <files>
    services/dashboard/Dockerfile,
    services/dashboard/nginx.conf,
    deploy/helm/api/Chart.yaml,
    deploy/helm/api/values.yaml,
    deploy/helm/api/templates/deployment.yaml,
    deploy/helm/api/templates/service.yaml,
    deploy/helm/dashboard/Chart.yaml,
    deploy/helm/dashboard/values.yaml,
    deploy/helm/dashboard/templates/deployment.yaml,
    deploy/helm/dashboard/templates/service.yaml
  </files>
  <read_first>
    - services/analyzer/Dockerfile (Python multi-stage template)
    - deploy/helm/analyzer/Chart.yaml (chess-common dependency declaration)
    - deploy/helm/analyzer/values.yaml (image repo, env vars, probes)
    - deploy/helm/analyzer/templates/deployment.yaml (one-liner include)
    - deploy/helm/chess-common/values.yaml (default values the wrapper charts override)
    - deploy/helm/chess-common/templates/_deployment.tpl (to confirm which values are honored)
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §"Pattern 14: Dashboard Multi-Stage Dockerfile"
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §"Open Question 5" — service port 8080 for non-root
  </read_first>
  <action>
    **Step A: Create `services/dashboard/nginx.conf`** (RESEARCH.md Pattern 14):
    ```nginx
    server {
        listen 8080;
        server_name _;
        root /usr/share/nginx/html;
        index index.html;

        # Aggressive caching for hashed Vite assets
        location /assets/ {
            expires 1y;
            add_header Cache-Control "public, immutable";
        }

        # SPA fallback
        location / {
            try_files $uri $uri/ /index.html;
            add_header Cache-Control "no-store";
        }

        # Kubernetes probe
        location /healthz {
            return 200 "ok\n";
            access_log off;
        }

        gzip on;
        gzip_types text/plain application/json application/javascript text/css text/html;
        gzip_min_length 1024;
    }
    ```

    **Step B: Create `services/dashboard/Dockerfile`** (Pattern 14 — multi-stage, non-root, port 8080):
    ```dockerfile
    # syntax=docker/dockerfile:1
    # Stage 1: Vite production build
    FROM node:22-slim AS builder

    WORKDIR /app
    COPY package.json package-lock.json* ./
    RUN npm ci

    COPY tsconfig.json tsconfig.node.json vite.config.ts index.html ./
    COPY src ./src
    # tests and public are optional
    COPY tests ./tests
    RUN npm run build
    # Output: /app/dist

    # Stage 2: nginx runtime (non-root)
    FROM nginx:alpine AS runtime

    # Copy built SPA
    COPY --from=builder /app/dist /usr/share/nginx/html

    # Custom server block
    COPY nginx.conf /etc/nginx/conf.d/default.conf

    # nginx:alpine ships with a non-root `nginx` user. Fix perms and flip to 8080.
    RUN chown -R nginx:nginx /var/cache/nginx /var/run /var/log/nginx /usr/share/nginx/html \
        && sed -i 's,listen.*80;,listen 8080;,' /etc/nginx/conf.d/default.conf \
        && sed -i '/user[[:space:]]*nginx/d' /etc/nginx/nginx.conf

    USER nginx
    EXPOSE 8080
    CMD ["nginx", "-g", "daemon off;"]
    ```

    **Step C: Create `deploy/helm/api/Chart.yaml`:**
    ```yaml
    apiVersion: v2
    name: api
    description: API service — read-only REST API over PG + ES, proxies /live-games to matchmaker (Phase 5)
    type: application
    version: 0.1.0
    dependencies:
      - name: chess-common
        version: "0.2.0"
        repository: "file://../chess-common"
    ```

    **Step D: Create `deploy/helm/api/values.yaml`:**
    ```yaml
    image:
      repository: k3d-chess-registry:5050/api
      tag: latest
      pullPolicy: Always

    replicaCount: 1

    service:
      type: ClusterIP
      port: 8080
      portName: http-api

    resources:
      requests:
        cpu: "50m"
        memory: "256Mi"
      limits:
        memory: "512Mi"

    probes:
      liveness:
        path: /health
        port: 8080
        initialDelaySeconds: 15
        periodSeconds: 15
        failureThreshold: 3
      readiness:
        path: /ready
        port: 8080
        initialDelaySeconds: 10
        periodSeconds: 5
        failureThreshold: 3
      startup:
        path: /health
        port: 8080
        initialDelaySeconds: 5
        periodSeconds: 3
        failureThreshold: 30

    env:
      - name: DATABASE_URL
        valueFrom:
          secretKeyRef:
            name: chess-db-app
            key: uri
      - name: ELASTICSEARCH_URL
        value: "http://chess-es-es-http.chess-infra.svc.cluster.local:9200"
      - name: ES_INDEX_NAME
        value: "chess-games"
      - name: MATCHMAKER_URL
        value: "http://matchmaker.chess-services.svc.cluster.local:8000"
      - name: MAX_BULK_PGN_GAMES
        value: "10000"
    ```

    **Step E: Create `deploy/helm/api/templates/deployment.yaml`:**
    ```yaml
    {{- include "chess-common.deployment" . }}
    ```

    Create `deploy/helm/api/templates/service.yaml`:
    ```yaml
    {{- include "chess-common.service" . }}
    ```

    **Step F: Create `deploy/helm/dashboard/Chart.yaml`:**
    ```yaml
    apiVersion: v2
    name: dashboard
    description: Dashboard SPA — static Vite build served via nginx:alpine (Phase 5)
    type: application
    version: 0.1.0
    dependencies:
      - name: chess-common
        version: "0.2.0"
        repository: "file://../chess-common"
    ```

    **Step G: Create `deploy/helm/dashboard/values.yaml`:**
    ```yaml
    image:
      repository: k3d-chess-registry:5050/dashboard
      tag: latest
      pullPolicy: Always

    replicaCount: 1

    service:
      type: ClusterIP
      port: 8080
      portName: http-web

    resources:
      requests:
        cpu: "25m"
        memory: "32Mi"
      limits:
        memory: "128Mi"

    probes:
      liveness:
        path: /healthz
        port: 8080
        initialDelaySeconds: 5
        periodSeconds: 15
        failureThreshold: 3
      readiness:
        path: /healthz
        port: 8080
        initialDelaySeconds: 2
        periodSeconds: 5
        failureThreshold: 2
      startup:
        path: /healthz
        port: 8080
        initialDelaySeconds: 1
        periodSeconds: 2
        failureThreshold: 30

    env: []
    ```

    **Step H: Create `deploy/helm/dashboard/templates/deployment.yaml`:**
    ```yaml
    {{- include "chess-common.deployment" . }}
    ```

    Create `deploy/helm/dashboard/templates/service.yaml`:
    ```yaml
    {{- include "chess-common.service" . }}
    ```

    **Step I: Build helm dependency lockfiles.** Run:
    ```bash
    helm dependency update deploy/helm/api
    helm dependency update deploy/helm/dashboard
    ```
    This materializes `deploy/helm/api/charts/chess-common-0.2.0.tgz` and `deploy/helm/dashboard/charts/chess-common-0.2.0.tgz`.

    **Step J: Local validation.** Run `helm template deploy/helm/api > /tmp/api-rendered.yaml` and inspect to confirm:
    - A Deployment manifest is produced
    - `containerPort: 8080`
    - env vars include `DATABASE_URL`, `ELASTICSEARCH_URL`, `MATCHMAKER_URL`
    - Probes hit `/health` and `/ready`

    Repeat for `deploy/helm/dashboard` — confirm probe is `/healthz` and container port is 8080.
  </action>
  <verify>
    <automated>test -f services/dashboard/Dockerfile && test -f services/dashboard/nginx.conf && echo "dash_dockerfile_ok"; grep -c "nginx:alpine" services/dashboard/Dockerfile; grep -c "listen 8080" services/dashboard/nginx.conf; grep -c "try_files" services/dashboard/nginx.conf; test -f deploy/helm/api/Chart.yaml && test -f deploy/helm/api/values.yaml && test -f deploy/helm/api/templates/deployment.yaml && echo "api_helm_ok"; test -f deploy/helm/dashboard/Chart.yaml && test -f deploy/helm/dashboard/values.yaml && echo "dash_helm_ok"; helm dependency update deploy/helm/api 2>&1 | tail -3; helm dependency update deploy/helm/dashboard 2>&1 | tail -3; helm template deploy/helm/api 2>&1 | grep -c "containerPort: 8080"; helm template deploy/helm/dashboard 2>&1 | grep -c "containerPort: 8080"; helm template deploy/helm/api 2>&1 | grep -c "MATCHMAKER_URL"</automated>
  </verify>
  <acceptance_criteria>
    - `services/dashboard/Dockerfile` has stages `builder` (FROM node:22-slim) and `runtime` (FROM nginx:alpine), with `USER nginx` and `EXPOSE 8080`
    - `services/dashboard/nginx.conf` has `listen 8080;`, `try_files $uri $uri/ /index.html;`, and `location /healthz { return 200 "ok\n"; }`
    - `deploy/helm/api/Chart.yaml` depends on `chess-common 0.2.0` from `file://../chess-common`
    - `deploy/helm/api/values.yaml` has `image.repository: k3d-chess-registry:5050/api`, `service.port: 8080`, probes on `/health` and `/ready` at port 8080
    - `deploy/helm/api/values.yaml` env contains `DATABASE_URL` (secretKeyRef chess-db-app), `ELASTICSEARCH_URL`, `MATCHMAKER_URL`, `MAX_BULK_PGN_GAMES`
    - `deploy/helm/dashboard/Chart.yaml` depends on `chess-common 0.2.0`
    - `deploy/helm/dashboard/values.yaml` has `image.repository: k3d-chess-registry:5050/dashboard`, `service.port: 8080`, probes on `/healthz`
    - `deploy/helm/api/templates/deployment.yaml` and `deploy/helm/dashboard/templates/deployment.yaml` contain only `{{- include "chess-common.deployment" . }}`
    - `helm dependency update deploy/helm/api` and `helm dependency update deploy/helm/dashboard` both succeed (charts/*.tgz present after)
    - `helm template deploy/helm/api` renders a Deployment with `containerPort: 8080` and references `MATCHMAKER_URL`
    - `helm template deploy/helm/dashboard` renders a Deployment with `containerPort: 8080` and a `/healthz` probe
  </acceptance_criteria>
  <done>Dashboard image + both Helm charts materialized and render-validated offline. Ready for Skaffold + Istio + cluster apply in Task 2.</done>
</task>

<task type="auto">
  <name>Task 2: Skaffold + Istio HTTPRoute + Makefile smoke-phase5 + cluster deploy</name>
  <files>
    skaffold.yaml,
    k8s/istio/httproute.yaml,
    k8s/istio/httproute-dashboard.yaml,
    Makefile
  </files>
  <read_first>
    - skaffold.yaml (current artifact + release list)
    - k8s/istio/httproute.yaml (CURRENT placeholder — we rewrite this)
    - k8s/namespaces.yaml (confirm chess-dashboard exists)
    - .planning/phases/05-api-dashboard/05-RESEARCH.md §"Pitfall 7: Istio Gateway HTTPRoute Placeholder Not Replaced"
    - .planning/phases/05-api-dashboard/05-VALIDATION.md §"Wave 0 Requirements" (Makefile smoke-phase5)
    - Makefile (existing targets to append to)
  </read_first>
  <action>
    **Step A: Update `skaffold.yaml`** — add two new artifacts and two new helm releases. Append to the existing `artifacts:` list and `releases:` list:
    ```yaml
    # Artifacts — append after analyzer entry
        - image: registry.localhost:5050/api
          context: services/api
          docker:
            dockerfile: Dockerfile
        - image: registry.localhost:5050/dashboard
          context: services/dashboard
          docker:
            dockerfile: Dockerfile

    # Releases — append after analyzer release
          - name: api
            chartPath: deploy/helm/api
            namespace: chess-services
            createNamespace: false
            valuesFiles:
              - deploy/helm/api/values.yaml
          - name: dashboard
            chartPath: deploy/helm/dashboard
            namespace: chess-dashboard
            createNamespace: false
            valuesFiles:
              - deploy/helm/dashboard/values.yaml
    ```

    **Step B: REPLACE `k8s/istio/httproute.yaml`** (Pitfall 7 — the placeholder MUST go):
    ```yaml
    # Phase 5: Replaces the placeholder HTTPRoute. Routes /api/* to the api service
    # in chess-services. Dashboard /* routing is a separate HTTPRoute living in the
    # chess-dashboard namespace (see k8s/istio/httproute-dashboard.yaml) because
    # Gateway API prefers per-namespace backendRefs when services span namespaces.
    apiVersion: gateway.networking.k8s.io/v1
    kind: HTTPRoute
    metadata:
      name: chess-api-routes
      namespace: chess-services
    spec:
      parentRefs:
        - name: chess-gateway
          namespace: istio-system
      rules:
        - matches:
            - path:
                type: PathPrefix
                value: /api
          backendRefs:
            - name: api
              port: 8080
    ```

    **Step C: CREATE `k8s/istio/httproute-dashboard.yaml`:**
    ```yaml
    # Phase 5: HTTPRoute for the dashboard SPA. Lives in chess-dashboard namespace
    # so backendRefs can point at the local dashboard Service without
    # cross-namespace ReferenceGrant complications (Gateway API v1 semantics).
    # Lower precedence than chess-api-routes (/api longer prefix wins per spec).
    apiVersion: gateway.networking.k8s.io/v1
    kind: HTTPRoute
    metadata:
      name: chess-dashboard-route
      namespace: chess-dashboard
    spec:
      parentRefs:
        - name: chess-gateway
          namespace: istio-system
      rules:
        - matches:
            - path:
                type: PathPrefix
                value: /
          backendRefs:
            - name: dashboard
              port: 8080
    ```

    **Step D: Append targets to `Makefile`.** Add after the existing `matchmaker-logs` target:
    ```makefile
    api-logs: ## Tail api service logs
    	@kubectl logs -f -n chess-services -l app.kubernetes.io/name=api --all-containers 2>/dev/null || echo "api not running"

    dashboard-logs: ## Tail dashboard pod logs
    	@kubectl logs -f -n chess-dashboard -l app.kubernetes.io/name=dashboard --all-containers 2>/dev/null || echo "dashboard not running"

    apply-phase5-routes: ## Apply Phase 5 Istio HTTPRoutes (api + dashboard)
    	@kubectl apply -f k8s/istio/httproute.yaml
    	@kubectl apply -f k8s/istio/httproute-dashboard.yaml

    smoke-phase5: ## Smoke test Phase 5 endpoints via Istio Gateway (requires active cluster)
    	@echo "=== Phase 5 Smoke Test ==="
    	@GATEWAY_IP=$$(kubectl get svc -n istio-system -l istio=ingressgateway -o jsonpath='{.items[0].status.loadBalancer.ingress[0].ip}' 2>/dev/null); \
    	if [ -z "$$GATEWAY_IP" ]; then \
    	  GATEWAY_IP=$$(kubectl get svc -n istio-system -l istio=ingressgateway -o jsonpath='{.items[0].spec.clusterIP}' 2>/dev/null); \
    	fi; \
    	if [ -z "$$GATEWAY_IP" ]; then \
    	  echo "Could not determine Istio Gateway IP — using port-forward fallback"; \
    	  kubectl port-forward -n istio-system svc/istio-ingressgateway 18080:80 >/dev/null 2>&1 & PF_PID=$$!; \
    	  sleep 2; \
    	  GATEWAY_URL=http://localhost:18080; \
    	else \
    	  GATEWAY_URL=http://$$GATEWAY_IP; \
    	fi; \
    	echo "Gateway: $$GATEWAY_URL"; \
    	echo ""; \
    	echo "--- /api/v1/health ---"; \
    	curl -sf -o /tmp/api-health.json -w "HTTP %{http_code}\n" $$GATEWAY_URL/api/v1/health || echo "FAIL"; \
    	cat /tmp/api-health.json 2>/dev/null; echo ""; \
    	echo ""; \
    	echo "--- /api/v1/standings ---"; \
    	curl -sf -o /tmp/api-standings.json -w "HTTP %{http_code}\n" $$GATEWAY_URL/api/v1/standings || echo "FAIL"; \
    	echo ""; \
    	echo "--- /api/v1/live-games ---"; \
    	curl -sf -o /tmp/api-live.json -w "HTTP %{http_code}\n" $$GATEWAY_URL/api/v1/live-games || echo "FAIL"; \
    	echo ""; \
    	echo "--- / (dashboard) ---"; \
    	curl -sf -o /tmp/dash-index.html -w "HTTP %{http_code}\n" $$GATEWAY_URL/ || echo "FAIL"; \
    	head -20 /tmp/dash-index.html 2>/dev/null; \
    	if [ -n "$$PF_PID" ]; then kill $$PF_PID 2>/dev/null || true; fi
    ```
    (If the Makefile uses tabs-not-spaces, preserve tabs on recipe lines — the existing file already uses tabs.)

    **Step E: Also update `helm-deps` target** to include the two new charts:
    ```makefile
    # Edit the existing helm-deps loop:
    helm-deps: ## Update Helm chart dependencies (run after modifying Chart.yaml)
    	@for chart in stockfish ethereal gnuchess arasan lc0 matchmaker analyzer api dashboard; do \
    		echo "Updating $$chart dependencies..."; \
    		helm dependency update deploy/helm/$$chart 2>/dev/null; \
    	done
    ```

    **Step F: Deploy + verify.**

    Preflight: confirm cluster is up, registry reachable, Phase 4 services are running:
    ```bash
    kubectl get pods -n chess-services
    kubectl get pods -n chess-infra
    ```

    Run Skaffold to build + push + deploy the two new services:
    ```bash
    skaffold run
    ```
    (Alternatively `skaffold build && skaffold deploy` for iterative loops.)

    Apply the HTTPRoutes:
    ```bash
    make apply-phase5-routes
    ```

    Wait for pods to be ready:
    ```bash
    kubectl wait --for=condition=ready pod -n chess-services -l app.kubernetes.io/name=api --timeout=180s
    kubectl wait --for=condition=ready pod -n chess-dashboard -l app.kubernetes.io/name=dashboard --timeout=180s
    ```

    Run smoke test:
    ```bash
    make smoke-phase5
    ```

    Expected output:
    - `/api/v1/health` → HTTP 200, `{"status":"ok","service":"api"}`
    - `/api/v1/standings` → HTTP 200, JSON array (may be empty if no games played yet)
    - `/api/v1/live-games` → HTTP 200, JSON array (may be empty)
    - `/` → HTTP 200, HTML starting with `<!doctype html>`

    If any step returns non-200, capture logs with `make api-logs` or `make dashboard-logs` and debug.
  </action>
  <verify>
    <automated>grep -c "registry.localhost:5050/api" skaffold.yaml; grep -c "registry.localhost:5050/dashboard" skaffold.yaml; grep -c "chart: deploy/helm/api" skaffold.yaml || grep -c "chartPath: deploy/helm/api" skaffold.yaml; grep -c "chartPath: deploy/helm/dashboard" skaffold.yaml; grep -c "placeholder" k8s/istio/httproute.yaml; grep -c "name: api" k8s/istio/httproute.yaml; test -f k8s/istio/httproute-dashboard.yaml && echo "dash_route_ok"; grep -c "name: dashboard" k8s/istio/httproute-dashboard.yaml; grep -c "smoke-phase5" Makefile; grep -c "api-logs" Makefile; grep -c "dashboard-logs" Makefile; kubectl get httproute -A 2>&1 | tail -10; kubectl get pods -n chess-services 2>&1 | tail -10; kubectl get pods -n chess-dashboard 2>&1 | tail -10; make smoke-phase5 2>&1 | tail -25</automated>
  </verify>
  <acceptance_criteria>
    - `skaffold.yaml` contains both `registry.localhost:5050/api` and `registry.localhost:5050/dashboard` as artifacts
    - `skaffold.yaml` contains helm releases named `api` (namespace chess-services) and `dashboard` (namespace chess-dashboard)
    - `k8s/istio/httproute.yaml` no longer contains the word `placeholder` (Pitfall 7 — verified by grep count = 0)
    - `k8s/istio/httproute.yaml` routes `/api` PathPrefix to backendRefs `name: api, port: 8080`
    - `k8s/istio/httproute-dashboard.yaml` exists and routes `/` PathPrefix to backendRefs `name: dashboard, port: 8080` in namespace `chess-dashboard`
    - `Makefile` contains targets `api-logs`, `dashboard-logs`, `apply-phase5-routes`, `smoke-phase5`
    - `Makefile` helm-deps loop includes both `api` and `dashboard`
    - After `skaffold run`: `kubectl get pods -n chess-services -l app.kubernetes.io/name=api` shows Running pod
    - After `skaffold run`: `kubectl get pods -n chess-dashboard -l app.kubernetes.io/name=dashboard` shows Running pod
    - After `make apply-phase5-routes`: `kubectl get httproute -A` shows `chess-api-routes` in chess-services and `chess-dashboard-route` in chess-dashboard
    - `make smoke-phase5` reports HTTP 200 for all four endpoints (`/api/v1/health`, `/api/v1/standings`, `/api/v1/live-games`, `/`)
  </acceptance_criteria>
  <done>Services deployed to k3d cluster. Istio HTTPRoutes live. Makefile smoke target passes all four curls. Cluster is now serving the dashboard SPA and the api service end-to-end. Ready for human verification.</done>
</task>

<task type="checkpoint:human-verify" gate="blocking">
  <name>Task 3: Human verification — /live view ticks during active matchmaking</name>
  <files>none (human verification only)</files>
  <action>Follow the how-to-verify steps below to confirm Phase 5 is working end-to-end in the live k3d cluster.</action>
  <verify><automated>make smoke-phase5</automated></verify>
  <done>All 10 verification steps pass per the how-to-verify checklist and user types "approved".</done>
  <what-built>
    Phase 5 is fully deployed:
    - `services/api/` FastAPI read-only query service exposes all 10 API endpoints under `/api/v1/*`
    - `services/dashboard/` React 19 + Vite 6 SPA at the Istio Gateway root path with 5 routes
    - Matchmaker `LiveGameRegistry` + `GET /live-games` exposing in-memory game state
    - Istio HTTPRoutes correctly splitting `/api/*` and `/*` traffic
    - All automated tests green (api unit + integration, matchmaker unit, dashboard Vitest)
    - `make smoke-phase5` passes all four endpoint curls
  </what-built>
  <how-to-verify>
    1. **Confirm cluster health:**
       ```bash
       kubectl get pods -n chess-services
       kubectl get pods -n chess-dashboard
       kubectl get pods -n chess-engines
       kubectl get pods -n chess-infra
       ```
       All pods should be `Running`. Matchmaker should be actively scheduling games.

    2. **Open the dashboard in a browser.** Determine the Gateway URL:
       ```bash
       # Option A: if ingressgateway has a loadBalancer IP
       kubectl get svc -n istio-system istio-ingressgateway -o jsonpath='{.status.loadBalancer.ingress[0].ip}'

       # Option B: port-forward (most common for k3d local)
       kubectl port-forward -n istio-system svc/istio-ingressgateway 18080:80
       ```
       Open `http://localhost:18080/` (or the gateway IP) in your browser.

    3. **Verify `/live` (default landing route):**
       - Top nav shows "Chess Engine Arena" with 4 links: Live | Games | Standings | Cross-table
       - "Live" link should be highlighted (active NavLink)
       - At least one live game tile should be visible IF matchmaker has an active game
       - Each tile should show: white engine name, black engine name, move number, a chessboard, an eval bar
       - **Wait 3–5 seconds and verify the board FEN or move number updates** (polling at 1500ms — Pattern 9)
       - If "No active games right now" appears, wait ~10s for matchmaker to start a new pairing, then refresh

    4. **Verify `/games` list route:**
       - Click "Games" in the nav
       - A table of completed games appears with columns: White, Black, Result, ECO, Moves, Completed
       - Filter inputs are present: Engine, ECO, Result, date_from, date_to
       - "Download all matching as PGN" link is visible (points to `/api/v1/games/export.pgn`)
       - Pagination shows "Page 1 of N" with Prev/Next buttons
       - Click any game's White cell — should navigate to `/games/{id}`

    5. **Verify `/games/:id` detail route:**
       - Chessboard renders the starting position initially (currentPly = -1)
       - Title shows "{white} vs {black}"
       - Below board: First / Prev / Next / Last replay controls
       - Click "Next" — board should update to the FEN after move 1
       - Click "Last" — board jumps to final position
       - Move list on the right shows all moves — clicking a move jumps to that ply
       - Eval chart renders above the move list showing centipawn curve
       - "Download PGN" link at bottom — clicking downloads `game-{id}.pgn`

    6. **Verify `/standings` route:**
       - Click "Standings" in the nav
       - Table with columns: Rank, Engine, Rating, Games, W, D, L
       - Rows ordered by rank ascending by default
       - Click "Rating" column header — sort direction toggles

    7. **Verify `/cross-table` route:**
       - Click "Cross-table" in the nav
       - N×N matrix of engines × engines
       - Diagonal cells show `—`
       - Off-diagonal cells show `W-D-L` counts (may be blank for pairs that haven't played)

    8. **Verify bulk PGN download:**
       - On /games, click "Download all matching as PGN"
       - Browser downloads `arena-games.pgn`
       - Open the file — confirm it contains multiple `[Event "Chess Engine Arena"]` blocks separated by blank lines

    9. **Verify single PGN download:**
       - On /games/:id, click "Download PGN"
       - Browser downloads `game-{id}.pgn`
       - File contains exactly one PGN with Seven Tag Roster headers

    10. **Verify error resilience:**
        - `kubectl scale deployment/matchmaker -n chess-services --replicas=0` — wait a few seconds
        - Refresh /live in browser — should show empty state or error (not a white screen)
        - `kubectl scale deployment/matchmaker -n chess-services --replicas=1` — wait for rollout
        - /live should recover and start showing games again within ~15s
  </how-to-verify>
  <resume-signal>Type "approved" if all 10 verification steps pass. If any step fails, describe what you saw and which step — the fix will be planned via `/gsd:plan-phase --gaps`.</resume-signal>
</task>

</tasks>

<verification>
Full Phase 5 verification:
```bash
# Automated suites
cd services/api && uv run pytest -q
cd services/matchmaker && uv run pytest -q
cd services/dashboard && npm run test -- --run
cd services/dashboard && npm run build

# Cluster state
kubectl get pods -n chess-services
kubectl get pods -n chess-dashboard
kubectl get httproute -A

# Smoke
make smoke-phase5

# Requirement-level grep verification
grep -c "placeholder" k8s/istio/httproute.yaml      # MUST be 0 (Pitfall 7)
grep -c "name: api" k8s/istio/httproute.yaml         # 1
test -f k8s/istio/httproute-dashboard.yaml           # exists
grep -c "smoke-phase5" Makefile                      # 1
grep -L alembic services/api/Dockerfile              # file matches (no alembic)
```
</verification>

<success_criteria>
- `services/api` + `services/dashboard` deployed to k3d cluster
- Istio HTTPRoutes correctly splitting `/api/*` and `/*`
- `make smoke-phase5` exits with all four curls green
- Browser verification completes all 10 steps
- Every Phase 5 requirement (API-01..05, DASH-01..05) is validated in cluster
- Pitfall 7 (HTTPRoute placeholder) resolved
- Zero regression in Phase 1–4 functionality (matchmaker still produces games, analyzer still updates ratings)
</success_criteria>

<output>
Create `.planning/phases/05-api-dashboard/05-05-SUMMARY.md` documenting:
- Deployed services + namespaces
- HTTPRoute replacement (Pitfall 7)
- smoke-phase5 output (curl results)
- Human verification step results (which passed, any observations)
- Final dashboard screenshot path (if captured)
- Phase 5 closing notes and any v2 carry-forward
</output>
