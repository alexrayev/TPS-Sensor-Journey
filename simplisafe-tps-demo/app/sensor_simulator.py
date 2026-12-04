from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

MAX_HOUSEHOLDS = 5000


SENSOR_CATALOG: list[dict[str, Any]] = [
    {
        "id": "entry",
        "name": "Entry Sensor",
        "category": "Intrusion",
        "publicBehavior": "A door/window contact changes to open when the magnet separates by more than 1.5 inches.",
        "notes": "Indoor use.",
        "batteryInfo": "CR-2032 3 V; up to 5 years depending on use.",
        "source": "https://simplisafe.com/entry-sensor",
    },
    {
        "id": "motion_gen1",
        "name": "Motion Sensor Gen 1",
        "category": "Intrusion",
        "publicBehavior": "PIR motion event profile for a legacy-generation sensor.",
        "notes": "The provided Sensors.jpg lists Gen 1 and Gen 2. Gen 1-specific performance is not inferred here.",
        "batteryInfo": "Not specified in the reviewed public Gen 2 product page.",
        "source": "https://simplisafe.com/motion-sensor",
    },
    {
        "id": "motion_gen2",
        "name": "Motion Sensor Gen 2",
        "category": "Intrusion",
        "publicBehavior": "The product page lists a 35 ft range, 90 degree field of view, and pet classification up to 60 lb.",
        "notes": "Standard/Pet sensitivity is configurable in the app; up to 4-year battery life is usage-dependent.",
        "batteryInfo": "Up to 4 years depending on use; battery chemistry not listed on the reviewed page.",
        "source": "https://simplisafe.com/motion-sensor",
    },
    {
        "id": "glassbreak",
        "name": "Glassbreak Sensor",
        "category": "Intrusion",
        "publicBehavior": "Acoustic glass-break event profile with a published range up to 20 ft for standard glass.",
        "notes": "Does not detect tempered, laminated, or shatterproof glass.",
        "batteryInfo": "CR123A 3 V; up to 3 years depending on use.",
        "source": "https://simplisafe.com/glassbreak-sensor",
    },
    {
        "id": "temperature",
        "name": "Temperature Sensor",
        "category": "Environmental",
        "publicBehavior": "Low-temperature alert profile uses the published 41 F default; an upper limit is configurable.",
        "notes": "The product page mentions hourly readings and battery life up to 5 years depending on use.",
        "batteryInfo": "CR-2032 3 V; up to 5 years depending on use.",
        "source": "https://simplisafe.com/temperature-sensor",
    },
    {
        "id": "water",
        "name": "Water Sensor",
        "category": "Environmental",
        "publicBehavior": "Water-contact event profile for indoor leak/flood scenarios.",
        "notes": "Indoor use.",
        "batteryInfo": "CR-2032 3 V; up to 5 years depending on use.",
        "source": "https://simplisafe.com/water-sensor",
    },
    {
        "id": "panic",
        "name": "Panic Button",
        "category": "Emergency",
        "publicBehavior": "Button press can be configured as an audible or silent alarm.",
        "notes": "Professional emergency dispatch depends on the monitoring service; this demo only models that branch.",
        "batteryInfo": "Lithium 2032 3 V; published life range 5-10 years.",
        "source": "https://simplisafe.com/panic-button",
    },
    {
        "id": "smoke_co",
        "name": "Smoke & Carbon Monoxide Detector",
        "category": "Life safety",
        "publicBehavior": "Separate smoke and CO hazard event profiles; product information describes nuisance-cooking discrimination.",
        "notes": "The product page describes an internal siren and linked Base Station/other sirens.",
        "batteryInfo": "Not specified in the reviewed product page.",
        "source": "https://simplisafe.com/smoke-and-carbon-monoxide-detector",
    },
    {
        "id": "extra_siren",
        "name": "Extra Siren",
        "category": "Actuator",
        "publicBehavior": "Optional audible output activated by an alarm scenario.",
        "notes": "This is modeled as an actuator, not a sensor. No sound-pressure or timing specification is assumed.",
        "batteryInfo": "Not modeled.",
        "source": None,
    },
]

DEFAULT_SENSOR_COUNTS = {
    sensor["id"]: 1 for sensor in SENSOR_CATALOG
}
DEFAULT_SENSOR_COUNTS["motion_gen1"] = 0
DEFAULT_SENSOR_COUNTS["entry"] = 2

