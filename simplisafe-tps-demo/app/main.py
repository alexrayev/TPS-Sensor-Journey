from __future__ import annotations

import re
import uuid
from pathlib import Path
from time import perf_counter
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, Response
from kubernetes import client, config
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.middleware.base import RequestResponseEndpoint

from metrics import HTTP_REQUEST_DURATION, HTTP_REQUESTS, RUNS_SUBMITTED
from sensor_simulator import (
    DEFAULT_SENSOR_COUNTS,
    MAX_HOUSEHOLDS,
    SCENARIOS,
    SENSOR_CATALOG,
    validate_sensor_counts,
)

NAMESPACE = "tps-system"
GROUP = "tps.simplisafe.io"
VERSION = "v1alpha1"
PLURAL = "testsuiteruns"

config.load_incluster_config()
custom_api = client.CustomObjectsApi()
UI_HTML = Path(__file__).with_name("index.html").read_text(encoding="utf-8")

app = FastAPI(title="SimpliSafe TPS Sensor Journey Simulator")


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    name: str = Field(min_length=1, max_length=52)
    firmware_version: str = Field(alias="firmwareVersion", min_length=1, max_length=60)
    scenario: str
    households: int = Field(default=1, ge=1, le=MAX_HOUSEHOLDS)
    sensor_counts: dict[str, int] = Field(
        default_factory=lambda: dict(DEFAULT_SENSOR_COUNTS),
        alias="sensorCounts",
    )
    professional_monitoring: bool = Field(default=True, alias="professionalMonitoring")
    panic_alarm_style: Literal["audible", "silent"] = Field(
        default="audible",
        alias="panicAlarmStyle",
    )
    chaos_profile: Literal[
        "none",
        "wifi_blackhole_lte_failover",
        "cellular_outage",
    ] = Field(default="none", alias="chaosProfile")
    temperature_threshold_f: float = Field(
        default=41,
        ge=-20,
        le=140,
        alias="temperatureThresholdF",
    )

    @model_validator(mode="after")
    def validate_inventory(self) -> RunRequest:
        validate_sensor_counts(self.scenario, self.sensor_counts)
        return self


@app.get("/", response_class=HTMLResponse)
def ui() -> str:
    return UI_HTML


@app.middleware("http")
async def instrument_http_requests(
    request: Request,
    call_next: RequestResponseEndpoint,
) -> Response:
    started_at = perf_counter()
    response = await call_next(request)
    route = request.scope.get("route")
    route_path = getattr(route, "path", "unmatched")
    labels = {
        "method": request.method,
        "route": route_path,
    }
    HTTP_REQUESTS.labels(**labels, status=str(response.status_code)).inc()
    HTTP_REQUEST_DURATION.labels(**labels).observe(perf_counter() - started_at)
    return response


@app.get("/api/healthz")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/metrics", include_in_schema=False)
def get_metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/api/sensors")
def get_sensors() -> dict[str, object]:
    return {
        "sensors": SENSOR_CATALOG,
        "defaultCounts": DEFAULT_SENSOR_COUNTS,
        "modelNotice": "Product-informed event simulation; not connected to physical SimpliSafe devices.",
    }


@app.get("/api/scenarios")
def get_scenarios() -> dict[str, object]:
    return {"scenarios": SCENARIOS}


def _trace_event_count(run: dict[str, object]) -> int:
    status = run.get("status")
    if not isinstance(status, dict):
        return 0

    fleet_summary = status.get("fleetSummary")
    if isinstance(fleet_summary, dict):
        event_count = fleet_summary.get("eventCount")
        if (
            isinstance(event_count, int)
            and not isinstance(event_count, bool)
            and event_count >= 0
        ):
            return event_count

    trace = status.get("trace")
    if not isinstance(trace, dict):
        return 0

    events = trace.get("events")
    return len(events) if isinstance(events, list) else 0


@app.get("/api/runs")
def get_runs() -> dict[str, object]:
    response = custom_api.list_namespaced_custom_object(
        GROUP, VERSION, NAMESPACE, PLURAL, limit=100
    )
    runs = response.get("items", [])
    runs.sort(
        key=lambda run: run.get("metadata", {}).get("creationTimestamp", ""),
        reverse=True,
    )
    completed = [
        run for run in runs if run.get("status", {}).get("phase") == "Completed"
    ]
    return {
        "runs": runs,
        "stats": {
            "total": len(runs),
            "completed": len(completed),
            "passed": sum(
                run.get("status", {}).get("verdict") == "PASS"
                for run in completed
            ),
            "drift": sum(
                run.get("status", {}).get("verdict") == "DRIFT_DETECTED"
                for run in completed
            ),
            "sensorEvents": sum(_trace_event_count(run) for run in runs),
        },
    }


@app.post("/api/runs", status_code=201)
def post_run(request: RunRequest) -> dict[str, object]:
    slug = re.sub(r"[^a-z0-9-]+", "-", request.name.lower()).strip("-")
    run_name = f"{slug[:48].rstrip('-') or 'sensor-run'}-{uuid.uuid4().hex[:6]}"
    spec = request.model_dump(by_alias=True, exclude={"name"})
    spec["suiteName"] = SCENARIOS[request.scenario]["name"]
    body = {
        "apiVersion": f"{GROUP}/{VERSION}",
        "kind": "TestSuiteRun",
        "metadata": {
            "name": run_name,
            "namespace": NAMESPACE,
            "labels": {"app.kubernetes.io/managed-by": "tps-api"},
        },
        "spec": spec,
    }
    created = custom_api.create_namespaced_custom_object(
        GROUP, VERSION, NAMESPACE, PLURAL, body
    )
    RUNS_SUBMITTED.labels(scenario=request.scenario).inc()
    return created
