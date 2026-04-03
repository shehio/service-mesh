#!/usr/bin/env bash
# bootstrap.sh - Idempotent setup of k3d cluster with Istio ambient mode
# Usage: bash scripts/bootstrap.sh
# Safe to re-run: checks for existing resources before creating them.

set -euo pipefail

CLUSTER_NAME="chess-arena"
REGISTRY_NAME="chess-registry"
REGISTRY_PORT=5000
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
    version=$("$cmd" version --short 2>/dev/null || "$cmd" version --client --short 2>/dev/null || "$cmd" version 2>/dev/null | head -1 || echo "unknown")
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
  k3d cluster create "$CLUSTER_NAME" \
    --servers 1 \
    --agents 2 \
    --registry-use "$K3D_REGISTRY_REF" \
    --port "8080:80@loadbalancer" \
    --port "8443:443@loadbalancer" \
    --k3s-arg "--disable=traefik@server:0" \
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
  istioctl install --set profile=ambient --skip-confirmation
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
# Step 8: Print status summary
# -------------------------------------------------------------------
echo ""
info "========================================="
info "  Chess Engine Arena - Cluster Ready"
info "========================================="
echo ""
info "Cluster:    $CLUSTER_NAME"
info "Nodes:      $(kubectl get nodes --no-headers 2>/dev/null | wc -l | tr -d ' ')"
info "Registry:   registry.localhost:$REGISTRY_PORT"
info "Istio:      $(istioctl version --short 2>/dev/null | head -1 || echo 'unknown')"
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
info "Bootstrap complete. Run 'make status' for full cluster status."
