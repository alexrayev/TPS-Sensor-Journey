import asyncio
import logging
import os
from datetime import datetime, timezone
from typing import Any

from kubernetes import client, config
from kubernetes.client.exceptions import ApiException

from sensor_simulator import simulate_fleet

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
        return
    _status_patch(api, name, result)
    logger.info(
        "Completed run %s: phase=%s verdict=%s households=%d event_count=%d",
        name,
        result["phase"],
        result["verdict"],
        result["fleetSummary"]["processedHouseholds"],
        result["fleetSummary"]["eventCount"],
    )


async def run_worker() -> None:
    config.load_incluster_config()
    api = client.CustomObjectsApi()
    logger.info("Watching TestSuiteRun resources in namespace %s", NAMESPACE)

    while True:
        try:
            items = api.list_namespaced_custom_object(
                GROUP, VERSION, NAMESPACE, PLURAL
            ).get("items", [])
            for item in items:
                phase = item.get("status", {}).get("phase", "Pending")
                if phase == "Pending":
                    await process_run(api, item)
        except ApiException:
            logger.exception("Kubernetes API request failed; retrying after backoff")
            await asyncio.sleep(POLL_SECONDS)
        await asyncio.sleep(POLL_SECONDS)


if __name__ == "__main__":
    asyncio.run(run_worker())
