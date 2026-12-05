import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parents[1] / "app"))

from kubernetes import config

with patch.object(config, "load_incluster_config"):
    import main


class RunApiTests(unittest.TestCase):
    def test_sensor_catalog_provides_sensor_specific_profiles_and_dashboards(self):
        catalog = main.get_sensors()
        sensors = {sensor["id"]: sensor for sensor in catalog["sensors"]}

        self.assertEqual(set(catalog["defaultSensorParameters"]), set(sensors))
        self.assertEqual(
            sensors["temperature"]["dashboardUid"],
            "tps-sensor-temperature",
        )
        self.assertIn(
            "temperatureBaselineF",
            catalog["defaultSensorParameters"]["temperature"],
        )

    def test_sensor_dashboards_are_per_type_and_temperature_is_temperature_only(self):
        manifest_path = Path(__file__).parents[1] / "k8s" / "dashboards.yaml"
        with manifest_path.open() as manifest:
            dashboard_config = next(
                item
                for item in yaml.safe_load_all(manifest)
                if item
                and item.get("metadata", {}).get("name")
                == "tps-sensor-monitor-dashboard"
            )

        dashboards = {
            dashboard["uid"]: dashboard
            for filename, content in dashboard_config["data"].items()
            if filename.endswith(".json")
            for dashboard in [json.loads(content)]
        }
        expected_uids = {
            sensor["dashboardUid"] for sensor in main.SENSOR_CATALOG
        }
        self.assertEqual(set(dashboards), expected_uids)

        for sensor in main.SENSOR_CATALOG:
            dashboard = dashboards[sensor["dashboardUid"]]
            expressions = [
                target["expr"]
                for panel in dashboard["panels"]
                for target in panel["targets"]
            ]
            titles = [panel["title"] for panel in dashboard["panels"]]
            self.assertTrue(
                all(f'sensor="{sensor["id"]}"' in expr for expr in expressions)
            )
            if sensor["id"] == "temperature":
                self.assertIn(
                    "tps_live_sensor_temperature_fahrenheit",
                    "\n".join(expressions),
                )
            else:
                self.assertNotIn(
                    "tps_live_sensor_temperature_fahrenheit",
                    "\n".join(expressions),
                )
                self.assertFalse(
                    any("temperature" in title.lower() for title in titles)
                )

    def test_crd_status_schema_preserves_secret_alert_outcome(self):
        manifest_path = Path(__file__).parents[1] / "k8s" / "all.yaml"
        with manifest_path.open() as manifest:
            crd = next(
                item
                for item in yaml.safe_load_all(manifest)
                if item and item.get("kind") == "CustomResourceDefinition"
            )

        status_properties = (
            crd["spec"]["versions"][0]["schema"]["openAPIV3Schema"]["properties"][
                "status"
            ]["properties"]
        )
        self.assertEqual(status_properties["secretAlertSent"]["type"], "boolean")

    def test_prometheus_metrics_endpoint_exposes_tps_and_process_metrics(self):
        response = main.get_metrics()

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"tps_http_requests_total", response.body)
        self.assertIn(b"tps_runs_submitted_total", response.body)
        self.assertIn(b"process_resident_memory_bytes", response.body)

    def test_run_stats_ignore_legacy_trace_shapes(self):
        items = [
            {
                "metadata": {"name": "current"},
                "status": {
                    "phase": "Completed",
                    "verdict": "PASS",
                    "trace": {
                        "events": [
                            {"type": "entry.opened"},
                            {"type": "alarm.triggered"},
                        ],
                    },
                    "fleetSummary": {"eventCount": 8},
                },
            },
            {
                "metadata": {"name": "earlier-sensor-run"},
                "status": {
                    "phase": "Completed",
                    "verdict": "PASS",
                    "trace": {
                        "events": [
                            {"type": "entry.opened"},
                            {"type": "alarm.triggered"},
                            {"type": "mobile.notification_sent"},
                        ],
                    },
                },
            },
            {
                "metadata": {"name": "legacy-object"},
                "status": {
                    "phase": "Completed",
                    "verdict": "PASS",
                    "trace": {"schema": "tps.drift.calibration.v1"},
                },
            },
            {
                "metadata": {"name": "legacy-string"},
                "status": {
                    "phase": "Completed",
                    "verdict": "DRIFT_DETECTED",
                    "trace": "legacy trace",
                },
            },
        ]
        with patch.object(
            main.custom_api,
            "list_namespaced_custom_object",
            return_value={"items": items},
        ):
            result = main.get_runs()

        self.assertEqual(
            result["stats"],
            {
                "total": 4,
                "completed": 4,
                "passed": 3,
                "drift": 1,
                "sensorEvents": 11,
            },
        )

    def test_live_reading_is_synthetic_and_independent_of_test_runs(self):
        payload = {
            "householdName": "North House",
            "householdCount": 2,
            "householdIndex": 2,
            "sensorId": "entry",
            "deviceCount": 2,
            "deviceIndex": 2,
            "sensorRoom": "Front door",
            "entryAlertMode": "secret_alert",
        }
        with patch.object(
            main.custom_api,
            "list_namespaced_custom_object",
            side_effect=AssertionError("live data must not query TestSuiteRuns"),
        ):
            response = TestClient(main.app).post("/api/live/reading", json=payload)

        self.assertEqual(response.status_code, 200)
        reading = response.json()
        self.assertEqual(reading["householdId"], "household-00002")
        self.assertEqual(reading["sensorRoom"], "Front door")
        self.assertEqual(reading["deviceIndex"], 2)
        self.assertEqual(reading["source"], "synthetic_live_sensor_model")
        self.assertIn("hardwareParameters", reading)

    def test_live_reading_uses_selected_sensor_parameters_and_exports_latest_metric(self):
        payload = {
            "householdName": "North House",
            "householdCount": 1,
            "householdIndex": 1,
            "sensorId": "entry",
            "deviceCount": 1,
            "deviceIndex": 1,
            "sensorParameters": {"contactStimulus": "open"},
        }
        response = TestClient(main.app).post("/api/live/reading", json=payload)

        self.assertEqual(response.status_code, 200)
        reading = response.json()
        self.assertEqual(reading["state"], "open")
        self.assertEqual(reading["reading"]["magnetGapInches"], 1.6)
        self.assertNotIn("temperatureF", reading["reading"])
        metrics = main.get_metrics().body.decode()
        self.assertIn(
            'tps_live_sensor_last_request_timestamp_seconds{sensor="entry"}',
            metrics,
        )

    def test_live_reading_rejects_invalid_sensor_specific_parameters(self):
        payload = {
            "householdName": "North House",
            "householdCount": 1,
            "householdIndex": 1,
            "sensorId": "glassbreak",
            "deviceCount": 1,
            "deviceIndex": 1,
            "sensorParameters": {"glassType": "water"},
        }
        response = TestClient(main.app).post("/api/live/reading", json=payload)

        self.assertEqual(response.status_code, 422)

    def test_live_reading_rejects_household_or_device_outside_virtual_inventory(self):
        client = TestClient(main.app)
        valid_payload = {
            "householdName": "North House",
            "householdCount": 1,
            "householdIndex": 1,
            "sensorId": "entry",
            "deviceCount": 1,
            "deviceIndex": 1,
        }

        invalid_requests = (
            ({**valid_payload, "householdIndex": 2}, "household index"),
            ({**valid_payload, "deviceIndex": 2}, "device index"),
            (
                {
                    **valid_payload,
                    "sensorId": "temperature",
                    "temperatureUpperThresholdF": 41,
                },
                "temperature threshold",
            ),
        )
        for payload, case in invalid_requests:
            with self.subTest(case=case):
                response = client.post("/api/live/reading", json=payload)
                self.assertEqual(response.status_code, 422)

        response = client.post(
            "/api/live/reading",
            json={
                **valid_payload,
                "sensorId": "temperature",
                "temperatureUpperThresholdF": 200,
            },
        )
        self.assertEqual(response.status_code, 200)

    def test_run_configuration_rejects_reversed_temperature_thresholds(self):
        with self.assertRaises(ValueError):
            main.RunRequest(
                name="invalid-thresholds",
                firmwareVersion="test",
                scenario="temperature_high",
                temperatureThresholdF=90,
                temperatureUpperThresholdF=80,
            )

    def test_run_configuration_snapshots_virtual_sensor_parameters(self):
        request = main.RunRequest(
            name="configured-entry",
            firmwareVersion="test",
            scenario="entry_alarm",
            sensorParameters={"entry": {"contactStimulus": "closed"}},
        )

        self.assertEqual(
            request.model_dump(by_alias=True)["sensorParameters"],
            {"entry": {"contactStimulus": "closed"}},
        )


if __name__ == "__main__":
    unittest.main()
