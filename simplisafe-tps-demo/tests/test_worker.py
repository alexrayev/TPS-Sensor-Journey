import asyncio
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "app"))

import worker


class WorkerMetricsTests(unittest.TestCase):
    def test_completed_run_records_scenario_household_and_device_metrics(self):
        run = {
            "metadata": {"name": "entry-test"},
            "spec": {
                "scenario": "entry_alarm",
                "households": 3,
                "sensorCounts": {"entry": 2, "extra_siren": 1},
            },
        }
        result = {
            "phase": "Completed",
            "verdict": "PASS",
            "sensorType": "entry",
            "trace": {
                "events": [
                    {"type": "entry.contact_opened", "source": "sensor"},
                    {"type": "siren.extra_siren_activated", "source": "actuator"},
                ]
            },
            "fleetSummary": {
                "processedHouseholds": 3,
                "eventCount": 9,
                "eventTypeCounts": {
                    "entry.contact_opened": 3,
                    "siren.extra_siren_activated": 3,
                },
            },
        }

        with (
            patch.object(worker, "_status_patch"),
            patch.object(worker, "simulate_fleet", return_value=result),
            patch.object(worker, "RUNS_STARTED") as runs_started,
            patch.object(worker, "RUNS_COMPLETED") as runs_completed,
            patch.object(worker, "SIMULATED_HOUSEHOLDS") as households,
            patch.object(worker, "SIMULATED_EVENTS") as events,
            patch.object(worker, "SIMULATED_DEVICES") as devices,
            patch.object(worker, "SIMULATED_SENSOR_EVENTS") as sensor_events,
            patch.object(worker, "RUN_PROCESSING_DURATION") as duration,
        ):
            asyncio.run(worker.process_run(object(), run))

        runs_started.labels.assert_called_once_with(scenario="entry_alarm")
        runs_started.labels.return_value.inc.assert_called_once_with()
        runs_completed.labels.assert_called_once_with(
            scenario="entry_alarm",
            verdict="PASS",
        )
        runs_completed.labels.return_value.inc.assert_called_once_with()
        households.labels.assert_called_once_with(scenario="entry_alarm")
        households.labels.return_value.inc.assert_called_once_with(3)
        events.labels.assert_called_once_with(scenario="entry_alarm")
        events.labels.return_value.inc.assert_called_once_with(9)
        self.assertEqual(
            [call.kwargs for call in devices.labels.call_args_list],
            [
                {"scenario": "entry_alarm", "device": "entry"},
                {"scenario": "entry_alarm", "device": "extra_siren"},
            ],
        )
        self.assertEqual(
            [call.args for call in devices.labels.return_value.inc.call_args_list],
            [(6,), (3,)],
        )
        self.assertEqual(
            [call.kwargs for call in sensor_events.labels.call_args_list],
            [
                {
                    "scenario": "entry_alarm",
                    "sensor": "entry",
                    "event_type": "entry.contact_opened",
                },
                {
                    "scenario": "entry_alarm",
                    "sensor": "extra_siren",
                    "event_type": "siren.extra_siren_activated",
                },
            ],
        )
        self.assertEqual(
            [call.args for call in sensor_events.labels.return_value.inc.call_args_list],
            [(3,), (3,)],
        )
        duration.labels.assert_called_once_with(scenario="entry_alarm")
        duration.labels.return_value.observe.assert_called_once()


if __name__ == "__main__":
    unittest.main()