SCENARIOS: dict[str, dict[str, Any]] = {
    "entry_alarm": {
        "name": "Entry contact opens",
        "required": ["entry"],
        "description": "Open a door/window contact and follow the alarm path.",
    },
    "motion_alarm": {
        "name": "Motion event",
        "required": ["motion_gen1", "motion_gen2"],
        "description": "Generate a person-in-room motion event.",
    },
    "motion_pet_filter": {
        "name": "Motion Gen 2 pet-mode check",
        "required": ["motion_gen2"],
        "description": "Check the modeled pet classification for a 45 lb pet.",
    },
    "glassbreak_standard": {
        "name": "Standard glass break",
        "required": ["glassbreak"],
        "description": "Generate a standard-glass event within the published range.",
    },
    "glassbreak_tempered": {
        "name": "Unsupported glass material",
        "required": ["glassbreak"],
        "description": "Verify no glass-break event is expected for tempered glass.",
    },
    "water_leak": {
        "name": "Water contact",
        "required": ["water"],
        "description": "Generate a water-contact hazard event.",
    },
    "temperature_low": {
        "name": "Low-temperature threshold",
        "required": ["temperature"],
        "description": "Compare a synthetic reading with the configured low-temperature threshold.",
    },
    "panic_button": {
        "name": "Panic button",
        "required": ["panic"],
        "description": "Press the panic button with audible or silent alarm behavior.",
    },
    "smoke_alarm": {
        "name": "Smoke alarm",
        "required": ["smoke_co"],
        "description": "Generate a dangerous-smoke event and linked audible outputs.",
    },
    "co_alarm": {
        "name": "Carbon monoxide alarm",
        "required": ["smoke_co"],
        "description": "Generate a carbon-monoxide hazard event.",
    },
    "cooking_nuisance": {
        "name": "Cooking-smoke nuisance check",
        "required": ["smoke_co"],
        "description": "Check the modeled nuisance-cooking classification without raising an alarm.",
    },
}

_KNOWN_SENSOR_IDS = {sensor["id"] for sensor in SENSOR_CATALOG}
_MOTION_SCENARIOS = {"motion_alarm", "motion_pet_filter"}


def validate_sensor_counts(scenario: str, counts: dict[str, Any]) -> None:
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown scenario: {scenario}")

    unknown = set(counts) - _KNOWN_SENSOR_IDS
    if unknown:
        raise ValueError(f"Unknown sensor type(s): {', '.join(sorted(unknown))}")

    for sensor_id, count in counts.items():
        if isinstance(count, bool) or not isinstance(count, int) or not 0 <= count <= 1000:
            raise ValueError(f"Sensor count for {sensor_id} must be an integer from 0 to 1000")

    required = SCENARIOS[scenario]["required"]
    if scenario in _MOTION_SCENARIOS:
        installed = counts.get("motion_gen1", 0) + counts.get("motion_gen2", 0)
        if installed < 1:
            raise ValueError("Motion scenarios require at least one motion sensor")
    elif not any(counts.get(sensor_id, 0) > 0 for sensor_id in required):
        raise ValueError(f"Scenario '{scenario}' requires one of: {', '.join(required)}")


def _sensor_for_scenario(scenario: str, counts: dict[str, int]) -> str:
    if scenario == "motion_pet_filter":
        return "motion_gen2"
    if scenario == "motion_alarm":
        return "motion_gen2" if counts.get("motion_gen2", 0) else "motion_gen1"
    return SCENARIOS[scenario]["required"][0]


