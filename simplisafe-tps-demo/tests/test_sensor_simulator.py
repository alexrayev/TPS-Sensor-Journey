import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "app"))
from sensor_simulator import DEFAULT_SENSOR_COUNTS, simulate_run, validate_sensor_counts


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

    def test_water_contact_creates_hazard_alarm_and_trace(self):
        result = simulate_run("water-leak", spec_for("water_leak"))

        self.assertTrue(result["alarmRaised"])
        self.assertEqual(result["trace"]["events"][0]["type"], "water.contact_detected")

    def test_temperature_crosses_configured_threshold(self):
        result = simulate_run(
            "freeze-risk",
            spec_for("temperature_low", temperatureThresholdF=38),
        )

        self.assertTrue(result["alarmRaised"])
        self.assertEqual(result["trace"]["events"][0]["data"]["observedTemperatureF"], 37.9)
        self.assertEqual(result["trace"]["events"][0]["data"]["lowThresholdF"], 38)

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
