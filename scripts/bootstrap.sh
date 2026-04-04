#!/usr/bin/env bash
# bootstrap.sh - Idempotent setup of k3d cluster with Istio ambient mode
# Usage: bash scripts/bootstrap.sh
# Safe to re-run: checks for existing resources before creating them.

set -euo pipefail

CLUSTER_NAME="chess-arena"
REGISTRY_NAME="chess-registry"
REGISTRY_PORT=5050
K3D_REGISTRY_REF="k3d-${REGISTRY_NAME}:${REGISTRY_PORT}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

info()  { echo -e "${GREEN}[INFO]${NC} $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*"; }

# -------------------------------------------------------------------
# Step 1: Check prerequisites
# -------------------------------------------------------------------
info "Checking prerequisites..."

MISSING=()
for cmd in docker k3d kubectl helm istioctl; do
  if ! command -v "$cmd" &>/dev/null; then
    MISSING+=("$cmd")
  else
    version=$(timeout 5 "$cmd" version --short 2>/dev/null || timeout 5 "$cmd" version --client --short 2>/dev/null || timeout 5 "$cmd" version --remote=false 2>/dev/null | head -1 || echo "unknown")
    info "  $cmd: $version"
  fi
done

if [ ${#MISSING[@]} -gt 0 ]; then
  error "Missing required tools: ${MISSING[*]}"
  error "Install them before running this script."
  exit 1
fi

# Verify Docker is running
if ! docker info &>/dev/null; then
  error "Docker daemon is not running. Please start Docker first."
  exit 1
fi

info "All prerequisites satisfied."
echo ""

# -------------------------------------------------------------------
# Step 2: Create local registry
# -------------------------------------------------------------------
info "Setting up local registry..."

if k3d registry list 2>/dev/null | grep -q "$REGISTRY_NAME"; then
  info "  Registry '$REGISTRY_NAME' already exists, skipping creation."
else
  info "  Creating registry '$REGISTRY_NAME' on port $REGISTRY_PORT..."
  k3d registry create "$REGISTRY_NAME" --port "$REGISTRY_PORT"
  info "  Registry created at registry.localhost:$REGISTRY_PORT"
fi

echo ""

# -------------------------------------------------------------------
# Step 3: Create k3d cluster
# -------------------------------------------------------------------
info "Setting up k3d cluster..."

if k3d cluster list 2>/dev/null | grep -q "$CLUSTER_NAME"; then
  info "  Cluster '$CLUSTER_NAME' already exists, skipping creation."
else
  info "  Creating cluster '$CLUSTER_NAME' (1 server + 2 agents)..."
  # --volume: Mount host Syzygy 5-piece endgame tablebases into all k3d nodes.
  # Download tablebases to $HOME/chess-data/syzygy/ first (see: make download-syzygy).
  # NOTE: Volume mounts only take effect at cluster creation time (Pitfall 2).
  # Existing clusters need 'make down && make up' to pick up this change.
  k3d cluster create "$CLUSTER_NAME" \
    --servers 1 \
    --agents 2 \
    --registry-use "$K3D_REGISTRY_REF" \
    --port "8080:80@loadbalancer" \
    --port "8443:443@loadbalancer" \
    --k3s-arg "--disable=traefik@server:0" \
    --volume "$HOME/chess-data/syzygy:/data/syzygy@all" \
    --wait
  info "  Cluster created successfully."
fi

# Ensure kubeconfig is set
info "  Merging kubeconfig for cluster '$CLUSTER_NAME'..."
k3d kubeconfig merge "$CLUSTER_NAME" --kubeconfig-switch-context &>/dev/null || true

# Wait for nodes to be ready
info "  Waiting for nodes to be ready..."
kubectl wait --for=condition=Ready nodes --all --timeout=120s

echo ""

# -------------------------------------------------------------------
# Step 4: Install Gateway API CRDs
# -------------------------------------------------------------------
info "Installing Gateway API CRDs..."

if kubectl get crd gateways.gateway.networking.k8s.io &>/dev/null; then
  info "  Gateway API CRDs already installed, skipping."
else
  info "  Applying Gateway API CRDs v1.2.1..."
  kubectl apply -f https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.2.1/standard-install.yaml
  info "  Gateway API CRDs installed."
fi

echo ""

# -------------------------------------------------------------------
# Step 5: Install Istio in ambient mode
# -------------------------------------------------------------------
info "Installing Istio in ambient mode..."

if kubectl get namespace istio-system &>/dev/null && kubectl get deployment istiod -n istio-system &>/dev/null; then
  info "  Istio already installed in istio-system, skipping installation."
else
  info "  Installing Istio with ambient profile..."
  istioctl install --set profile=ambient \
    --set values.cni.cniConfDir=/var/lib/rancher/k3s/agent/etc/cni/net.d \
    --set values.cni.cniBinDir=/var/lib/rancher/k3s/data/cni \
    --skip-confirmation
  info "  Waiting for istiod to be ready..."
  kubectl wait --for=condition=available deployment/istiod -n istio-system --timeout=120s
  info "  Waiting for ztunnel DaemonSet to roll out..."
  kubectl rollout status daemonset/ztunnel -n istio-system --timeout=120s
  info "  Istio ambient mode installed successfully."
fi

echo ""

# -------------------------------------------------------------------
# Step 6: Create namespaces
# -------------------------------------------------------------------
info "Creating namespaces..."

kubectl apply -f "$PROJECT_ROOT/k8s/namespaces.yaml"
info "  Namespaces created/verified."

echo ""

# -------------------------------------------------------------------
# Step 7: Apply Istio security policies and Gateway resources
# -------------------------------------------------------------------
info "Applying Istio security policies..."

kubectl apply -f "$PROJECT_ROOT/k8s/istio/peer-authentication.yaml"
info "  PeerAuthentication policies applied (STRICT mTLS)."

kubectl apply -f "$PROJECT_ROOT/k8s/istio/gateway.yaml"
info "  Gateway resource applied."

kubectl apply -f "$PROJECT_ROOT/k8s/istio/httproute.yaml"
info "  HTTPRoute resource applied."

echo ""

# -------------------------------------------------------------------
# Step 8: Install operators (CloudNativePG, ECK)
# -------------------------------------------------------------------
info "Installing operators..."

bash "$PROJECT_ROOT/k8s/operators/install-operators.sh"

echo ""

# -------------------------------------------------------------------
# Step 9: Deploy PostgreSQL cluster
# -------------------------------------------------------------------
info "Deploying PostgreSQL..."

kubectl apply -f "$PROJECT_ROOT/k8s/postgres/cluster.yaml"
info "  Waiting for PostgreSQL to be ready..."
# CloudNativePG clusters take time to initialize
kubectl wait --for=condition=Ready cluster/chess-db \
  -n chess-infra --timeout=300s 2>/dev/null || \
warn "PostgreSQL still initializing (will be ready shortly)"

echo ""

# -------------------------------------------------------------------
# Step 10: Deploy Elasticsearch cluster
# -------------------------------------------------------------------
info "Deploying Elasticsearch..."

kubectl apply -f "$PROJECT_ROOT/k8s/elasticsearch/cluster.yaml"
info "  Waiting for Elasticsearch to be ready..."
# ES takes time to initialize JVM and indices
kubectl wait --for=jsonpath='{.status.health}'=green elasticsearch/chess-es \
  -n chess-infra --timeout=300s 2>/dev/null || \
kubectl wait --for=jsonpath='{.status.health}'=yellow elasticsearch/chess-es \
  -n chess-infra --timeout=300s 2>/dev/null || \
warn "Elasticsearch still initializing (will be ready shortly)"

echo ""

# -------------------------------------------------------------------
# Step 11: Configure Elasticsearch index defaults
# -------------------------------------------------------------------
info "Configuring Elasticsearch index defaults..."

# Set number_of_replicas to 0 for single-node (per D-07)
ES_POD=$(kubectl get pods -n chess-infra -l elasticsearch.k8s.elastic.co/cluster-name=chess-es -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)
if [ -n "$ES_POD" ]; then
  kubectl exec -n chess-infra "$ES_POD" -- curl -s -X PUT "localhost:9200/_template/default_template" \
    -H 'Content-Type: application/json' \
    -d '{"index_patterns":["*"],"settings":{"number_of_replicas":0}}' 2>/dev/null || \
  warn "ES template will be configured after full startup"
else
  warn "ES pod not yet available -- template will be configured on next run"
fi

echo ""

# -------------------------------------------------------------------
# Step 12: Copy PostgreSQL secret to chess-services namespace
# -------------------------------------------------------------------
info "Copying PostgreSQL secret to chess-services namespace..."

if kubectl get secret chess-db-app -n chess-infra >/dev/null 2>&1; then
  kubectl get secret chess-db-app -n chess-infra -o json \
    | jq 'del(.metadata.resourceVersion, .metadata.uid, .metadata.creationTimestamp, .metadata.ownerReferences) | .metadata.namespace = "chess-services"' \
    | kubectl apply -f -
  info "  PostgreSQL secret copied to chess-services"
else
  warn "chess-db-app secret not yet available in chess-infra (PG may still be initializing)"
  warn "Re-run 'make up' after PostgreSQL is fully ready to copy the secret"
fi

echo ""

# -------------------------------------------------------------------
# Step 13: Print status summary
# -------------------------------------------------------------------
echo ""
info "========================================="
info "  Chess Engine Arena - Cluster Ready"
info "========================================="
echo ""
info "Cluster:    $CLUSTER_NAME"
info "Nodes:      $(kubectl get nodes --no-headers 2>/dev/null | wc -l | tr -d ' ')"
info "Registry:   registry.localhost:$REGISTRY_PORT"
info "Istio:      $(istioctl version --short --remote=false 2>/dev/null | head -1 || echo 'unknown')"
echo ""
info "Namespaces:"
kubectl get ns chess-infra chess-engines chess-services chess-dashboard --no-headers 2>/dev/null | while read -r line; do
  info "  $line"
done
echo ""
info "Gateway:"
kubectl get gateway -n istio-system --no-headers 2>/dev/null | while read -r line; do
  info "  $line"
done
echo ""
info "Database Status:"
kubectl get pods -n chess-infra --no-headers 2>/dev/null | while read -r line; do
  info "  $line"
done
echo ""
info "PG Secret Status:"
kubectl get secret chess-db-app -n chess-services 2>/dev/null && info "  PG secret available in chess-services" || warn "  PG secret NOT yet in chess-services"
echo ""
info "Resource Usage:"
kubectl top nodes 2>/dev/null || info "  Metrics not available yet (wait ~60s)"
echo ""
info "Bootstrap complete. Run 'make status' for full cluster status."
