---
name: tps-sensor-journey
description: Use when developing, deploying, validating, or documenting the TPS Sensor Journey prototype and its Kind, Prometheus, and Grafana stack.
---

# TPS Sensor Journey development

Use this skill to continue work in the TPS Sensor Journey repository. Treat live
cluster state and the notes below as a starting point, not proof: inspect the current
worktree and re-check deployments before making assumptions.

## Resume safely

1. Locate the repository and read `README.md` and `docs/architecture.md`.
2. Check `git status` before editing. Preserve existing user changes; do not commit or
   push unless asked.
3. Use the explicit Kind context `kind-simplisafe-tps` for Kubernetes commands.
   Verify the context and cluster before deploying.
4. Keep changes narrow, update directly related tests and documentation, and validate
   before reporting completion.

## System architecture

- `simplisafe-tps-demo/app/main.py` serves the FastAPI API and `app/index.html` GUI.
  `app/worker.py` processes `TestSuiteRun` custom resources; the CRD and namespaced
  RBAC are in `simplisafe-tps-demo/k8s/all.yaml`.
- Runs are deterministic software simulations for up to 5,000 virtual households.
  The worker stores one representative household trace and fleet aggregates; this is
  not a physical-device, firmware, RF, HIL, or measured-latency simulator.
- TPS API and worker Prometheus instrumentation is in `app/metrics.py`. The API
  exposes `/metrics`; worker metrics are served on port 8000.
- `kube-prometheus-stack` is pinned to chart version 94.5.0 in
  `simplisafe-tps-demo/setup_observability.sh`. It installs Prometheus, Grafana,
  node-exporter, kube-state-metrics, and kubelet/cAdvisor scraping. TPS
  `ServiceMonitor` resources and the 12-panel dashboard are in
  `simplisafe-tps-demo/k8s/observability.yaml`.
- Grafana's dashboard is embedded in the existing GUI. Its canonical route is
  `/d/tps-observability/tps-and-cluster-overview`; the dashboard ConfigMap filename
  `tps-cluster-overview.json` is not the route slug. Embedding requires
  `grafana.ini.security.allow_embedding: true` (not a `server` setting). Check the
  dashboard response has no `X-Frame-Options: deny` if the iframe fails.
- There is no separate Kubernetes Dashboard. Grafana's provisioned TPS/cluster
  dashboard and chart-provided Kubernetes dashboards provide the cluster GUI.

## Deploy and operate

- From the repository root, `./start_tps_wsl.sh` builds/loads the image, applies the
  application, runs observability setup, restarts deployments, then holds three
  localhost-only port-forwards open: TPS GUI 7000, Grafana 3000, Prometheus 9090.
  Keep its terminal open; Ctrl+C stops the forwards.
- `./simplisafe-tps-demo/setup.sh` deploys without keeping forwards open. For an
  observability-only upgrade, run `bash simplisafe-tps-demo/setup_observability.sh`;
  that file may not have its executable bit set.
- Port-forwards can disconnect when their target pods are replaced. After a rollout,
  verify all three local ports and restart the launcher if any forward is down.
- Services are `ClusterIP`; Grafana anonymous access is Viewer-only and safe only for
  the local development forward. Do not expose it publicly or print the generated
  Grafana admin Secret.
- Prometheus retains up to seven days on ephemeral storage. TPS counters reset when
  API/worker pods restart; persisted `TestSuiteRun` resources remain the run history.
  Node/container metrics describe Kind's Linux nodes, not the Windows host.

## Validation checklist

- Unit tests: `pytest -q`
- Shell syntax: `bash -n start_tps_wsl.sh simplisafe-tps-demo/setup_observability.sh`
- Check `git diff --check`.
- Check API/Grafana/Prometheus health at ports 7000/3000/9090 and inspect
  `http://localhost:9090/targets`; TPS API, worker, node-exporter,
  kube-state-metrics, and kubelet/cAdvisor targets should be up.
- For an end-to-end check, submit one small `entry_alarm` run through `/api/runs`,
  confirm it reaches `Completed` with a verdict, then query
  `sum(tps_runs_submitted_total)`, `sum(tps_runs_completed_total)`, and
  `sum(tps_simulated_events_total)` in Prometheus. This creates a persistent run
  resource, so do not repeat it unnecessarily.
- Confirm the GUI's Monitoring section renders the Grafana dashboard, not only that
  the Grafana health endpoint responds.

## Last verified baseline

On 2026-12-04, the GUI, Grafana, and Prometheus endpoints responded; all 18 active
Prometheus targets were up. Run `prometheus-final-validation-520aef` completed with
`PASS` and 9 events, and the embedded dashboard displayed 1 submitted run, 1 completed
run, and 9 events. This is a snapshot, not a guarantee of current cluster state. The
development changes were not committed or pushed.

## Documentation

Keep `README.md` and `docs/architecture.md` aligned with runtime behavior, limitations,
ports, and monitoring configuration. Mermaid sources and their SVGs live under
`docs/architecture/`; `docs/architecture.pdf` is a generated deliverable and should
be regenerated after substantive architecture or documentation edits.
