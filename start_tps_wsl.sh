#!/usr/bin/env bash
set -euo pipefail

CLUSTER_NAME="simplisafe-tps"
CONTEXT="kind-${CLUSTER_NAME}"
NAMESPACE="tps-system"
SERVICE="tps-svc"
LOCAL_PORT="7000"
REMOTE_PORT="8080"
MONITORING_NAMESPACE="monitoring"
GRAFANA_SERVICE="tps-observability-grafana"
PROMETHEUS_SERVICE="tps-observability-kube-pro-prometheus"
FORWARD_PIDS=()

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEMO_DIR="$SCRIPT_DIR/simplisafe-tps-demo"

cd "$DEMO_DIR"

for cmd in docker kind kubectl helm python3 curl; do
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

cleanup_port_forwards() {
  for pid in "${FORWARD_PIDS[@]}"; do
    kill "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
  done
}
trap cleanup_port_forwards EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

start_forward() {
  local service_namespace="$1"
  local service_name="$2"
  local port_mapping="$3"
  local ready_url="$4"
  local display_name="$5"

  kubectl --context "$CONTEXT" port-forward \
    --namespace "$service_namespace" \
    "service/${service_name}" \
    "$port_mapping" &
  local pid=$!
  FORWARD_PIDS+=("$pid")

  for _ in {1..30}; do
    if ! kill -0 "$pid" 2>/dev/null; then
      wait "$pid" || true
      echo "ERROR: ${display_name} port-forward exited before becoming ready." >&2
      return 1
    fi
    if curl --fail --silent --max-time 2 "$ready_url" >/dev/null; then
      echo "${display_name} is available at ${ready_url}"
      return 0
    fi
    sleep 1
  done

  echo "ERROR: ${display_name} did not become ready at ${ready_url}." >&2
  return 1
}

echo ""
echo "Starting local-only GUI and monitoring port forwards."

start_forward "$MONITORING_NAMESPACE" "$GRAFANA_SERVICE" \
  "3000:80" "http://127.0.0.1:3000/api/health" "Grafana"
start_forward "$MONITORING_NAMESPACE" "$PROMETHEUS_SERVICE" \
  "9090:9090" "http://127.0.0.1:9090/-/ready" "Prometheus"
start_forward "$NAMESPACE" "$SERVICE" \
  "${LOCAL_PORT}:${REMOTE_PORT}" "http://127.0.0.1:${LOCAL_PORT}/api/healthz" "TPS GUI"

if command -v wslview >/dev/null 2>&1; then
  wslview "http://localhost:${LOCAL_PORT}" >/dev/null 2>&1 &
elif command -v cmd.exe >/dev/null 2>&1; then
  cmd.exe /c start "http://localhost:${LOCAL_PORT}" >/dev/null 2>&1 &
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "http://localhost:${LOCAL_PORT}" >/dev/null 2>&1 &
fi

echo "GUI: http://localhost:${LOCAL_PORT}"
echo "Grafana system dashboard: http://localhost:3000/d/tps-system-overview/tps-system-overview"
echo "Grafana test dashboard: http://localhost:3000/d/tps-test-analytics/tps-test-analytics"
echo "Grafana Entry Sensor dashboard: http://localhost:3000/d/tps-sensor-entry/entry"
echo "Grafana Temperature Sensor dashboard: http://localhost:3000/d/tps-sensor-temperature/temperature"
echo "Prometheus: http://localhost:9090"
echo "Port forwarding is active. Press Ctrl+C to stop all forwards."
wait