def simulate_run(
    run_name: str,
    spec: dict[str, Any],
    household_id: str = "household-001",
) -> dict[str, Any]:
    scenario = spec.get("scenario", "")
    counts = spec.get("sensorCounts", {})
    validate_sensor_counts(scenario, counts)

    sensor_id = _sensor_for_scenario(scenario, counts)
    sensor = next(item for item in SENSOR_CATALOG if item["id"] == sensor_id)
    sensor_device_id = f"{household_id}-{sensor_id}-01"
    now = datetime.now(timezone.utc)
    elapsed_ms = 0
    events: list[dict[str, Any]] = []

    def emit(event_type: str, source: str, data: dict[str, Any] | None = None) -> None:
        nonlocal elapsed_ms
        events.append(
            {
                "sequence": len(events) + 1,
                "type": event_type,
                "source": source,
                "deviceId": sensor_device_id if source == "sensor" else None,
                "occurredAt": (now + timedelta(milliseconds=elapsed_ms)).isoformat(),
                "elapsedMs": elapsed_ms,
                "data": data or {},
            }
        )

    scenario_data: dict[str, Any]
    alarm_expected = True
    if scenario == "entry_alarm":
        scenario_data = {
            "contactState": "open",
            "magnetGapInches": 1.6,
            "publishedOpenThresholdInches": 1.5,
        }
        source_event = "entry.contact_opened"
    elif scenario == "motion_alarm":
        scenario_data = {"occupantClass": "person", "generation": sensor_id}
        source_event = "motion.detected"
    elif scenario == "motion_pet_filter":
        scenario_data = {
            "occupantClass": "pet",
            "petWeightLbs": 45,
            "publishedPetClassificationLimitLbs": 60,
            "sensitivityMode": "pet",
        }
        source_event = "motion.pet_classified"
        alarm_expected = False
    elif scenario in {"glassbreak_standard", "glassbreak_tempered"}:
        glass_type = "standard" if scenario == "glassbreak_standard" else "tempered"
        supported = glass_type == "standard"
        scenario_data = {
            "glassType": glass_type,
            "distanceFt": 10,
            "publishedMaximumRangeFt": 20,
            "detectionExpected": supported,
        }
        source_event = "glassbreak.detected" if supported else "glassbreak.not_detected_expected"
        alarm_expected = supported
    elif scenario == "water_leak":
        scenario_data = {"waterContact": True}
        source_event = "water.contact_detected"
    elif scenario == "temperature_low":
        threshold = float(spec.get("temperatureThresholdF", 41))
        observed = min(39.0, threshold - 0.1)
        scenario_data = {
            "observedTemperatureF": observed,
            "lowThresholdF": threshold,
            "belowThreshold": observed < threshold,
        }
        source_event = "temperature.low_threshold_crossed"
    elif scenario == "panic_button":
        alarm_style = spec.get("panicAlarmStyle", "audible")
        scenario_data = {"buttonPressed": True, "alarmStyle": alarm_style}
        source_event = "panic.button_pressed"
    elif scenario == "smoke_alarm":
        scenario_data = {"hazard": "smoke", "classification": "dangerous_smoke"}
        source_event = "smoke_co.smoke_alarm"
    elif scenario == "co_alarm":
        scenario_data = {"hazard": "carbon_monoxide", "classification": "hazard"}
        source_event = "smoke_co.co_alarm"
    else:
        scenario_data = {"observation": "cooking_smoke", "classification": "nuisance"}
        source_event = "smoke_co.nuisance_filtered"
        alarm_expected = False

    emit(source_event, "sensor", scenario_data)
    elapsed_ms += 85
    emit("base_station.event_received", "base_station", {"sensorEvent": source_event})

    chaos_profile = spec.get("chaosProfile", "none")
    network_path = "wifi"
    if chaos_profile == "wifi_blackhole_lte_failover":
        elapsed_ms += 120
        emit("network.primary_path_lost", "base_station", {"path": "wifi"})
        elapsed_ms += 180
        network_path = "lte_backup"
        emit("network.backup_path_selected", "base_station", {"path": network_path})

    actual_alarm = alarm_expected
    if scenario == "temperature_low":
        actual_alarm = scenario_data["belowThreshold"]
    if scenario == "panic_button":
        actual_alarm = True

    elapsed_ms += 90
    emit(
        "alarm.triggered" if actual_alarm else "alarm.suppressed",
        "base_station",
        {"expectedByScenario": alarm_expected, "alarmStyle": spec.get("panicAlarmStyle", "audible")},
    )

    audible = actual_alarm and not (
        scenario == "panic_button" and spec.get("panicAlarmStyle") == "silent"
    )
    if audible:
        elapsed_ms += 40
        emit("siren.base_station_activated", "base_station", {"audible": True})
        if counts.get("extra_siren", 0) > 0:
            elapsed_ms += 15
            emit("siren.extra_siren_activated", "actuator", {"count": counts["extra_siren"]})

    external_delivery_expected = actual_alarm
    cloud_delivered = chaos_profile != "cellular_outage"
    elapsed_ms += 210
    if cloud_delivered:
        emit("cloud.event_ingested", "cloud", {"networkPath": network_path})
    else:
        emit("cloud.delivery_unavailable", "cloud", {"networkPath": "unavailable"})

    monitoring_dispatched = bool(
        cloud_delivered and actual_alarm and spec.get("professionalMonitoring", False)
    )
    if monitoring_dispatched:
        elapsed_ms += 170
        emit("monitoring.dispatch_created", "monitoring", {"planEnabled": True})

    mobile_notified = bool(cloud_delivered and actual_alarm)
    if mobile_notified:
        elapsed_ms += 120
        emit("mobile.notification_sent", "mobile", {"notificationType": "alarm"})

    elapsed_ms += 10
    emit("run.completed", "tps", {"runName": run_name})

    verdict = "DRIFT_DETECTED" if external_delivery_expected and not cloud_delivered else "PASS"
    if verdict == "PASS":
        summary = (
            f"{SCENARIOS[scenario]['name']} matched the configured sensor model; "
            f"the event path used {network_path}."
        )
    else:
        summary = "The local alarm was raised, but the simulated WAN paths did not deliver the event to cloud services."

    sensor_count = sum(
        counts.get(sensor["id"], 0)
        for sensor in SENSOR_CATALOG
        if sensor["category"] != "Actuator"
    )
    return {
        "phase": "Completed",
        "verdict": verdict,
        "scenario": scenario,
        "scenarioName": SCENARIOS[scenario]["name"],
        "summary": summary,
        "sensorType": sensor_id,
        "sensorName": sensor["name"],
        "sensorInventory": counts,
        "sensorCount": sensor_count,
        "households": spec.get("households", 1),
        "alarmRaised": actual_alarm,
        "sirenAudible": audible,
        "cloudDelivered": cloud_delivered,
        "monitoringDispatched": monitoring_dispatched,
        "mobileNotified": mobile_notified,
        "networkPath": network_path if cloud_delivered else "unavailable",
        "syntheticTiming": True,
        "trace": {
            "schema": "tps.sensor-journey.v1",
            "runId": run_name,
            "householdId": household_id,
            "events": events,
            "note": (
                "Elapsed times are synthetic ordering aids, not measured product or "
                "HIL timings. This trace represents the first household; fleetSummary "
                "contains aggregate results for all requested households."
            ),
        },
        "completedAt": datetime.now(timezone.utc).isoformat(),
    }


