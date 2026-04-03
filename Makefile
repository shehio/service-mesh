.DEFAULT_GOAL := help

.PHONY: up down status logs clean resource-check help engine-logs game-logs engine-status game-status deploy-engines helm-deps

CLUSTER_NAME := chess-arena
REGISTRY_NAME := k3d-chess-registry

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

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
	@for chart in stockfish ethereal gnuchess arasan rubichess crafty game-manager; do \
		echo "Updating $$chart dependencies..."; \
		helm dependency update deploy/helm/$$chart 2>/dev/null; \
	done
