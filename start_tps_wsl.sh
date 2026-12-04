#!/usr/bin/env bash
set -euo pipefail

CLUSTER_NAME="simplisafe-tps"
CONTEXT="kind-${CLUSTER_NAME}"
NAMESPACE="tps-system"
SERVICE="tps-svc"
LOCAL_PORT="7000"
REMOTE_PORT="8080"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEMO_DIR="$SCRIPT_DIR/simplisafe-tps-demo"

cd "$DEMO_DIR"

for cmd in docker kind kubectl; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "ERROR: '$cmd' is not installed or not in PATH." >&2
    exit 1
  fi
done

./setup.sh

kubectl --context "$CONTEXT" wait \
  --namespace "$NAMESPACE" \
  --for=condition=Available \
  "deployment/tps-control-plane" \
  --timeout=90s

echo ""
echo "Opening the TPS GUI at http://localhost:${LOCAL_PORT}"

if command -v wslview >/dev/null 2>&1; then
  wslview "http://localhost:${LOCAL_PORT}" >/dev/null 2>&1 &
elif command -v cmd.exe >/dev/null 2>&1; then
  cmd.exe /c start "http://localhost:${LOCAL_PORT}" >/dev/null 2>&1 &
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "http://localhost:${LOCAL_PORT}" >/dev/null 2>&1 &
fi

echo "Port forwarding is active. Press Ctrl+C to stop."
kubectl --context "$CONTEXT" port-forward \
  --namespace "$NAMESPACE" \
  "service/${SERVICE}" \
  "${LOCAL_PORT}:${REMOTE_PORT}"
