# SimpliSafe TPS Sensor Journey Prototype

This workspace contains a local Kubernetes prototype for Test Platform Services (TPS),
based on the architecture in
[SimpliSafe_TPS_Updated_Architecture_and_Schemas.pdf](./SimpliSafe_TPS_Updated_Architecture_and_Schemas.pdf)
and the product categories shown in [Sensors.jpg](./Sensors.jpg).

## What is modeled

- Entry/contact, Motion Gen 1 and Gen 2, Glassbreak, Temperature, Water, Panic,
  Smoke & Carbon Monoxide, and Extra Siren device roles.
- Product-informed event behavior such as contact-open thresholds, motion/pet
  classification scenarios, glass-material limitations, environmental alerts, panic
  alarm style, linked siren outputs, and optional monitoring dispatch.
- A `TestSuiteRun` CRD stores a scenario, household scale, virtual sensor inventory,
  run phase, verdict, representative event trace, and aggregated fleet results.
- A FastAPI control-plane deployment serves the GUI and API. A separate simulator
  worker deployment simulates each requested household (up to 5,000), then writes
  aggregate event/outcome counts and the first household's trace.
- Namespaced, separate API/worker service accounts and roles; a `ClusterIP` service;
  non-root containers and resource requests/limits.
- A WSL launcher exposes the GUI at `http://localhost:7000` using
  `kubectl port-forward` to the service on port 8080.

**This is a software-only prototype.** It does not connect to, control, or reproduce
SimpliSafe devices, their radio protocols, firmware, or measured response times.
Synthetic event timing is an ordering aid, not a latency or HIL parity claim. Sensor
facts and scope limitations are documented with sources in
[docs/architecture.md](./docs/architecture.md).

## Architecture deliverables

- [Detailed architecture and sensor behavior](./docs/architecture.md)
- [Architecture PDF](./docs/architecture.pdf)
- SVG diagrams: [target architecture](./docs/architecture/diagrams/target-architecture.svg),
  [local deployment](./docs/architecture/diagrams/local-deployment.svg),
  [sensor event flow](./docs/architecture/diagrams/sensor-event-flow.svg),
  [run lifecycle](./docs/architecture/diagrams/run-lifecycle.svg), and
  [data contracts](./docs/architecture/diagrams/data-contracts.svg)

## Build and deploy

Prerequisites: Docker, Kind, kubectl, and WSL (for the WSL launcher).

Build the container image only:

```bash
./build_demo.sh
```

Deploy or update the Kind cluster and open the GUI:

```bash
./start_tps_wsl.sh
```

Alternatively, deploy without the port forward:

```bash
cd simplisafe-tps-demo
./setup.sh
```

The setup builds and loads `simplisafe-tps:v2`, applies the CRD/RBAC/API/worker/Service,
restarts both deployments to pick up the refreshed local image, waits for them to become
available, removes obsolete broad cluster-wide prototype permissions, and creates
representative sensor runs.

Keep the WSL launcher terminal open while using the GUI. Press `Ctrl+C` to stop the
port forward. The GUI endpoint is `http://localhost:7000`; the in-cluster Service and
container listen on port 8080.

## Try a sensor journey

The GUI lets you choose a scenario, household scale, sensor inventory, optional
professional-monitoring branch, panic alarm style, temperature threshold, and network
fault profile. Scenarios include:

- Entry alarm and LTE-backup journey
- Motion event and Gen 2 pet-mode check
- Standard and unsupported glass-material checks
- Water contact and low-temperature threshold
- Audible/silent panic, smoke, and CO alarms
- Nuisance cooking-smoke classification

The worker records the expected device event, Base Station decision, siren outputs,
cloud delivery, optional monitoring dispatch, mobile notification, and completion in
each virtual household's modeled journey. The CRD status contains event and outcome
totals for the fleet while retaining only the first household's ordered trace, keeping
status documents bounded. A total communications outage becomes a drift failure;
Wi-Fi loss with a modeled LTE backup records the failover path.

## Inspect resources and run tests

```bash
kubectl --context kind-simplisafe-tps get tsr -n tps-system
kubectl --context kind-simplisafe-tps get deploy,svc,pods -n tps-system
kubectl --context kind-simplisafe-tps logs -n tps-system deployment/tps-simulator
curl http://localhost:7000/api/sensors
curl http://localhost:7000/api/runs
python3 -m unittest discover -s simplisafe-tps-demo/tests -v
```

Each requested household is run through the same deterministic software scenario.
The trace represents `household-00001`; `fleetSummary` records aggregate event,
alarm, delivery, monitoring, mobile, sensor, and installed-device counts. This is
bounded software simulation, not a pod, physical sensor, or independently randomized
home per household, and its timings are not measured product or HIL results.
