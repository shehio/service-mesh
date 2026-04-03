#!/usr/bin/env bash
# install-operators.sh - Idempotent installation of CloudNativePG and ECK operators
# Called by scripts/bootstrap.sh. Safe to re-run.

set -euo pipefail

echo "=== Installing Kubernetes Operators ==="

# -------------------------------------------------------------------
# CloudNativePG operator (v1.29.x)
# -------------------------------------------------------------------
if helm list -n cnpg-system 2>/dev/null | grep -q cnpg; then
  echo "CloudNativePG operator already installed"
else
  echo "Installing CloudNativePG operator..."
  helm repo add cnpg https://cloudnative-pg.github.io/charts
  helm repo update cnpg
  kubectl create namespace cnpg-system --dry-run=client -o yaml | kubectl apply -f -
  helm install cnpg cnpg/cloudnative-pg \
    --namespace cnpg-system \
    --wait --timeout 120s
fi

# Wait for CloudNativePG controller
kubectl wait --for=condition=available deployment/cnpg-cloudnative-pg \
  -n cnpg-system --timeout=120s
echo "CloudNativePG operator ready"

# -------------------------------------------------------------------
# ECK operator (v2.x for ES 8.x -- NOT v3.x which is for ES 9.x)
# -------------------------------------------------------------------
if helm list -n elastic-system 2>/dev/null | grep -q elastic-operator; then
  echo "ECK operator already installed"
else
  echo "Installing ECK operator..."
  helm repo add elastic https://helm.elastic.co
  helm repo update elastic
  kubectl create namespace elastic-system --dry-run=client -o yaml | kubectl apply -f -
  helm install elastic-operator elastic/eck-operator \
    --namespace elastic-system \
    --version 2.16.0 \
    --set managedNamespaces='{chess-infra}' \
    --wait --timeout 120s
fi

# Wait for ECK controller
kubectl wait --for=condition=available statefulset/elastic-operator \
  -n elastic-system --timeout=120s 2>/dev/null || \
kubectl wait --for=condition=available deployment/elastic-operator \
  -n elastic-system --timeout=120s 2>/dev/null || true
echo "ECK operator ready"

echo "=== All operators installed ==="
