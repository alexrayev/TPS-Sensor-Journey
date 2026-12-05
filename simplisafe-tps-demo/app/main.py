from __future__ import annotations

import re
import uuid
from pathlib import Path
from time import perf_counter, time as current_time
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, Response
from kubernetes import client, config
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.middleware.base import RequestResponseEndpoint

from metrics import (
    HTTP_REQUEST_DURATION,
    HTTP_REQUESTS,
    LIVE_SENSOR_DEVICES_PER_HOUSEHOLD,
    LIVE_SENSOR_LAST_REQUEST,
    LIVE_SENSOR_SAMPLE_TIMESTAMP,
    LIVE_SENSOR_STATE,
    LIVE_SENSOR_TEMPERATURE_F,
    LIVE_TELEMETRY_READINGS,
    RUNS_SUBMITTED,
)
from sensor_simulator import (
    DEFAULT_SENSOR_COUNTS,
    LIVE_SAMPLE_INTERVAL_SECONDS,
    LIVE_SENSOR_STATES,
    MAX_HOUSEHOLDS,
    SCENARIOS,
    SENSOR_CATALOG,
    default_sensor_parameters,
    simulate_live_reading,
    validate_sensor_parameters,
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
    household_name: str = Field(
        default="Demo Household",
        alias="householdName",
        min_length=1,
        max_length=60,
    )
    firmware_version: str = Field(alias="firmwareVersion", min_length=1, max_length=60)
    scenario: str
    households: int = Field(default=1, ge=1, le=MAX_HOUSEHOLDS)
    sensor_counts: dict[str, int] = Field(
        default_factory=lambda: dict(DEFAULT_SENSOR_COUNTS),
        alias="sensorCounts",
    )
    professional_monitoring: bool = Field(default=True, alias="professionalMonitoring")
    sensor_rooms: dict[str, str] = Field(default_factory=dict, alias="sensorRooms")
    entry_alert_mode: Literal["alarm", "secret_alert"] = Field(
        default="alarm",
        alias="entryAlertMode",
    )
    motion_sensitivity_mode: Literal["standard", "pet"] = Field(
        default="pet",
        alias="motionSensitivityMode",
    )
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
    temperature_upper_threshold_f: float = Field(
        default=90,
        allow_inf_nan=False,
        alias="temperatureUpperThresholdF",
    )
    sensor_parameters: dict[str, dict[str, object]] = Field(
        default_factory=dict,
        alias="sensorParameters",
    )

    @model_validator(mode="after")
    def validate_inventory(self) -> RunRequest:
        validate_sensor_counts(self.scenario, self.sensor_counts)
        if self.temperature_threshold_f >= self.temperature_upper_threshold_f:
            raise ValueError(
                "The low temperature threshold must be below the upper threshold"
            )
        known_sensors = {sensor["id"] for sensor in SENSOR_CATALOG}
        unknown_rooms = set(self.sensor_rooms) - known_sensors
        if unknown_rooms:
            raise ValueError(
                f"Unknown sensor room key(s): {', '.join(sorted(unknown_rooms))}"
            )
        if any(len(room) > 60 for room in self.sensor_rooms.values()):
            raise ValueError("Sensor room labels must be 60 characters or fewer")
        for sensor_id, parameters in self.sensor_parameters.items():
            validate_sensor_parameters(sensor_id, parameters)
        return self


class LiveReadingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    household_name: str = Field(
        alias="householdName",
        min_length=1,
        max_length=60,
    )
    household_count: int = Field(alias="householdCount", ge=1, le=MAX_HOUSEHOLDS)
    household_index: int = Field(alias="householdIndex", ge=1, le=MAX_HOUSEHOLDS)
    sensor_id: str = Field(alias="sensorId", min_length=1)
    device_count: int = Field(alias="deviceCount", ge=1, le=1000)
    device_index: int = Field(alias="deviceIndex", ge=1, le=1000)
    sensor_room: str = Field(default="", alias="sensorRoom", max_length=60)
    entry_alert_mode: Literal["alarm", "secret_alert"] = Field(
        default="alarm",
        alias="entryAlertMode",
    )
    motion_sensitivity_mode: Literal["standard", "pet"] = Field(
        default="pet",
        alias="motionSensitivityMode",
    )
    panic_alarm_style: Literal["audible", "silent"] = Field(
        default="audible",
        alias="panicAlarmStyle",
    )
    temperature_upper_threshold_f: float = Field(
        default=90,
        allow_inf_nan=False,
        alias="temperatureUpperThresholdF",
    )
    sensor_parameters: dict[str, object] = Field(
        default_factory=dict,
        alias="sensorParameters",
    )

    @model_validator(mode="after")
    def validate_selection(self) -> LiveReadingRequest:
        if self.household_index > self.household_count:
            raise ValueError(
                f"Household index must be between 1 and {self.household_count}"
            )
        if self.sensor_id not in {sensor["id"] for sensor in SENSOR_CATALOG}:
            raise ValueError(f"Unknown sensor: {self.sensor_id}")
        validate_sensor_parameters(self.sensor_id, self.sensor_parameters)
        if self.device_index > self.device_count:
            raise ValueError(
                f"Device index must be between 1 and {self.device_count}"
            )
        if (
            self.sensor_id == "temperature"
            and self.temperature_upper_threshold_f <= 41
        ):
            raise ValueError(
                "Temperature upper limit must be above the published 41 F lower threshold"
            )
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
        "defaultSensorParameters": default_sensor_parameters(),
        "modelNotice": (
            "Published hardware profiles with synthetic live readings; not connected "
            "to physical SimpliSafe devices."
        ),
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


@app.post("/api/live/reading")
def post_live_reading(request: LiveReadingRequest) -> dict[str, object]:
    reading = simulate_live_reading(
        household_name=request.household_name,
        household_count=request.household_count,
        household_index=request.household_index,
        sensor_id=request.sensor_id,
        device_count=request.device_count,
        device_index=request.device_index,
        sensor_room=request.sensor_room,
        settings={
            "entryAlertMode": request.entry_alert_mode,
            "motionSensitivityMode": request.motion_sensitivity_mode,
            "panicAlarmStyle": request.panic_alarm_style,
            "temperatureUpperThresholdF": request.temperature_upper_threshold_f,
        },
        parameters=request.sensor_parameters,
    )
    LIVE_TELEMETRY_READINGS.labels(sensor=request.sensor_id).inc()
    for state in LIVE_SENSOR_STATES[request.sensor_id]:
        LIVE_SENSOR_STATE.labels(sensor=request.sensor_id, state=state).set(
            float(state == reading["state"])
        )
    LIVE_SENSOR_DEVICES_PER_HOUSEHOLD.labels(sensor=request.sensor_id).set(
        request.device_count
    )
    LIVE_SENSOR_SAMPLE_TIMESTAMP.labels(sensor=request.sensor_id).set(
        int(reading["sampleId"]) * LIVE_SAMPLE_INTERVAL_SECONDS
    )
    LIVE_SENSOR_LAST_REQUEST.labels(sensor=request.sensor_id).set(current_time())
    temperature_f = reading["reading"].get("temperatureF")
    if temperature_f is not None:
        LIVE_SENSOR_TEMPERATURE_F.labels(sensor=request.sensor_id).set(temperature_f)
    return reading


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
