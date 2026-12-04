import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "app"))

from kubernetes import config

with patch.object(config, "load_incluster_config"):
    import main


class RunApiTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
