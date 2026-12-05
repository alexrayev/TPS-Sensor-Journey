from __future__ import annotations

import hashlib
import math
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

MAX_HOUSEHOLDS = 5000
LIVE_SAMPLE_INTERVAL_SECONDS = 10

LIVE_SENSOR_STATES: dict[str, tuple[str, ...]] = {
    "entry": ("closed", "open"),
    "motion_gen1": ("clear", "motion_detected"),
    "motion_gen2": ("clear", "motion_detected", "pet_filtered"),
    "glassbreak": ("normal", "glassbreak_detected"),
    "temperature": ("normal", "low_temperature", "high_temperature"),
    "water": ("dry", "water_detected"),
    "panic": ("idle", "button_pressed"),
    "smoke_co": ("normal", "smoke_detected", "co_detected", "cooking_smoke_filtered"),
    "extra_siren": ("idle", "active"),
}


SENSOR_CATALOG: list[dict[str, Any]] = [
    {
        "id": "entry",
        "dashboardUid": "tps-sensor-entry",
        "name": "Entry Sensor",
        "category": "Intrusion",
        "publicBehavior": "A door/window contact changes to open when the magnet separates by more than 1.5 inches.",
        "notes": "Indoor use.",
        "batteryInfo": "CR-2032 3 V; up to 5 years depending on use.",
        "hardwareParameters": [
            {"label": "Open trigger", "value": "Magnet separation greater than 1.5", "unit": "in"},
            {"label": "Dimensions", "value": "1.25 x 1.5 x 0.62", "unit": "in"},
            {"label": "Battery", "value": "1 CR-2032 Lithium", "unit": "3 V"},
            {"label": "Battery life", "value": "Up to 5 years, depending on usage", "unit": ""},
            {"label": "Environment", "value": "Indoor use only", "unit": ""},
        ],
        "simulationParameters": [
            {
                "key": "contactStimulus",
                "label": "Contact stimulus",
                "kind": "select",
                "default": "auto",
                "options": [
                    {"value": "auto", "label": "Automatic synthetic contact"},
                    {"value": "closed", "label": "Closed"},
                    {"value": "open", "label": "Open"},
                ],
                "description": "Open is reported only when the simulated magnet gap exceeds the published 1.5 in trigger.",
            },
        ],
        "source": "https://simplisafe.com/entry-sensor",
    },
    {
        "id": "motion_gen1",
        "dashboardUid": "tps-sensor-motion-gen1",
        "name": "Motion Sensor Gen 1",
        "category": "Intrusion",
        "publicBehavior": "Motion status is modeled, but Gen 1-specific technical behavior is not publicly verified here.",
        "notes": "The supplied sensor image lists Gen 1. Do not infer Gen 2 specifications for this generation.",
        "batteryInfo": None,
        "hardwareParameters": [],
        "simulationParameters": [
            {
                "key": "motionStimulus",
                "label": "Motion stimulus",
                "kind": "select",
                "default": "auto",
                "options": [
                    {"value": "auto", "label": "Automatic synthetic motion"},
                    {"value": "none", "label": "No motion"},
                    {"value": "person", "label": "Person detected"},
                ],
                "description": "Gen 1-specific range and classification details are not verified; Gen 2 facts are not applied.",
            },
        ],
        "source": None,
    },
    {
        "id": "motion_gen2",
        "dashboardUid": "tps-sensor-motion-gen2",
        "name": "Motion Sensor Gen 2",
        "category": "Intrusion",
        "publicBehavior": "The product page lists a 35 ft range, 90 degree field of view, and pet classification up to 60 lb.",
        "notes": "Standard/Pet sensitivity is configurable in the app; up to 4-year battery life is usage-dependent.",
        "batteryInfo": "Up to 4 years depending on use; battery chemistry not listed on the reviewed page.",
        "hardwareParameters": [
            {"label": "Detection range", "value": "Up to 35", "unit": "ft"},
            {"label": "Field of view", "value": "90", "unit": "degrees"},
            {"label": "Pet classification", "value": "Up to 60", "unit": "lb"},
            {"label": "Recommended mounting height", "value": "6", "unit": "ft"},
            {"label": "Sensitivity modes", "value": "Standard; Pet", "unit": ""},
            {"label": "Battery life", "value": "Up to 4 years, depending on usage", "unit": ""},
        ],
        "simulationParameters": [
            {
                "key": "motionStimulus",
                "label": "Motion stimulus",
                "kind": "select",
                "default": "auto",
                "options": [
                    {"value": "auto", "label": "Automatic synthetic motion"},
                    {"value": "none", "label": "No motion"},
                    {"value": "person", "label": "Person"},
                    {"value": "pet", "label": "Pet"},
                ],
                "description": "Pet filtering uses the published classification limit and the selected Standard/Pet mode.",
            },
            {
                "key": "motionDistanceFt",
                "label": "Simulated motion distance (ft)",
                "kind": "number",
                "default": 10,
                "min": 0,
                "step": 1,
                "description": "Compared with the published 35 ft maximum detection range.",
            },
            {
                "key": "petWeightLbs",
                "label": "Simulated pet weight (lb)",
                "kind": "number",
                "default": 45,
                "min": 0,
                "step": 1,
                "description": "Compared with the published up-to-60 lb pet classification.",
            },
        ],
        "source": "https://simplisafe.com/motion-sensor",
    },
    {
        "id": "glassbreak",
        "dashboardUid": "tps-sensor-glassbreak",
        "name": "Glassbreak Sensor",
        "category": "Intrusion",
        "publicBehavior": "Acoustic glass-break event profile with a published range up to 20 ft for standard glass.",
        "notes": "Does not detect tempered, laminated, or shatterproof glass.",
        "batteryInfo": "CR123A 3 V; up to 3 years depending on use.",
        "hardwareParameters": [
            {"label": "Detection range", "value": "Up to 20", "unit": "ft"},
            {"label": "Supported glass", "value": "Standard glass"},
            {"label": "Unsupported glass", "value": "Tempered, laminated, shatterproof"},
            {"label": "Dimensions", "value": "2.5 x 2.5 x 1.25", "unit": "in"},
            {"label": "Battery", "value": "1 CR123A Lithium", "unit": "3 V"},
            {"label": "Battery life", "value": "Up to 3 years, depending on usage", "unit": ""},
        ],
        "simulationParameters": [
            {
                "key": "glassType",
                "label": "Simulated glass type",
                "kind": "select",
                "default": "standard",
                "options": [
                    {"value": "standard", "label": "Standard"},
                    {"value": "tempered", "label": "Tempered"},
                    {"value": "laminated", "label": "Laminated"},
                    {"value": "shatterproof", "label": "Shatterproof"},
                ],
                "description": "Only standard glass is included in the documented detection profile.",
            },
            {
                "key": "glassDistanceFt",
                "label": "Simulated glass distance (ft)",
                "kind": "number",
                "default": 10,
                "min": 0,
                "step": 1,
                "description": "Compared with the published up-to-20 ft range for standard glass.",
            },
            {
                "key": "glassStimulus",
                "label": "Glass-break stimulus",
                "kind": "select",
                "default": "auto",
                "options": [
                    {"value": "auto", "label": "Automatic synthetic event"},
                    {"value": "none", "label": "No break"},
                    {"value": "break", "label": "Break event"},
                ],
                "description": "A break is detected only for standard glass within the documented range.",
            },
        ],
        "source": "https://simplisafe.com/glassbreak-sensor",
    },
    {
        "id": "temperature",
        "dashboardUid": "tps-sensor-temperature",
        "name": "Temperature Sensor",
        "category": "Environmental",
        "publicBehavior": "The product page describes an alarm below 41 F and a configurable upper temperature limit.",
        "notes": "The sensor provides hourly readings. The manufacturer does not publish an upper-limit default.",
        "batteryInfo": "CR-2032 3 V; up to 5 years depending on use.",
        "hardwareParameters": [
            {"label": "Published lower alarm threshold", "value": "Below 41", "unit": "°F"},
            {"label": "Upper temperature limit", "value": "User configurable; no default published", "unit": ""},
            {"label": "Reading access", "value": "Hourly readings", "unit": ""},
            {"label": "Dimensions", "value": "1.5 x 2.25 x 0.62", "unit": "in"},
            {"label": "Battery", "value": "1 CR-2032 Lithium", "unit": "3 V"},
            {"label": "Battery life", "value": "Up to 5 years, depending on usage", "unit": ""},
        ],
        "simulationParameters": [
            {
                "key": "temperatureBaselineF",
                "label": "Synthetic ambient baseline (°F)",
                "kind": "number",
                "default": 72,
                "step": "any",
                "description": "The generated reading varies around this baseline; this is a simulation input, not a device measurement.",
            },
        ],
        "source": "https://simplisafe.com/temperature-sensor",
    },
    {
        "id": "water",
        "dashboardUid": "tps-sensor-water",
        "name": "Water Sensor",
        "category": "Environmental",
        "publicBehavior": "Water-contact event profile for indoor leak/flood scenarios.",
        "notes": "Indoor use; water-resistant housing.",
        "batteryInfo": "CR-2032 3 V; up to 5 years depending on use.",
        "hardwareParameters": [
            {"label": "Detection", "value": "Water contact"},
            {"label": "Environment", "value": "Indoor use only"},
            {"label": "Dimensions", "value": "2 x 1 x 2", "unit": "in"},
            {"label": "Battery", "value": "1 CR-2032 Lithium", "unit": "3 V"},
            {"label": "Battery life", "value": "Up to 5 years, depending on usage", "unit": ""},
        ],
        "simulationParameters": [
            {
                "key": "waterStimulus",
                "label": "Water-contact stimulus",
                "kind": "select",
                "default": "auto",
                "options": [
                    {"value": "auto", "label": "Automatic synthetic contact"},
                    {"value": "dry", "label": "Dry"},
                    {"value": "wet", "label": "Water contact"},
                ],
                "description": "Models contact/no-contact only; no probe physics or leak rate is claimed.",
            },
        ],
        "source": "https://simplisafe.com/water-sensor",
    },
    {
        "id": "panic",
        "dashboardUid": "tps-sensor-panic",
        "name": "Panic Button",
        "category": "Emergency",
        "publicBehavior": "Button press can be configured as an audible or silent alarm.",
        "notes": "Professional emergency dispatch depends on the monitoring service; this demo only models that branch.",
        "batteryInfo": "Lithium 2032 3 V; published life range 5-10 years.",
        "hardwareParameters": [
            {"label": "Alarm outputs", "value": "Audible or silent"},
            {"label": "Dimensions", "value": "1.5 x 2.25 x 0.62", "unit": "in"},
            {"label": "Battery", "value": "1 Lithium 2032", "unit": "3 V"},
            {"label": "Battery life", "value": "5-10 years", "unit": ""},
            {"label": "Emergency response", "value": "Requires professional monitoring"},
        ],
        "simulationParameters": [
            {
                "key": "buttonStimulus",
                "label": "Button stimulus",
                "kind": "select",
                "default": "auto",
                "options": [
                    {"value": "auto", "label": "Automatic synthetic button state"},
                    {"value": "released", "label": "Released"},
                    {"value": "pressed", "label": "Pressed"},
                ],
                "description": "The selected alarm style is applied separately to a press event.",
            },
        ],
        "source": "https://simplisafe.com/panic-button",
    },
    {
        "id": "smoke_co",
        "dashboardUid": "tps-sensor-smoke-co",
        "name": "Smoke & Carbon Monoxide Detector",
        "category": "Life safety",
        "publicBehavior": "Separate smoke and CO hazard event profiles; product information describes nuisance-cooking discrimination.",
        "notes": "Manufacturer describes dangerous-level detection and automatic daily system check-ins; numeric smoke/CO thresholds are not published.",
        "batteryInfo": "Not specified in the reviewed product page.",
        "hardwareParameters": [
            {"label": "Detection", "value": "Smoke and carbon monoxide"},
            {"label": "Nuisance discrimination", "value": "Distinguishes dangerous smoke from burning food"},
            {"label": "Internal siren", "value": "85", "unit": "dB"},
            {"label": "System check-in", "value": "Automatic daily"},
            {"label": "Standards", "value": "UL 217 (smoke); UL 2034 (CO)"},
        ],
        "simulationParameters": [
            {
                "key": "hazardStimulus",
                "label": "Hazard stimulus",
                "kind": "select",
                "default": "auto",
                "options": [
                    {"value": "auto", "label": "Automatic synthetic hazard"},
                    {"value": "normal", "label": "Normal"},
                    {"value": "smoke", "label": "Smoke"},
                    {"value": "carbon_monoxide", "label": "Carbon monoxide"},
                    {"value": "cooking", "label": "Cooking-smoke nuisance"},
                ],
                "description": "No unpublished concentration threshold is modeled.",
            },
        ],
        "source": "https://simplisafe.com/smoke-and-carbon-monoxide-detector",
    },
    {
        "id": "extra_siren",
        "dashboardUid": "tps-sensor-extra-siren",
        "name": "Extra Siren",
        "category": "Actuator",
        "publicBehavior": "Optional audible output activated by an alarm scenario.",
        "notes": "This is modeled as an actuator, not a sensor. No verified product specifications are available here.",
        "batteryInfo": None,
        "hardwareParameters": [],
        "simulationParameters": [
            {
                "key": "sirenStimulus",
                "label": "Siren stimulus",
                "kind": "select",
                "default": "auto",
                "options": [
                    {"value": "auto", "label": "Follow synthetic alarm state"},
                    {"value": "idle", "label": "Idle"},
                    {"value": "active", "label": "Active"},
                ],
                "description": "Extra Siren is an actuator; no unverified output rating or timing is modeled.",
            },
        ],
        "source": None,
    },
]

