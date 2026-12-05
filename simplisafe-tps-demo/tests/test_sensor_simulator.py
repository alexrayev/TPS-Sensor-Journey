import copy
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "app"))
from sensor_simulator import (
    DEFAULT_SENSOR_COUNTS,
    LIVE_SAMPLE_INTERVAL_SECONDS,
    MAX_HOUSEHOLDS,
    SENSOR_CATALOG,
    default_sensor_parameters,
    simulate_fleet,
    simulate_live_reading,
    simulate_run,
    validate_sensor_parameters,
    validate_sensor_counts,
)


def spec_for(scenario, **overrides):
    spec = {
        "scenario": scenario,
        "sensorCounts": copy.deepcopy(DEFAULT_SENSOR_COUNTS),
        "households": 1,
        "professionalMonitoring": True,
        "panicAlarmStyle": "audible",
        "chaosProfile": "none",
        "temperatureThresholdF": 41,
    }
    spec.update(overrides)
    return spec


class SensorJourneyTests(unittest.TestCase):
    def test_hardware_profiles_only_include_verified_sensor_specific_facts(self):
        catalog = {sensor["id"]: sensor for sensor in SENSOR_CATALOG}
        entry_facts = catalog["entry"]["hardwareParameters"]
        motion_gen2_facts = catalog["motion_gen2"]["hardwareParameters"]

        self.assertTrue(any("1.5" in fact["value"] for fact in entry_facts))
        self.assertTrue(any("35" in fact["value"] for fact in motion_gen2_facts))
        self.assertEqual(catalog["motion_gen1"]["hardwareParameters"], [])
        self.assertEqual(catalog["extra_siren"]["hardwareParameters"], [])
        self.assertEqual(
            set(default_sensor_parameters()),
            {sensor["id"] for sensor in SENSOR_CATALOG},
        )
        self.assertTrue(all(sensor["simulationParameters"] for sensor in SENSOR_CATALOG))

    def test_sensor_specific_parameters_drive_live_readings(self):
        sample_time = datetime(2026, 12, 4, 12, 0, 0, tzinfo=timezone.utc)

        def reading(sensor_id, parameters, settings=None):
            return simulate_live_reading(
                household_name="Demo",
                household_count=1,
                household_index=1,
                sensor_id=sensor_id,
                device_count=1,
                device_index=1,
                sensor_room="",
                settings=settings or {},
                parameters=parameters,
                sample_time=sample_time,
            )

        self.assertEqual(
            reading("entry", {"contactStimulus": "open"})["reading"]["contactState"],
            "open",
        )
        pet = reading(
            "motion_gen2",
            {
                "motionStimulus": "pet",
                "motionDistanceFt": 35,
                "petWeightLbs": 60,
            },
            {"motionSensitivityMode": "pet"},
        )
        self.assertEqual(pet["state"], "pet_filtered")
        out_of_range_pet = reading(
            "motion_gen2",
            {
                "motionStimulus": "pet",
                "motionDistanceFt": 36,
                "petWeightLbs": 45,
            },
            {"motionSensitivityMode": "pet"},
        )
        self.assertEqual(out_of_range_pet["state"], "clear")
        self.assertEqual(
            reading(
                "glassbreak",
                {
                    "glassType": "tempered",
                    "glassDistanceFt": 10,
                    "glassStimulus": "break",
                },
            )["state"],
            "normal",
        )
        self.assertEqual(
            reading(
                "water",
                {"waterStimulus": "wet"},
            )["state"],
            "water_detected",
        )
        self.assertEqual(
            reading(
                "panic",
                {"buttonStimulus": "pressed"},
            )["state"],
            "button_pressed",
        )
        self.assertEqual(
            reading(
                "smoke_co",
                {"hazardStimulus": "carbon_monoxide"},
            )["state"],
            "co_detected",
        )
        self.assertEqual(
            reading(
                "extra_siren",
                {"sirenStimulus": "active"},
            )["state"],
            "active",
        )

    def test_sensor_specific_parameters_reject_unknown_and_invalid_values(self):
        with self.assertRaisesRegex(ValueError, "Unknown entry parameter"):
            validate_sensor_parameters("entry", {"temperatureF": 72})
        with self.assertRaisesRegex(ValueError, "Invalid value for glassType"):
            validate_sensor_parameters("glassbreak", {"glassType": "water"})
        with self.assertRaisesRegex(ValueError, "must be at least 0"):
            validate_sensor_parameters("motion_gen2", {"motionDistanceFt": -1})

    def test_live_sensor_samples_are_stable_per_interval_and_not_run_traces(self):
        sample_time = datetime(2026, 12, 4, 12, 0, 0, tzinfo=timezone.utc)
        params = {
            "household_name": "North House",
            "household_count": 3,
            "household_index": 2,
            "sensor_id": "temperature",
            "device_count": 2,
            "device_index": 1,
            "sensor_room": "Basement",
            "settings": {"temperatureUpperThresholdF": 90},
            "sample_time": sample_time,
        }
        first = simulate_live_reading(**params)
        next_second = simulate_live_reading(
            **{**params, "sample_time": sample_time.replace(second=5)}
        )
        warm_limit = first["reading"]["temperatureF"] - 0.1
        high_limit = simulate_live_reading(
            **{
                **params,
                "settings": {"temperatureUpperThresholdF": warm_limit},
            }
        )

        self.assertEqual(first["sampleId"], next_second["sampleId"])
        self.assertEqual(first["reading"], next_second["reading"])
        self.assertEqual(first["sampleIntervalSeconds"], LIVE_SAMPLE_INTERVAL_SECONDS)
        self.assertEqual(first["state"], "normal")
        self.assertEqual(high_limit["state"], "high_temperature")
        self.assertEqual(first["householdId"], "household-00002")
        self.assertEqual(first["sensorRoom"], "Basement")
        self.assertEqual(first["source"], "synthetic_live_sensor_model")
        self.assertIn("hardwareParameters", first)
        self.assertNotIn("events", first)

    def test_live_simulation_produces_a_reading_for_each_catalogued_device(self):
        sample_time = datetime(2026, 12, 4, 12, 0, 0, tzinfo=timezone.utc)
        for sensor in SENSOR_CATALOG:
            with self.subTest(sensor=sensor["id"]):
                result = simulate_live_reading(
                    household_name="Demo",
                    household_count=1,
                    household_index=1,
                    sensor_id=sensor["id"],
                    device_count=1,
                    device_index=1,
                    sensor_room="",
                    settings={},
                    sample_time=sample_time,
                )
                self.assertIn(result["state"], {
                    "closed", "open", "clear", "motion_detected", "pet_filtered",
                    "normal", "glassbreak_detected", "low_temperature",
                    "high_temperature", "dry", "water_detected", "idle",
                    "button_pressed", "smoke_detected", "co_detected",
                    "cooking_smoke_filtered", "active",
                })
                self.assertTrue(result["reading"])

    def test_entry_contact_emits_ordered_alarm_journey(self):
        result = simulate_run("entry-smoke", spec_for("entry_alarm"))
        events = result["trace"]["events"]
        event_types = [event["type"] for event in events]

        self.assertEqual(result["verdict"], "PASS")
        self.assertTrue(result["alarmRaised"])
        self.assertTrue(result["monitoringDispatched"])
        self.assertLess(event_types.index("entry.contact_opened"), event_types.index("alarm.triggered"))
        self.assertLess(event_types.index("alarm.triggered"), event_types.index("cloud.event_ingested"))
        self.assertEqual(events[0]["data"]["magnetGapInches"], 1.6)

    def test_entry_secret_alert_is_quiet_and_does_not_dispatch_monitoring(self):
        result = simulate_run(
            "entry-secret",
            spec_for("entry_alarm", entryAlertMode="secret_alert"),
        )
        event_types = [event["type"] for event in result["trace"]["events"]]

        self.assertFalse(result["alarmRaised"])
        self.assertFalse(result["sirenAudible"])
        self.assertFalse(result["monitoringDispatched"])
        self.assertTrue(result["secretAlertSent"])
        self.assertIn("mobile.secret_alert_sent", event_types)
        self.assertNotIn("siren.base_station_activated", event_types)

    def test_virtual_sensor_profile_changes_entry_and_pet_run_inputs(self):
        closed_entry = simulate_run(
            "entry-closed",
            spec_for(
                "entry_alarm",
                sensorParameters={"entry": {"contactStimulus": "closed"}},
            ),
        )
        self.assertFalse(closed_entry["alarmRaised"])
        self.assertEqual(
            closed_entry["trace"]["events"][0]["type"],
            "entry.contact_closed",
        )

        oversized_pet = simulate_run(
            "pet-above-published-limit",
            spec_for(
                "motion_pet_filter",
                sensorParameters={
                    "motion_gen2": {
                        "motionDistanceFt": 10,
                        "petWeightLbs": 61,
                    }
                },
            ),
        )
        event = oversized_pet["trace"]["events"][0]
        self.assertEqual(event["data"]["petWeightLbs"], 61)
        self.assertEqual(event["data"]["classificationResult"], "alarm")
        self.assertTrue(oversized_pet["alarmRaised"])

    def test_entry_secret_alert_reports_unavailable_cloud_delivery(self):
        result = simulate_run(
            "entry-secret-offline",
            spec_for(
                "entry_alarm",
                entryAlertMode="secret_alert",
                chaosProfile="cellular_outage",
            ),
        )

        self.assertEqual(result["verdict"], "DRIFT_DETECTED")
        self.assertFalse(result["secretAlertSent"])
        self.assertIn("could not deliver", result["summary"])

    def test_tempered_glass_scenario_expects_no_detection_or_alarm(self):
        result = simulate_run("glass-tempered", spec_for("glassbreak_tempered"))

        self.assertEqual(result["verdict"], "PASS")
        self.assertFalse(result["alarmRaised"])
        self.assertEqual(result["sensorType"], "glassbreak")

    def test_standard_glass_scenario_triggers_alarm(self):
        result = simulate_run("glass-standard", spec_for("glassbreak_standard"))

        self.assertTrue(result["alarmRaised"])
        self.assertEqual(result["trace"]["events"][0]["data"]["glassType"], "standard")

    def test_pet_mode_filters_modeled_pet_within_published_weight_band(self):
        result = simulate_run("pet-mode", spec_for("motion_pet_filter"))
        first_event = result["trace"]["events"][0]

        self.assertFalse(result["alarmRaised"])
        self.assertEqual(first_event["data"]["petWeightLbs"], 45)
        self.assertEqual(first_event["data"]["publishedPetClassificationLimitLbs"], 60)

    def test_standard_motion_sensitivity_does_not_filter_modeled_pet(self):
        result = simulate_run(
            "pet-standard-mode",
            spec_for("motion_pet_filter", motionSensitivityMode="standard"),
        )

        self.assertTrue(result["alarmRaised"])
        self.assertEqual(
            result["trace"]["events"][0]["data"]["classificationResult"],
            "alarm",
        )

    def test_water_contact_creates_hazard_alarm_and_trace(self):
        result = simulate_run("water-leak", spec_for("water_leak"))

        self.assertTrue(result["alarmRaised"])
        self.assertEqual(result["trace"]["events"][0]["type"], "water.contact_detected")

    def test_household_fleet_aggregates_outcomes_and_keeps_one_trace(self):
        result = simulate_fleet(
            "water-fleet",
            spec_for("water_leak", households=3),
        )
        summary = result["fleetSummary"]
        event_types = [event["type"] for event in result["trace"]["events"]]

        self.assertEqual(summary["requestedHouseholds"], 3)
        self.assertEqual(summary["processedHouseholds"], 3)
        self.assertEqual(
            summary["totalSensors"],
            (sum(DEFAULT_SENSOR_COUNTS.values()) - DEFAULT_SENSOR_COUNTS["extra_siren"]) * 3,
        )
        self.assertEqual(summary["totalDevices"], sum(DEFAULT_SENSOR_COUNTS.values()) * 3)
        self.assertEqual(summary["eventCount"], len(event_types) * 3)
        self.assertEqual(summary["eventTypeCounts"]["water.contact_detected"], 3)
        self.assertEqual(summary["alarmHouseholds"], 3)
        self.assertEqual(summary["monitoringDispatchedHouseholds"], 3)
        self.assertEqual(result["trace"]["householdId"], "household-00001")
        self.assertEqual(result["trace"]["events"][0]["deviceId"], "household-00001-water-01")
        self.assertEqual(result["sensorCount"], sum(DEFAULT_SENSOR_COUNTS.values()) - 1)

    def test_fleet_completion_time_is_after_the_last_household(self):
        last_household_completion = None

        def simulate_household(run_name, spec, household_id):
            nonlocal last_household_completion
            last_household_completion = datetime.now(timezone.utc)
            return {
                "trace": {"events": []},
                "alarmRaised": False,
                "cloudDelivered": False,
                "monitoringDispatched": False,
                "mobileNotified": False,
                "sensorCount": 1,
                "completedAt": last_household_completion.isoformat(),
            }

        with patch("sensor_simulator.simulate_run", side_effect=simulate_household):
            result = simulate_fleet(
                "timed-fleet",
                spec_for("entry_alarm", households=2),
            )

        self.assertIsNotNone(last_household_completion)
        self.assertGreaterEqual(
            datetime.fromisoformat(result["completedAt"]),
            last_household_completion,
        )

    def test_maximum_fleet_is_simulated_with_bounded_trace_and_rejects_invalid_sizes(self):
        result = simulate_fleet(
            "maximum-fleet",
            spec_for("entry_alarm", households=MAX_HOUSEHOLDS),
        )
        summary = result["fleetSummary"]

        self.assertEqual(summary["processedHouseholds"], MAX_HOUSEHOLDS)
        self.assertEqual(
            summary["eventCount"],
            len(result["trace"]["events"]) * MAX_HOUSEHOLDS,
        )
        self.assertEqual(result["trace"]["householdId"], "household-00001")
        self.assertLess(len(json.dumps(result)), 25_000)

        for invalid_size in (0, MAX_HOUSEHOLDS + 1, True):
            with self.subTest(households=invalid_size):
                with self.assertRaisesRegex(ValueError, "Households must be an integer"):
                    simulate_fleet(
                        "invalid-fleet",
                        spec_for("entry_alarm", households=invalid_size),
                    )

    def test_temperature_crosses_configured_threshold(self):
        result = simulate_run(
            "freeze-risk",
            spec_for("temperature_low", temperatureThresholdF=38),
        )

        self.assertTrue(result["alarmRaised"])
        self.assertEqual(result["trace"]["events"][0]["data"]["observedTemperatureF"], 37.9)
        self.assertEqual(result["trace"]["events"][0]["data"]["lowThresholdF"], 38)

    def test_temperature_crosses_configured_upper_threshold(self):
        result = simulate_run(
            "heat-risk",
            spec_for(
                "temperature_high",
                temperatureUpperThresholdF=82,
            ),
        )

        event = result["trace"]["events"][0]
        self.assertTrue(result["alarmRaised"])
        self.assertEqual(event["type"], "temperature.high_threshold_crossed")
        self.assertEqual(event["data"]["observedTemperatureF"], 90)
        self.assertEqual(event["data"]["upperThresholdF"], 82)

    def test_wifi_loss_selects_backup_path_and_delivers_event(self):
        result = simulate_run(
            "lte-failover",
            spec_for("entry_alarm", chaosProfile="wifi_blackhole_lte_failover"),
        )
        event_types = [event["type"] for event in result["trace"]["events"]]

        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(result["networkPath"], "lte_backup")
        self.assertIn("network.primary_path_lost", event_types)
        self.assertIn("network.backup_path_selected", event_types)

    def test_total_communications_outage_is_reported_as_drift(self):
        result = simulate_run(
            "network-outage",
            spec_for("entry_alarm", chaosProfile="cellular_outage"),
        )

        self.assertEqual(result["verdict"], "DRIFT_DETECTED")
        self.assertFalse(result["cloudDelivered"])
        self.assertFalse(result["monitoringDispatched"])

    def test_silent_panic_does_not_activate_audible_sirens(self):
        result = simulate_run(
            "silent-panic",
            spec_for("panic_button", panicAlarmStyle="silent"),
        )
        event_types = [event["type"] for event in result["trace"]["events"]]

        self.assertTrue(result["alarmRaised"])
        self.assertFalse(result["sirenAudible"])
        self.assertNotIn("siren.extra_siren_activated", event_types)

    def test_smoke_co_and_nuisance_cooking_are_distinct(self):
        smoke = simulate_run("smoke", spec_for("smoke_alarm"))
        carbon_monoxide = simulate_run("co", spec_for("co_alarm"))
        cooking = simulate_run("cooking", spec_for("cooking_nuisance"))

        self.assertEqual(smoke["trace"]["events"][0]["type"], "smoke_co.smoke_alarm")
        self.assertEqual(carbon_monoxide["trace"]["events"][0]["type"], "smoke_co.co_alarm")
        self.assertTrue(smoke["alarmRaised"])
        self.assertTrue(carbon_monoxide["alarmRaised"])
        self.assertEqual(cooking["trace"]["events"][0]["type"], "smoke_co.nuisance_filtered")
        self.assertFalse(cooking["alarmRaised"])

    def test_scenario_rejects_missing_sensor_inventory(self):
        counts = copy.deepcopy(DEFAULT_SENSOR_COUNTS)
        counts["water"] = 0

        with self.assertRaisesRegex(ValueError, "requires one of: water"):
            validate_sensor_counts("water_leak", counts)


if __name__ == "__main__":
    unittest.main()
