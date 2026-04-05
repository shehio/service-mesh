.DEFAULT_GOAL := help

.PHONY: up down status logs clean resource-check help engine-logs game-logs engine-status game-status deploy-engines helm-deps matchmaker-logs matchmaker-status download-syzygy db-migrate api-logs dashboard-logs apply-phase5-routes smoke-phase5

CLUSTER_NAME := chess-arena
REGISTRY_NAME := k3d-chess-registry

help: ## Show this help
	@grep -E '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-22s\033[0m %s\n", $$1, $$2}'

up: ## Create cluster, install Istio, set up namespaces
	@bash scripts/bootstrap.sh

down: ## Delete cluster and registry
	@bash scripts/teardown.sh

status: ## Show cluster status (nodes, pods, namespaces, resource usage)
	@echo "=== Cluster Nodes ==="
	@kubectl get nodes -o wide 2>/dev/null || echo "Cluster not running"
	@echo ""
	@echo "=== Namespaces ==="
	@kubectl get ns 2>/dev/null || true
	@echo ""
	@echo "=== Istio Status ==="
	@kubectl get pods -n istio-system 2>/dev/null || true
	@echo ""
	@echo "=== Chess Infrastructure ==="
	@kubectl get pods -n chess-infra 2>/dev/null || true
	@echo ""
	@echo "=== Chess Engines ==="
	@kubectl get pods -n chess-engines 2>/dev/null || true
	@echo ""
	@echo "=== Chess Services ==="
	@kubectl get pods -n chess-services 2>/dev/null || true
	@echo ""
	@echo "=== Chess Dashboard ==="
	@kubectl get pods -n chess-dashboard 2>/dev/null || true
	@echo ""
	@echo "=== Resource Usage ==="
	@kubectl top nodes 2>/dev/null || echo "Metrics server not available yet"

logs: ## Tail logs for a namespace (usage: make logs SVC=chess-infra)
	@kubectl logs -f -n $(SVC) --all-containers --max-log-requests=10 -l app.kubernetes.io/part-of=chess-arena 2>/dev/null || echo "Usage: make logs SVC=<namespace>"

clean: down ## Alias for down

resource-check: ## Show memory usage vs 6GB budget
	@echo "=== Infrastructure RAM Budget (target: <6GB) ==="
	@kubectl top nodes 2>/dev/null || echo "Metrics server not available"
	@echo ""
	@echo "=== Pod Memory Usage (top 20) ==="
	@kubectl top pods -A --sort-by=memory 2>/dev/null | head -20 || echo "Metrics not available"

engine-logs: ## Tail logs for a specific engine (usage: make engine-logs ENGINE=stockfish)
	@kubectl logs -f -n chess-engines -l app.kubernetes.io/name=$(ENGINE) --all-containers 2>/dev/null || echo "Usage: make engine-logs ENGINE=<name>"

game-logs: ## Tail game manager logs (shows PGN output)
	@kubectl logs -f -n chess-services -l app.kubernetes.io/name=game-manager --all-containers 2>/dev/null || echo "Game manager not running"

engine-status: ## Show all engine pod status
	@echo "=== Engine Pods ==="
	@kubectl get pods -n chess-engines -o wide 2>/dev/null || echo "No engine pods found"
	@echo ""
	@echo "=== Engine Services ==="
	@kubectl get svc -n chess-engines 2>/dev/null || echo "No engine services found"

game-status: ## Show game manager status and recent games
	@echo "=== Game Manager Pod ==="
	@kubectl get pods -n chess-services -l app.kubernetes.io/name=game-manager -o wide 2>/dev/null || echo "Game manager not running"
	@echo ""
	@echo "=== Recent Games ==="
	@kubectl exec -n chess-services deploy/game-manager -- curl -s http://localhost:8000/games 2>/dev/null | python3 -m json.tool 2>/dev/null || echo "Cannot reach game manager"

deploy-engines: ## Build and deploy all engine services via Skaffold
	@skaffold run --module chess-arena

helm-deps: ## Update Helm chart dependencies (run after modifying Chart.yaml)
	@for chart in stockfish ethereal gnuchess arasan lc0 matchmaker analyzer api dashboard; do \
		echo "Updating $$chart dependencies..."; \
		helm dependency update deploy/helm/$$chart 2>/dev/null; \
	done

## Matchmaker management
matchmaker-logs: ## Stream matchmaker logs
	kubectl logs -f -n chess-services deploy/matchmaker

matchmaker-status: ## Show matchmaker status endpoint
	kubectl exec -n chess-services deploy/matchmaker -- curl -s http://localhost:8000/status | python3 -m json.tool

## Phase 5 — API + Dashboard management
api-logs: ## Tail api service logs
	@kubectl logs -f -n chess-services -l app.kubernetes.io/name=api --all-containers 2>/dev/null || echo "api not running"

dashboard-logs: ## Tail dashboard pod logs
	@kubectl logs -f -n chess-dashboard -l app.kubernetes.io/name=dashboard --all-containers 2>/dev/null || echo "dashboard not running"

apply-phase5-routes: ## Apply Phase 5 Istio HTTPRoutes (api + dashboard)
	@kubectl apply -f k8s/istio/httproute.yaml
	@kubectl apply -f k8s/istio/httproute-dashboard.yaml

smoke-phase5: ## Smoke test Phase 5 endpoints via Istio Gateway (requires active cluster)
	@echo "=== Phase 5 Smoke Test ==="
	@# This cluster uses the Gateway API Istio binding, so the ingress Service
	@# is named `<gateway-name>-istio` (here `chess-gateway-istio`), not the
	@# legacy `istio-ingressgateway` label from sidecar-mode installs. Discover
	@# it by querying the Gateway CR instead of hard-coding a label.
	@# On k3d the LoadBalancer ingress addresses are Docker bridge node IPs
	@# (172.19.x.x) that macOS hosts cannot reach directly — so always
	@# port-forward the Gateway Service. The Service is named after the
	@# Gateway CR (<gateway-name>-istio) in Gateway API mode.
	@GW_SVC=$$(kubectl get gateway -n istio-system chess-gateway -o jsonpath='{.metadata.name}-istio' 2>/dev/null); \
	if [ -z "$$GW_SVC" ]; then GW_SVC=chess-gateway-istio; fi; \
	kubectl port-forward -n istio-system svc/$$GW_SVC 18080:80 >/dev/null 2>&1 & PF_PID=$$!; \
	trap "kill $$PF_PID 2>/dev/null || true" EXIT INT TERM; \
	sleep 3; \
	GATEWAY_URL=http://localhost:18080; \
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

download-syzygy: ## Download Syzygy 5-piece endgame tablebases (~1GB)
	@mkdir -p $(HOME)/chess-data/syzygy
	@echo "Downloading Syzygy 5-piece tablebases to $(HOME)/chess-data/syzygy..."
	@echo "This downloads ~1GB of data. Tablebases are optional but improve engine endgame play."
	@curl -L https://tablebase.lichess.ovh/tables/standard/3-4-5/ -o /tmp/syzygy.tar.zst || echo "Direct download not available. See: https://chess.massimilianogoi.com/download/tablebases/"
	@echo "After downloading, place .rtbw and .rtbz files in $(HOME)/chess-data/syzygy/"
	@echo "Then recreate cluster: make down && make up"

db-migrate: ## Run Alembic migrations (port-forward PG first)
	cd services/matchmaker && alembic upgrade head