DEFAULT_SENSOR_COUNTS = {
    sensor["id"]: 1 for sensor in SENSOR_CATALOG
}
DEFAULT_SENSOR_COUNTS["motion_gen1"] = 0
DEFAULT_SENSOR_COUNTS["entry"] = 2


def default_sensor_parameters() -> dict[str, dict[str, Any]]:
    return {
        sensor["id"]: {
            parameter["key"]: parameter["default"]
            for parameter in sensor.get("simulationParameters", [])
        }
        for sensor in SENSOR_CATALOG
    }


def validate_sensor_parameters(sensor_id: str, parameters: dict[str, Any]) -> None:
    sensor = next((item for item in SENSOR_CATALOG if item["id"] == sensor_id), None)
    if sensor is None:
        raise ValueError(f"Unknown sensor: {sensor_id}")
    if not isinstance(parameters, dict):
        raise ValueError(f"Parameters for {sensor_id} must be an object")

    definitions = {
        parameter["key"]: parameter
        for parameter in sensor.get("simulationParameters", [])
    }
    unknown = set(parameters) - definitions.keys()
    if unknown:
        raise ValueError(
            f"Unknown {sensor_id} parameter(s): {', '.join(sorted(unknown))}"
        )

    for key, value in parameters.items():
        definition = definitions[key]
        if definition["kind"] == "number":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{key} must be a finite number")
            try:
                finite = math.isfinite(float(value))
            except OverflowError:
                finite = False
            if not finite:
                raise ValueError(f"{key} must be a finite number")
            if "min" in definition and value < definition["min"]:
                raise ValueError(f"{key} must be at least {definition['min']}")
            if "max" in definition and value > definition["max"]:
                raise ValueError(f"{key} must be at most {definition['max']}")
        else:
            choices = {
                option["value"] for option in definition.get("options", [])
            }
            if not isinstance(value, str) or value not in choices:
                raise ValueError(f"Invalid value for {key}")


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
    "temperature_high": {
        "name": "High-temperature threshold",
        "required": ["temperature"],
        "description": "Compare a synthetic reading with the configured upper temperature threshold.",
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


def _live_phase(
    sample_bucket: int,
    household_index: int,
    sensor_id: str,
    device_index: int,
    period: int,
) -> int:
    key = f"{household_index}:{sensor_id}:{device_index}".encode()
    offset = int.from_bytes(hashlib.sha256(key).digest()[:4], "big")
    return (sample_bucket + offset) % period


def simulate_live_reading(
    *,
    household_name: str,
    household_count: int,
    household_index: int,
    sensor_id: str,
    device_count: int,
    device_index: int,
    sensor_room: str,
    settings: dict[str, Any],
    parameters: dict[str, Any] | None = None,
    sample_time: datetime | None = None,
) -> dict[str, Any]:
    sensor = next((item for item in SENSOR_CATALOG if item["id"] == sensor_id), None)
    if sensor is None:
        raise ValueError(f"Unknown sensor: {sensor_id}")

    sensor_parameters = {
        **default_sensor_parameters()[sensor_id],
        **(parameters or {}),
    }
    validate_sensor_parameters(sensor_id, sensor_parameters)
    sample_time = sample_time or datetime.now(timezone.utc)
    sample_bucket = int(sample_time.timestamp()) // LIVE_SAMPLE_INTERVAL_SECONDS
    observed_at = datetime.fromtimestamp(
        sample_bucket * LIVE_SAMPLE_INTERVAL_SECONDS,
        tz=timezone.utc,
    )
    def phase(period: int) -> int:
        return _live_phase(
            sample_bucket,
            household_index,
            sensor_id,
            device_index,
            period,
        )

    state: str
    reading: dict[str, Any]
    if sensor_id == "entry":
        stimulus = sensor_parameters["contactStimulus"]
        magnet_gap_inches = (
            1.6
            if stimulus == "open" or (stimulus == "auto" and phase(180) < 3)
            else 0.5
        )
        is_open = magnet_gap_inches > 1.5
        state = "open" if is_open else "closed"
        reading = {
            "contactState": state,
            "magnetGapInches": magnet_gap_inches,
            "publishedOpenThresholdInches": 1.5,
            "secretAlertEnabled": settings.get("entryAlertMode") == "secret_alert",
        }
    elif sensor_id == "motion_gen1":
        stimulus = sensor_parameters["motionStimulus"]
        detected = stimulus == "person" or (
            stimulus == "auto" and phase(120) < 4
        )
        state = "motion_detected" if detected else "clear"
        reading = {
            "motionDetected": detected,
            "classification": "person" if detected else None,
            "generationSpecificRange": "not verified for Gen 1",
        }
    elif sensor_id == "motion_gen2":
        motion_phase = phase(120)
        stimulus = sensor_parameters["motionStimulus"]
        classification = (
            "pet"
            if stimulus == "pet" or (stimulus == "auto" and motion_phase in (1, 2))
            else "person"
            if stimulus == "person" or (stimulus == "auto" and motion_phase < 4)
            else None
        )
        within_range = sensor_parameters["motionDistanceFt"] <= 35
        detected = classification is not None and within_range
        pet_filtered = (
            detected
            and classification == "pet"
            and sensor_parameters["petWeightLbs"] <= 60
            and settings.get("motionSensitivityMode") == "pet"
        )
        state = (
            "clear"
            if not detected
            else "pet_filtered"
            if pet_filtered
            else "motion_detected"
        )
        reading = {
            "motionDetected": detected,
            "classification": classification,
            "distanceFt": sensor_parameters["motionDistanceFt"],
            "publishedMaximumRangeFt": 35,
            "petWeightLbs": sensor_parameters["petWeightLbs"],
            "publishedPetClassificationLimitLbs": 60,
            "sensitivityMode": settings.get("motionSensitivityMode", "pet"),
        }
    elif sensor_id == "glassbreak":
        stimulus = sensor_parameters["glassStimulus"]
        requested_break = stimulus == "break" or (
            stimulus == "auto" and phase(360) < 2
        )
        glass_type = sensor_parameters["glassType"]
        distance_ft = sensor_parameters["glassDistanceFt"]
        detected = (
            requested_break
            and glass_type == "standard"
            and distance_ft <= 20
        )
        state = "glassbreak_detected" if detected else "normal"
        reading = {
            "glassbreakDetected": detected,
            "glassType": glass_type,
            "distanceFt": distance_ft,
            "publishedMaximumRangeFt": 20,
        }
    elif sensor_id == "temperature":
        temperature_phase = phase(360)
        temperature_f = round(
            sensor_parameters["temperatureBaselineF"]
            + 4 * math.sin(2 * math.pi * temperature_phase / 360),
            1,
        )
        upper_limit_f = float(settings.get("temperatureUpperThresholdF", 90))
        if temperature_f < 41:
            state = "low_temperature"
        elif temperature_f > upper_limit_f:
            state = "high_temperature"
        else:
            state = "normal"
        reading = {
            "temperatureF": temperature_f,
            "publishedLowerAlarmThresholdF": 41,
            "configuredUpperAlarmThresholdF": upper_limit_f,
        }
    elif sensor_id == "water":
        stimulus = sensor_parameters["waterStimulus"]
        detected = stimulus == "wet" or (
            stimulus == "auto" and phase(600) < 2
        )
        if stimulus == "dry":
            detected = False
        state = "water_detected" if detected else "dry"
        reading = {"waterContact": detected}
    elif sensor_id == "panic":
        stimulus = sensor_parameters["buttonStimulus"]
        pressed = stimulus == "pressed" or (
            stimulus == "auto" and phase(1200) == 0
        )
        if stimulus == "released":
            pressed = False
        state = "button_pressed" if pressed else "idle"
        reading = {
            "buttonPressed": pressed,
            "alarmStyle": settings.get("panicAlarmStyle", "audible"),
        }
    elif sensor_id == "smoke_co":
        hazard_phase = phase(720)
        stimulus = sensor_parameters["hazardStimulus"]
        smoke_detected = stimulus == "smoke" or (
            stimulus == "auto" and hazard_phase == 0
        )
        co_detected = stimulus == "carbon_monoxide" or (
            stimulus == "auto" and hazard_phase == 1
        )
        cooking_smoke = stimulus == "cooking" or (
            stimulus == "auto" and hazard_phase == 2
        )
        state = (
            "smoke_detected"
            if smoke_detected
            else "co_detected"
            if co_detected
            else "cooking_smoke_filtered"
            if cooking_smoke
            else "normal"
        )
        reading = {
            "smokeDetected": smoke_detected,
            "carbonMonoxideDetected": co_detected,
            "cookingSmokeFiltered": cooking_smoke,
            "internalSirenRatingDb": 85,
        }
    else:
        stimulus = sensor_parameters["sirenStimulus"]
        active = stimulus == "active" or (
            stimulus == "auto" and phase(720) == 0
        )
        if stimulus == "idle":
            active = False
        state = "active" if active else "idle"
        reading = {"sirenActive": active}

    return {
        "sampleId": sample_bucket,
        "observedAt": observed_at.isoformat(),
        "householdName": household_name,
        "householdCount": household_count,
        "householdId": f"household-{household_index:05d}",
        "householdIndex": household_index,
        "sensorId": sensor_id,
        "sensorName": sensor["name"],
        "deviceId": f"household-{household_index:05d}-{sensor_id}-{device_index:02d}",
        "deviceIndex": device_index,
        "deviceCount": device_count,
        "sensorRoom": sensor_room,
        "state": state,
        "reading": reading,
        "hardwareParameters": sensor.get("hardwareParameters", []),
        "source": "synthetic_live_sensor_model",
        "sampleIntervalSeconds": LIVE_SAMPLE_INTERVAL_SECONDS,
        "notice": (
            "Synthetic live reading generated independently of TestSuiteRun resources; "
            "no physical device is connected."
        ),
    }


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
        entry_parameters = spec.get("sensorParameters", {}).get("entry", {})
        contact_stimulus = entry_parameters.get("contactStimulus", "auto")
        magnet_gap_inches = 0.5 if contact_stimulus == "closed" else 1.6
        contact_open = magnet_gap_inches > 1.5
        scenario_data = {
            "contactState": "open" if contact_open else "closed",
            "magnetGapInches": magnet_gap_inches,
            "publishedOpenThresholdInches": 1.5,
            "alertMode": spec.get("entryAlertMode", "alarm"),
        }
        source_event = "entry.contact_opened" if contact_open else "entry.contact_closed"
        alarm_expected = contact_open
    elif scenario == "motion_alarm":
        scenario_data = {"occupantClass": "person", "generation": sensor_id}
        source_event = "motion.detected"
    elif scenario == "motion_pet_filter":
        sensitivity_mode = spec.get("motionSensitivityMode", "pet")
        motion_parameters = spec.get("sensorParameters", {}).get("motion_gen2", {})
        pet_weight_lbs = float(motion_parameters.get("petWeightLbs", 45))
        distance_ft = float(motion_parameters.get("motionDistanceFt", 10))
        within_range = distance_ft <= 35
        pet_filtered = (
            within_range
            and pet_weight_lbs <= 60
            and sensitivity_mode == "pet"
        )
        scenario_data = {
            "occupantClass": "pet",
            "petWeightLbs": pet_weight_lbs,
            "distanceFt": distance_ft,
            "withinPublishedRange": within_range,
            "publishedPetClassificationLimitLbs": 60,
            "sensitivityMode": sensitivity_mode,
            "classificationResult": (
                "not_detected"
                if not within_range
                else "filtered"
                if pet_filtered
                else "alarm"
            ),
        }
        source_event = "motion.pet_classified" if within_range else "motion.not_detected"
        alarm_expected = within_range and not pet_filtered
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
    elif scenario in {"temperature_low", "temperature_high"}:
        low_threshold = float(spec.get("temperatureThresholdF", 41))
        upper_threshold = float(spec.get("temperatureUpperThresholdF", 90))
        below_threshold = scenario == "temperature_low"
        observed = (
            min(39.0, low_threshold - 0.1)
            if below_threshold
            else max(90.0, upper_threshold + 0.1)
        )
        scenario_data = {
            "observedTemperatureF": observed,
            "lowThresholdF": low_threshold,
            "upperThresholdF": upper_threshold,
            "belowThreshold": observed < low_threshold,
            "aboveThreshold": observed > upper_threshold,
        }
        source_event = (
            "temperature.low_threshold_crossed"
            if below_threshold
            else "temperature.high_threshold_crossed"
        )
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

    secret_alert = (
        scenario == "entry_alarm"
        and spec.get("entryAlertMode", "alarm") == "secret_alert"
    )
    actual_alarm = alarm_expected and not secret_alert
    if scenario in {"temperature_low", "temperature_high"}:
        actual_alarm = (
            scenario_data["belowThreshold"] or scenario_data["aboveThreshold"]
        )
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

    external_delivery_expected = actual_alarm or secret_alert
    cloud_delivered = chaos_profile != "cellular_outage"
    elapsed_ms += 210
    if cloud_delivered:
        emit("cloud.event_ingested", "cloud", {"networkPath": network_path})
    else:
        emit("cloud.delivery_unavailable", "cloud", {"networkPath": "unavailable"})

    if secret_alert and cloud_delivered:
        elapsed_ms += 120
        emit(
            "mobile.secret_alert_sent",
            "mobile",
            {"notificationType": "secret_alert", "audible": False},
        )

    monitoring_dispatched = bool(
        cloud_delivered and actual_alarm and spec.get("professionalMonitoring", False)
    )
    if monitoring_dispatched:
        elapsed_ms += 170
        emit("monitoring.dispatch_created", "monitoring", {"planEnabled": True})

    mobile_notified = bool(cloud_delivered and (actual_alarm or secret_alert))
    if mobile_notified:
        if not secret_alert:
            elapsed_ms += 120
            emit("mobile.notification_sent", "mobile", {"notificationType": "alarm"})

    elapsed_ms += 10
    emit("run.completed", "tps", {"runName": run_name})

    verdict = "DRIFT_DETECTED" if external_delivery_expected and not cloud_delivered else "PASS"
    if secret_alert:
        if cloud_delivered:
            summary = (
                f"{SCENARIOS[scenario]['name']} delivered a quiet secret alert without "
                f"raising an audible alarm; the event path used {network_path}."
            )
        else:
            summary = (
                f"{SCENARIOS[scenario]['name']} generated a quiet secret alert but "
                "could not deliver it because the cloud path was unavailable."
            )
    elif verdict == "PASS":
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
        "secretAlertSent": secret_alert and cloud_delivered,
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