def simulate_fleet(run_name: str, spec: dict[str, Any]) -> dict[str, Any]:
    households = spec.get("households", 1)
    if (
        isinstance(households, bool)
        or not isinstance(households, int)
        or not 1 <= households <= MAX_HOUSEHOLDS
    ):
        raise ValueError(
            f"Households must be an integer from 1 to {MAX_HOUSEHOLDS}"
        )

    sample: dict[str, Any] | None = None
    event_counts: Counter[str] = Counter()
    alarm_count = 0
    cloud_delivery_count = 0
    monitoring_dispatch_count = 0
    mobile_notification_count = 0

    for index in range(1, households + 1):
        household_id = f"household-{index:05d}"
        result = simulate_run(run_name, spec, household_id)
        if sample is None:
            sample = result

        event_counts.update(event["type"] for event in result["trace"]["events"])
        alarm_count += result["alarmRaised"]
        cloud_delivery_count += result["cloudDelivered"]
        monitoring_dispatch_count += result["monitoringDispatched"]
        mobile_notification_count += result["mobileNotified"]

    if sample is None:
        raise RuntimeError("Fleet simulation produced no household results")

    sample["completedAt"] = datetime.now(timezone.utc).isoformat()
    sample["fleetSummary"] = {
        "requestedHouseholds": households,
        "processedHouseholds": households,
        "totalSensors": sample["sensorCount"] * households,
        "totalDevices": sum(spec["sensorCounts"].values()) * households,
        "eventCount": sum(event_counts.values()),
        "eventTypeCounts": dict(sorted(event_counts.items())),
        "alarmHouseholds": alarm_count,
        "cloudDeliveredHouseholds": cloud_delivery_count,
        "monitoringDispatchedHouseholds": monitoring_dispatch_count,
        "mobileNotifiedHouseholds": mobile_notification_count,
    }
    return sample
