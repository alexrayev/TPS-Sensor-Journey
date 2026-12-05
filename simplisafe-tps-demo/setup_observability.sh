#!/usr/bin/env bash
set -euo pipefail

CONTEXT="kind-simplisafe-tps"
NAMESPACE="monitoring"
RELEASE="tps-observability"
CHART_VERSION="94.5.0"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

cd "$SCRIPT_DIR"

for cmd in helm kubectl python3; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "ERROR: '$cmd' is not installed or not in PATH." >&2
    exit 1
  fi
done

kubectl --context "$CONTEXT" create namespace "$NAMESPACE" \
  --dry-run=client -o yaml | kubectl --context "$CONTEXT" apply -f -

if ! kubectl --context "$CONTEXT" get secret tps-grafana-admin \
  --namespace "$NAMESPACE" >/dev/null 2>&1; then
  python3 -c 'import secrets, sys; sys.stdout.write(secrets.token_urlsafe(32))' |
    kubectl --context "$CONTEXT" create secret generic tps-grafana-admin \
      --namespace "$NAMESPACE" \
      --from-literal=admin-user=admin \
      --from-file=admin-password=/dev/stdin
fi

helm upgrade --install "$RELEASE" kube-prometheus-stack \
  --repo https://prometheus-community.github.io/helm-charts \
  --version "$CHART_VERSION" \
  --kube-context "$CONTEXT" \
  --namespace "$NAMESPACE" \
  --values k8s/observability-values.yaml \
  --wait \
  --timeout 10m

kubectl --context "$CONTEXT" apply -f k8s/observability.yaml
kubectl --context "$CONTEXT" apply -f k8s/dashboards.yaml
kubectl --context "$CONTEXT" rollout status \
  deployment/tps-observability-grafana \
  --namespace "$NAMESPACE" \
  --timeout=180s
kubectl --context "$CONTEXT" rollout status \
  deployment/tps-observability-kube-state-metrics \
  --namespace "$NAMESPACE" \
  --timeout=180s
kubectl --context "$CONTEXT" rollout status \
  daemonset/tps-observability-prometheus-node-exporter \
  --namespace "$NAMESPACE" \
  --timeout=180s
kubectl --context "$CONTEXT" wait \
  --for=condition=Ready pod \
  --selector=app.kubernetes.io/name=prometheus \
  --namespace "$NAMESPACE" \
  --timeout=300s

echo "Prometheus and Grafana are ready in namespace '$NAMESPACE'."
