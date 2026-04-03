#!/usr/bin/env bash
# teardown.sh - Clean teardown of the chess-arena k3d cluster and registry
# Usage: bash scripts/teardown.sh

set -euo pipefail

CLUSTER_NAME="chess-arena"
REGISTRY_NAME="chess-registry"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

info()  { echo -e "${GREEN}[INFO]${NC} $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $*"; }

# -------------------------------------------------------------------
# Delete cluster
# -------------------------------------------------------------------
if k3d cluster list 2>/dev/null | grep -q "$CLUSTER_NAME"; then
  info "Deleting cluster '$CLUSTER_NAME'..."
  k3d cluster delete "$CLUSTER_NAME"
  info "Cluster deleted."
else
  warn "Cluster '$CLUSTER_NAME' does not exist, nothing to delete."
fi

# -------------------------------------------------------------------
# Delete registry
# -------------------------------------------------------------------
if k3d registry list 2>/dev/null | grep -q "$REGISTRY_NAME"; then
  info "Deleting registry 'k3d-$REGISTRY_NAME'..."
  k3d registry delete "k3d-$REGISTRY_NAME"
  info "Registry deleted."
else
  warn "Registry 'k3d-$REGISTRY_NAME' does not exist, nothing to delete."
fi

echo ""
info "Teardown complete. All chess-arena resources removed."
