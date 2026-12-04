#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$SCRIPT_DIR/simplisafe-tps-demo/app"
IMAGE="simplisafe-tps:v2"

if ! command -v docker >/dev/null 2>&1; then
  echo "ERROR: docker is not installed or not in PATH." >&2
  exit 1
fi

if [[ ! -f "$APP_DIR/Dockerfile" ]]; then
  echo "ERROR: TPS application sources are missing at $APP_DIR." >&2
  exit 1
fi

docker build --tag "$IMAGE" "$APP_DIR"
echo "Built $IMAGE."
