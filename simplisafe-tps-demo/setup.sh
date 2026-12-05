#!/usr/bin/env bash
set -euo pipefail

CLUSTER_NAME="simplisafe-tps"
CONTEXT="kind-${CLUSTER_NAME}"
NAMESPACE="tps-system"

echo "=== 1. Checking prerequisites ==="
for cmd in docker kind kubectl helm python3; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "ERROR: '$cmd' is not installed or not in PATH." >&2
    exit 1
  fi
done

echo "=== 2. Creating kind cluster ($CLUSTER_NAME) ==="
if kind get clusters | grep -q "^${CLUSTER_NAME}$"; then
  echo "Cluster '$CLUSTER_NAME' already exists. Reusing..."
else
  kind create cluster --name "$CLUSTER_NAME" --config kind-config.yaml
fi

echo "=== 3. Building TPS image ==="
docker build -t simplisafe-tps:v2 ./app

echo "=== 4. Loading TPS image into kind ==="
kind load docker-image simplisafe-tps:v2 --name "$CLUSTER_NAME"

echo "=== 5. Applying the API, sensor worker, scoped RBAC, CRD, and service ==="
kubectl --context "$CONTEXT" apply -f k8s/all.yaml

echo "=== 6. Restarting deployments to load the refreshed image ==="
kubectl --context "$CONTEXT" rollout restart \
  deployment/tps-control-plane deployment/tps-simulator \
  --namespace "$NAMESPACE"

echo "=== 7. Waiting for the CRD and both deployments ==="
kubectl --context "$CONTEXT" wait \
  --for=condition=Established \
  crd/testsuiteruns.tps.simplisafe.io \
  --timeout=60s
kubectl --context "$CONTEXT" rollout status \
  deployment/tps-control-plane --namespace "$NAMESPACE" --timeout=90s
kubectl --context "$CONTEXT" rollout status \
  deployment/tps-simulator --namespace "$NAMESPACE" --timeout=90s

echo "=== 8. Removing obsolete prototype-wide permissions ==="
kubectl --context "$CONTEXT" delete clusterrolebinding tps-binding \
  --ignore-not-found=true
kubectl --context "$CONTEXT" delete clusterrole tps-role \
  --ignore-not-found=true
kubectl --context "$CONTEXT" delete serviceaccount tps-sa \
  --namespace "$NAMESPACE" --ignore-not-found=true

echo "=== 9. Applying sample sensor journeys ==="
kubectl --context "$CONTEXT" apply -f k8s/samples.yaml

echo "=== 10. Installing Prometheus, Grafana, and cluster metrics ==="
bash ./setup_observability.sh

echo ""
echo "TPS sensor journey prototype and observability stack are ready."
echo "Run ./start_tps_wsl.sh to open the GUI and monitoring dashboards."
