from prometheus_client import Counter, Gauge, Histogram

HTTP_REQUESTS = Counter(
    "tps_http_requests",
    "HTTP requests served by the TPS API",
    ["method", "route", "status"],
)
HTTP_REQUEST_DURATION = Histogram(
    "tps_http_request_duration_seconds",
    "TPS API HTTP request duration in seconds",
    ["method", "route"],
)
RUNS_SUBMITTED = Counter(
    "tps_runs_submitted",
    "TestSuiteRun resources created through the TPS API",
    ["scenario"],
)
RUNS_STARTED = Counter(
    "tps_runs_started",
    "TestSuiteRun resources started by the simulator worker",
    ["scenario"],
)
RUNS_COMPLETED = Counter(
    "tps_runs_completed",
    "TestSuiteRun resources completed by the simulator worker",
    ["scenario", "verdict"],
)
SIMULATED_HOUSEHOLDS = Counter(
    "tps_simulated_households",
    "Virtual households processed by the simulator worker",
    ["scenario"],
)
SIMULATED_EVENTS = Counter(
    "tps_simulated_events",
    "Synthetic sensor journey events produced by the simulator worker",
    ["scenario"],
)
SIMULATED_DEVICES = Counter(
    "tps_simulated_devices",
    "Modeled sensor and actuator inventory instances in completed runs",
    ["scenario", "device"],
)
PENDING_RUNS = Gauge(
    "tps_worker_pending_runs",
    "Pending TestSuiteRun resources observed by the simulator worker",
)
WORKER_KUBERNETES_API_ERRORS = Counter(
    "tps_worker_kubernetes_api_errors",
    "Kubernetes API errors observed by the simulator worker",
)
RUN_PROCESSING_DURATION = Histogram(
    "tps_run_processing_duration_seconds",
    "Time spent processing a TestSuiteRun resource",
    ["scenario"],
    buckets=(0.1, 0.5, 1, 2.5, 5, 10, 30, 60, 120, 300),
)
