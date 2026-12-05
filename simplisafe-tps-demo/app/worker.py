import asyncio
import logging
import os
from time import perf_counter
from datetime import datetime, timezone
from typing import Any

from kubernetes import client, config
from kubernetes.client.exceptions import ApiException
from prometheus_client import start_http_server

from metrics import (
    PENDING_RUNS,
    RUN_PROCESSING_DURATION,
    RUNS_COMPLETED,
    RUNS_STARTED,
    SIMULATED_DEVICES,
    SIMULATED_EVENTS,
    SIMULATED_HOUSEHOLDS,
    SIMULATED_SENSOR_EVENTS,
    WORKER_KUBERNETES_API_ERRORS,
)
from sensor_simulator import SCENARIOS, simulate_fleet

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("tps-simulator-worker")

NAMESPACE = os.getenv("POD_NAMESPACE", "tps-system")
GROUP = "tps.simplisafe.io"
VERSION = "v1alpha1"
PLURAL = "testsuiteruns"
POLL_SECONDS = 2


def _status_patch(api: client.CustomObjectsApi, name: str, status: dict[str, Any]) -> None:
    api.patch_namespaced_custom_object_status(
        GROUP,
        VERSION,
        NAMESPACE,
        PLURAL,
        name,
        {"status": status},
    )


async def process_run(api: client.CustomObjectsApi, item: dict[str, Any]) -> None:
    name = item["metadata"]["name"]
    spec = item.get("spec", {})
    scenario_value = spec.get("scenario")
    scenario = (
        scenario_value
        if isinstance(scenario_value, str) and scenario_value in SCENARIOS
        else "unknown"
    )
    logger.info("Starting sensor journey run %s", name)
    _status_patch(
        api,
        name,
        {
            "phase": "Running",
            "startedAt": datetime.now(timezone.utc).isoformat(),
            "worker": os.getenv("HOSTNAME", "tps-simulator"),
        },
    )
    RUNS_STARTED.labels(scenario=scenario).inc()
    processing_started = perf_counter()

    try:
        result = simulate_fleet(name, spec)
    except (TypeError, ValueError, KeyError) as error:
        logger.exception("Invalid run specification for %s", name)
        _status_patch(
            api,
            name,
            {
                "phase": "Failed",
                "verdict": "ERROR",
                "summary": str(error),
                "completedAt": datetime.now(timezone.utc).isoformat(),
            },
        )
        RUNS_COMPLETED.labels(scenario=scenario, verdict="ERROR").inc()
        RUN_PROCESSING_DURATION.labels(scenario=scenario).observe(
            perf_counter() - processing_started
        )
        return
    _status_patch(api, name, result)
    RUNS_COMPLETED.labels(
        scenario=scenario,
        verdict=result["verdict"],
    ).inc()
    households = result["fleetSummary"]["processedHouseholds"]
    SIMULATED_HOUSEHOLDS.labels(scenario=scenario).inc(households)
    SIMULATED_EVENTS.labels(scenario=scenario).inc(
        result["fleetSummary"]["eventCount"]
    )
    for device, count in spec["sensorCounts"].items():
        SIMULATED_DEVICES.labels(scenario=scenario, device=device).inc(
            count * households
        )
    event_sensors = {
        event["type"]: (
            result["sensorType"]
            if event["source"] == "sensor"
            else "extra_siren"
        )
        for event in result["trace"]["events"]
        if event["source"] in {"sensor", "actuator"}
    }
    for event_type, count in result["fleetSummary"]["eventTypeCounts"].items():
        sensor = event_sensors.get(event_type)
        if sensor is not None:
            SIMULATED_SENSOR_EVENTS.labels(
                scenario=scenario,
                sensor=sensor,
                event_type=event_type,
            ).inc(count)
    RUN_PROCESSING_DURATION.labels(scenario=scenario).observe(
        perf_counter() - processing_started
    )
    logger.info(
        "Completed run %s: phase=%s verdict=%s households=%d event_count=%d",
        name,
        result["phase"],
        result["verdict"],
        result["fleetSummary"]["processedHouseholds"],
        result["fleetSummary"]["eventCount"],
    )


async def run_worker() -> None:
    metrics_port = int(os.getenv("METRICS_PORT", "8000"))
    start_http_server(metrics_port)
    logger.info("Prometheus metrics listening on port %d", metrics_port)
    config.load_incluster_config()
    api = client.CustomObjectsApi()
    logger.info("Watching TestSuiteRun resources in namespace %s", NAMESPACE)

    while True:
        try:
            items = api.list_namespaced_custom_object(
                GROUP, VERSION, NAMESPACE, PLURAL
            ).get("items", [])
            pending_items = [
                item
                for item in items
                if item.get("status", {}).get("phase", "Pending") == "Pending"
            ]
            PENDING_RUNS.set(len(pending_items))
            for item in pending_items:
                await process_run(api, item)
        except ApiException:
            WORKER_KUBERNETES_API_ERRORS.inc()
            logger.exception("Kubernetes API request failed; retrying after backoff")
            await asyncio.sleep(POLL_SECONDS)
        await asyncio.sleep(POLL_SECONDS)


if __name__ == "__main__":
    asyncio.run(run_worker())
