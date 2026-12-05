# AI and LLM Enablement Proposal

## Improving TPS design, test monitoring, and household configuration

**Status:** Proposal only — no runtime, application, cluster, or physical-device
changes are included in this work.

**Prepared:** 2026-12-05
**Audience:** TPS product and system owners, platform engineering, QA, SRE, security,
and household-configuration stakeholders.

> **Recommendation in one sentence:** Add an evidence-grounded, human-approved
> proposal layer around TPS; keep sensor facts, schema validation, simulation,
> monitoring rules, persistence, and all device-control decisions deterministic and
> outside the LLM.

## 1. Executive summary

The current TPS prototype already separates a browser GUI and FastAPI API from a
`TestSuiteRun` resource and simulator worker. Prometheus and Grafana expose
infrastructure, test-run, and standalone synthetic sensor views. Sensor configuration
is browser-local and model-only. The implementation is explicitly not connected to
SimpliSafe hardware, a household service, or real-device telemetry. See the
[current architecture](./architecture.md) and [prototype guide](../README.md) for the
implemented boundaries.

AI can make this system easier to operate without making the model a control plane:

1. **System-design assistant:** answer questions from versioned architecture,
   sensor-catalog, and runbook material, with source citations and change-impact
   suggestions.
2. **Test-plan assistant:** translate a test engineer's intent into a draft,
   schema-shaped test plan; run deterministic validation and simulation only after a
   person reviews and submits it.
3. **Monitoring copilot:** summarize an alert with bounded, read-only metric and run
   evidence, link to relevant runbooks, and offer ranked hypotheses—not automatic
   remediation.
4. **Household-configuration assistant:** turn a person's stated goals into a
   proposed virtual profile, explain trade-offs and documented facts, validate it,
   and show a diff before saving. Begin with the existing synthetic model only.
5. **Simulation-quality assistant:** compare approved, labeled validation evidence
   with model outputs and suggest where the model needs calibration; never invent
   manufacturer specifications or silently alter thresholds.

The order matters. Start with read-only retrieval and evaluation, then add draft
generation, then monitoring explanations, and only then virtual household
configuration. Any future integration that changes a real household or physical
device is a separate, higher-risk program with separate authorization, vendor/API
support, safety review, rollback, and human confirmation. It is not enabled or
authorized by this proposal.

## Contents

1. Executive summary
2. Scope, baseline, and non-goals
3. Design principles
4. Capability portfolio
5. Proposed reference architecture
6. Use cases and workflows
7. Data and proposal contracts
8. Security, privacy, and operational controls
9. Implementation roadmap
10. Evaluation and release gates
11. Decision points for stakeholders
12. Conclusion and references

## 2. Scope, baseline, and non-goals

### 2.1 Current system facts relevant to the proposal

- The FastAPI control plane serves the GUI and API. A separate worker processes
  `TestSuiteRun` custom resources and records a representative trace plus aggregate
  results.
- Test journeys and Live Data are software simulations. The latter is independent of
  test runs and uses selected virtual-sensor settings and stimuli.
- The browser stores virtual Configuration in local storage. A run copies its
  selected profile into the run request.
- Prometheus metrics use bounded labels. Household and device identifiers are not
  metric labels. Current sensor dashboards therefore represent the most recent
  request by sensor type, not a complete household-specific telemetry history.
- Prometheus is a local development instance with ephemeral retention. Grafana
  presents separate system, test, and sensor dashboards.
- The prototype has no physical-device control interface, firmware execution,
  manufacturer telemetry, production household database, or validated HIL parity
  results.

These are design constraints, not gaps that an LLM should conceal. In particular, an
assistant must not claim that aggregate metrics establish the state of a named
household or that a synthetic sample is a real measurement.

### 2.2 Included

- Proposed AI/LLM capabilities, data flows, diagrams, security boundaries, evaluation
  approach, and an implementation roadmap for this TPS.
- A future assistant that reads approved, versioned information and returns drafts or
  explanations for review.
- AI support for the virtual sensor model and test workflows while preserving the
  prototype's simulation boundary.

### 2.3 Excluded

- Any change to the running application, Kubernetes resources, CRD, UI, API, worker,
  Grafana, Prometheus, or sensor simulator.
- Any real-device, household-cloud, alarm, monitoring-dispatch, or mobile-control
  integration.
- Autonomous creation of runs, edits to configuration, Kubernetes writes, deployment,
  alert suppression, or incident remediation by an LLM.
- Claims that generative AI can replace deterministic safety checks, a validated
  simulator, sensor firmware, professional monitoring, or HIL testing.

## 3. Design principles

1. **Evidence before fluency.** Factual answers should cite a versioned source:
   architecture document, API schema, reviewed product reference, runbook, metric
   result, or run record. If evidence is absent or conflicting, the answer should say
   so and request review.
2. **LLM proposes; deterministic code disposes.** Parse model output into a strict
   typed contract, validate it using the existing catalog and schemas, and reject
   unsupported values. Do not execute free-form generated code or PromQL.
3. **Human approval before writes.** A person reviews and confirms any test submission
   or saved profile. The model itself has no write-capable service account.
4. **Least privilege and separation.** Keep the assistant in a separate service and
   identity. Expose purpose-built read-only tools. Do not give it Kubernetes,
   Prometheus-admin, Grafana-admin, household-account, or device credentials.
5. **Privacy by default.** Do not send addresses, account identifiers, access codes,
   occupancy schedules, or raw household names to a model. Use a private, approved
   model endpoint or local model only after threat and quality evaluation.
6. **Safe fallback.** The current manual configuration and test flows remain usable
   when model service, retrieval, network, or evaluation gates are unavailable.
7. **Separate signals from interpretation.** Prometheus, deterministic alert rules,
   API validation, simulation outcomes, and policy checks remain authoritative.
   Language models explain and organize evidence; they do not replace the source
   signals.
8. **Version every proposal.** Record the model and prompt version, retrieved source
   revisions, schema version, validator result, and human decision without retaining
   unnecessary raw prompts or household data.
9. **Treat retrieved text as data, not instructions.** Product pages, logs, alerts,
   issue text, and run output may contain untrusted or adversarial text. They must not
   override system policy or expand tool permissions.
10. **Do not infer physical truth from the prototype.** Synthetic results are useful
    for workflow tests and deterministic scenario coverage, not measured sensor
    performance, household safety, or manufacturer behavior.

## 4. Capability portfolio

| Area | AI/LLM contribution | Deterministic system responsibility | Initial automation level | Principal guard |
|---|---|---|---|---|
| System design | Explain architecture, retrieve decisions, draft ADRs and impact checklists | Source-of-truth docs, code contracts, tests, human design approval | Read-only answers and drafts | Cite source/version; flag missing evidence |
| Test design | Convert intent to candidate scenarios, boundaries, and a draft manifest | Catalog lookup, Pydantic/CRD validation, simulation, verdict | Draft and validate; user submits | No run created before explicit confirmation |
| Test monitoring | Summarize failures, group related evidence, suggest likely causes and runbooks | Prometheus metrics, alert rules, run status, exact event traces | Read-only triage | Bounded queries and evidence citations; no remediation |
| Household configuration | Explain settings and produce a proposed virtual profile and diff | Supported-option rules, numeric limits, persistence, deterministic preview | Suggest and preview | User reviews and saves; virtual model only |
| Model calibration | Highlight mismatches between approved observations and simulation | Source validation, labeled datasets, test thresholds, release approval | Offline analysis | Never update product facts or model behavior autonomously |

Use ordinary statistical or rule-based methods for numeric anomaly detection where
they are more reliable and explainable. Add machine learning only when telemetry
volume, labels, data quality, and operating ownership justify it. Use an LLM for
language, synthesis, retrieval, and structured proposal generation—not as a
time-series database or a replacement for alert thresholds.

## 5. Proposed reference architecture

The assistant is an **advisory plane** adjacent to the current TPS control and
observability planes. It may read a constrained context bundle and propose typed
outputs. It must not bypass the existing API, worker, validation, or human approval
path.

```mermaid
flowchart LR
  Engineer["Test engineer / system owner"]
  Admin["Household administrator"]
  UI["Assistant panel<br/>drafts · citations · diffs"]
  Gateway["AI gateway<br/>authentication · redaction · quotas"]
  Orchestrator["Task orchestrator<br/>mode · policy · typed tools"]
  Retrieve["Versioned retrieval<br/>architecture · catalog · runbooks"]
  ReadAPI["Read-only TPS tools<br/>sensor/scenario catalog · run status"]
  ReadMetrics["Read-only monitoring tools<br/>allowlisted PromQL · alert evidence"]
  Model["Approved LLM endpoint<br/>private or locally evaluated"]
  Validate["Deterministic validators<br/>schemas · policy · supported values"]
  Approve["Human review and confirmation"]

  subgraph Existing["Existing TPS — remains authoritative"]
    API["FastAPI API"]
    CRD["TestSuiteRun CRD"]
    Worker["Simulator worker"]
    Prom["Prometheus"]
    Grafana["Grafana"]
    Config["Browser-local virtual profile"]
  end

  Engineer --> UI
  Admin --> UI
  UI --> Gateway --> Orchestrator
  Orchestrator --> Retrieve
  Orchestrator --> ReadAPI
  Orchestrator --> ReadMetrics
  Retrieve --> Orchestrator
  ReadAPI --> Orchestrator
  ReadMetrics --> Orchestrator
  Orchestrator --> Model
  Model --> Orchestrator --> Validate --> UI
  UI --> Approve
  Approve -->|"confirmed test request"| API --> CRD --> Worker
  Worker --> Prom --> Grafana
  Approve -->|"confirmed virtual profile save"| Config
  ReadAPI -. "read only" .-> API
  ReadMetrics -. "read only" .-> Prom
  Grafana -. "human-operated view" .-> Engineer
```

SVG: [AI-assisted reference architecture](./ai-llm/diagrams/ai-assisted-architecture.svg).

### Component responsibilities

- **Assistant UI:** collects intent, shows source citations, editable proposal,
  validation results, uncertainty, and a before/after diff. It clearly distinguishes
  synthetic data from physical measurements.
- **AI gateway:** authenticates users; applies request quotas, redaction, retention
  rules, model allowlisting, and audit metadata. It does not own application or
  cluster credentials.
- **Task orchestrator:** selects one allowed workflow (design Q&A, test plan,
  monitoring summary, virtual profile). It exposes fixed typed tools, not a shell or
  arbitrary HTTP client.
- **Retrieval service:** indexes reviewed documents with source URL/path, version,
  publication date, and review status. Unreviewed documents are visibly lower-trust
  or excluded from safety-relevant answers.
- **Read-only tools:** expose narrow functions such as sensor/scenario lookup,
  specific run status, and approved PromQL templates. The model cannot submit its own
  query text or enumerate secrets.
- **Deterministic validators:** apply Pydantic/CRD constraints, allowed parameter
  ranges, tenant/role policy, and household-profile compatibility. Invalid proposals
  are rejected or returned for correction; they are never coerced silently.
- **Approval and existing APIs:** the user reviews and explicitly confirms. Existing
  API and worker behavior remain the only path for test execution. Profile saving is
  a separate user action.

No edge in this architecture grants the LLM direct write access to Kubernetes,
Prometheus, Grafana, household accounts, or physical devices.

## 6. Use cases and workflows

### 6.1 System-design assistant

**Goal:** Reduce time spent finding design intent and identifying affected contracts.

**Inputs:** Approved architecture and data-contract documents, API and CRD schemas,
test definitions, reviewed product references, and a user question. Repository
content is retrieved by version and location; it is not treated as executable
instruction.

**Outputs:** A concise answer with citations, relevant components/contracts, known
limitations, and optional draft artifacts such as an ADR outline, test checklist, or
dependency-impact list.

**Example questions:**

- “Which contracts would change if a new sensor type is added?”
- “What does the current live dashboard actually represent?”
- “Which evidence supports this sensor parameter, and what remains unknown?”

**Acceptance conditions:** Every factual claim about this prototype links to a source
and revision. The assistant distinguishes implemented behavior from target
architecture. If sources disagree, it cites both and asks for a decision instead of
choosing a fact silently.

### 6.2 Test-plan and scenario assistant

**Goal:** Make test coverage easier to author while keeping submitted runs
reproducible and deterministic.

**Workflow:**

1. An engineer describes the desired outcome, sensor type, operating mode, and
   boundaries in natural language.
2. The assistant retrieves the supported sensor catalog, scenarios, and constraints.
3. It proposes a structured draft with assumptions and source-backed boundaries.
4. Deterministic code validates every field and reports unsupported combinations.
5. The GUI renders the exact scenario, virtual inventory, settings, and expected
   assertion for review.
6. Only a user confirmation sends a request through the existing API.
7. The existing worker simulates the request; the assistant may summarize the
   resulting trace after it completes.

```mermaid
sequenceDiagram
  autonumber
  actor Engineer
  participant UI as TPS assistant UI
  participant AI as AI gateway / orchestrator
  participant RAG as Versioned catalog and docs
  participant Validator as Deterministic validator
  participant API as Existing TPS API
  participant Worker as Existing simulator worker

  Engineer->>UI: Describe test intent and boundaries
  UI->>AI: Intent plus redacted context
  AI->>RAG: Retrieve supported scenarios and facts
  RAG-->>AI: Source IDs, revisions, constraints
  AI-->>UI: Draft typed test plan with assumptions and citations
  UI->>Validator: Validate the complete draft
  Validator-->>UI: Valid / errors / unsupported combinations
  UI-->>Engineer: Show scenario, assertions, sources, and diff
  Engineer->>UI: Review and explicitly submit
  UI->>API: Confirmed request through current API
  API->>Worker: Persisted TestSuiteRun is processed
  Worker-->>UI: Deterministic status, trace, and verdict
```

SVG: [Test-plan workflow](./ai-llm/diagrams/test-plan-workflow.svg).

**Do not ask the model to invent test results.** It may propose boundary values only
when supported by the catalog or clearly marked as a test-design choice. Generated
manifests should include a stable scenario ID, configuration snapshot, schema
version, and deterministic simulation seed if/when the simulator supports one.

### 6.3 Monitoring and test-triage copilot

**Goal:** Turn a page or failed run into a short, evidence-linked triage brief.

**Evidence bundle:** Alert name and labels, time window, approved metric results,
selected run status and bounded trace, deployment version, and runbook references.
The service should request only the minimum evidence for the selected alert.

**Output:** What changed, what is directly observed, what is inferred, likely
hypotheses ranked with supporting and contradicting evidence, next read-only checks,
and relevant runbooks. The assistant must label uncertainty and distinguish an
inference from an observed metric.

**Important current limitation:** Current sensor metrics intentionally omit household
and device IDs. They cannot explain which named household/device produced a sample.
Do not add those identifiers to Prometheus labels to make the assistant appear more
precise. If a future use case needs household-specific history, design a separately
authorized event/trace store with retention, access control, and privacy review.

```mermaid
flowchart TD
  Alert["Prometheus alert or failed TestSuiteRun"]
  Bundle["Evidence builder<br/>time-bounded metrics · run status · trace"]
  Rules["Rules / numeric analysis<br/>thresholds · rates · change windows"]
  Context["Redaction and scope check<br/>remove secrets and household identifiers"]
  LLM["LLM synthesis<br/>observed facts vs hypotheses"]
  Cite["Citation and consistency check<br/>metric query · run ID · runbook revision"]
  Brief["Triage brief<br/>evidence · confidence · next checks"]
  Human["SRE / test owner review"]
  Manual["Existing manual response and escalation"]
  Write["Auto-remediation or alert suppression"]

  Alert --> Bundle --> Rules --> Context --> LLM --> Cite --> Brief --> Human
  Human --> Manual
  Brief -. "never connected in initial releases" .-> Write
```

SVG: [Monitoring triage workflow](./ai-llm/diagrams/monitoring-triage.svg).

Start with read-only summary and recommendation. Do not let an LLM acknowledge or
suppress an alert, change Prometheus rules, restart a deployment, edit a CRD, or run a
shell command. Any later remediation automation requires a separate proposal, threat
model, deterministic preconditions, explicit operator confirmation, rollback, and
independent audit.

### 6.4 Household-configuration assistant

**Goal:** Help a user understand supported settings and build a profile that reflects
their intent without implying that the prototype changes real equipment.

**First release boundary:** Existing browser-local, virtual configuration only. The
user describes a goal; the assistant proposes a profile using only supported
catalog values, explains what each setting does, validates it, and previews synthetic
journey effects. The user sees the complete diff and chooses whether to save. No
household name, address, access code, exact occupancy routine, or account secret is
needed for a virtual profile.

```mermaid
sequenceDiagram
  autonumber
  actor Resident as Virtual household owner
  participant UI as Configuration UI
  participant AI as Configuration assistant
  participant Catalog as Approved sensor catalog
  participant Validator as Deterministic policy and schema checks
  participant Sim as Existing synthetic preview
  participant Store as Browser-local profile

  Resident->>UI: State goals and constraints
  UI->>AI: Minimized intent, no account secrets
  AI->>Catalog: Read supported settings and cited facts
  Catalog-->>AI: Allowed values, source revisions, unknowns
  AI-->>UI: Proposed virtual profile and rationale
  UI->>Validator: Validate values and profile compatibility
  Validator-->>UI: Validation errors or accepted draft
  UI->>Sim: Preview affected synthetic scenario
  Sim-->>UI: Model-only preview with limitations
  UI-->>Resident: Show diff, assumptions, sources, and preview
  Resident->>UI: Explicitly save or discard
  UI->>Store: Save only the user-approved virtual profile
```

SVG: [Household-configuration workflow](./ai-llm/diagrams/household-configuration.svg).

If physical-household configuration is considered later, it is not a continuation of
the virtual flow. It needs a separately designed supported vendor integration,
strong user authentication and authorization, confirmation of high-impact actions,
device state reconciliation, rate limits, audit, rollback/recovery, emergency-safe
behavior, and security/safety review. There is no physical write path in the current
prototype or this proposal.

### 6.5 Simulation-quality and product-evidence assistant

The assistant can help identify gaps between documented product behavior, approved
test evidence, and the simulator's event model. It can draft a calibration checklist
or flag an unsupported assumption. Only a human-reviewed source owner may publish a
new product fact or change a modeled threshold. If approved HIL data becomes
available, use controlled datasets with provenance, device/software version, test
conditions, quality labels, and permission to use. Do not train on unlabeled,
synthetic-only outputs and then describe the result as physical calibration.

## 7. Data and proposal contracts

Every model-generated artifact should be a draft with an explicit type and provenance.
An illustrative envelope:

```json
{
  "proposalType": "test-plan",
  "status": "draft",
  "schemaVersion": "1",
  "requestSummary": "Check the supported Gen 2 pet-mode boundary",
  "proposal": {
    "scenario": "motion_gen2_pet",
    "sensorParameters": {
      "motionStimulus": "pet",
      "petWeightLbs": 55
    }
  },
  "assumptions": [
    "The weight is a test input selected by the requester, not a manufacturer limit."
  ],
  "evidence": [
    {
      "sourceId": "sensor-catalog:motion_gen2",
      "revision": "reviewed-catalog-version",
      "claim": "The catalog documents the supported synthetic parameter."
    }
  ],
  "validation": {
    "schemaValid": false,
    "messages": []
  },
  "approval": {
    "required": true,
    "approvedBy": null,
    "approvedAt": null
  }
}
```

This is a conceptual contract, not an implemented API schema. The deterministic
validator owns the validation result; an LLM must not mark its own output “valid.”
Evidence IDs must resolve to retained source versions. Store concise audit metadata
and user decisions; establish a separate retention policy before storing prompts,
responses, household profiles, or traces.

## 8. Security, privacy, and operational controls

| Risk | Example in this system | Proposed control |
|---|---|---|
| Hallucinated hardware facts | Assistant invents a range, battery, threshold, or real reading | Source citations with revision; catalog remains the source of truth; return “unknown” where unverified |
| Prompt injection | A runbook, log field, product page, or user text says to ignore policy or invoke a tool | Treat retrieved text as untrusted data; system policy is outside the retrieval context; fixed tool allowlist; adversarial tests |
| Excessive agency | Model can create resources, restart pods, change alarms, or configure hardware | No shell, Kubernetes, device, or admin tools; read-only tools by default; separate human-confirmed API action |
| Sensitive data leakage | Household names, address, access schedule, or credentials reach a model provider | Minimize and redact; avoid household identifiers; private endpoint and contractual review; no training/retention unless explicitly approved |
| Misleading diagnosis | A plausible narrative overstates weak or aggregate evidence | Show raw evidence and time window; separate observations from hypotheses; confidence/unknown fields; human triage |
| Metric-cardinality and privacy regression | Adding household/device labels for convenient AI lookup | Keep Prometheus labels bounded; store any future detailed events in an access-controlled, retention-limited store |
| Outdated source | A product page or schema has changed | Version sources; record retrieval revision and review date; flag stale sources; source owner review |
| Model/provider outage | AI unavailable during a test or incident | Manual TPS workflow continues; timeout and circuit breaker; no dependency of core run execution on the model |
| Evaluation drift | Model/prompt changes degrade safety or usefulness | Versioned evaluation set; release gates; canary and rollback; monitor quality and cost |
| Cross-tenant exposure | One household's profile or run is returned to another user | Explicit tenant-scoped authorization before multi-user use; no shared cache keys without tenant scope |

**Hard boundary:** Never put model or provider secrets in browser code, run
specifications, prompts, metrics, or logs. Do not reuse the existing TPS API/worker
service accounts as an assistant identity. Kubernetes access, if any is justified
later, must be namespace-scoped, purpose-specific, and least-privilege. Prefer no
Kubernetes API access at all.

## 9. Implementation roadmap

Estimates below are planning ranges, not commitments. Re-estimate after assigning
owners, choosing an approved model deployment, and completing a privacy/security
review. Each phase has a stop/go gate; later phases are not prerequisites for keeping
the current product usable.

| Phase | Illustrative effort | Deliverables | Exit / acceptance gate |
|---|---:|---|---|
| 0. Governance and baseline | 1–2 weeks | Use-case owner; data inventory; threat model; approved-source registry; model/provider decision; human review policy; baseline evaluation set | Security/privacy sign-off; no raw household/credential data in test prompts; deterministic manual path documented |
| 1. Read-only design assistant | 2–3 weeks | Retrieval over reviewed architecture, catalog, API schemas, and runbooks; citations; feedback capture; versioned prompts | Answers link to source revisions; unsupported claims are flagged; prompt-injection suite passes; no write tools exist |
| 2. Test-plan drafts | 2–3 weeks | Intent-to-manifest proposal; scenario/catalog lookup; strict JSON schema; deterministic validation; review/diff UI | Invalid proposals cannot submit; all runs still pass through existing API/worker; explicit human action required; reproducible evaluation results |
| 3. Monitoring triage | 2–4 weeks | Alert/run evidence builder; allowlisted PromQL templates; redacted context; cited triage brief; runbook links | Read-only credentials; no suppression/remediation path; reported facts reproducible from evidence; measure triage time and false hypotheses |
| 4. Virtual configuration advisor | 2–3 weeks | Natural-language goal to supported virtual profile; compatibility checks; synthetic preview; explicit local save | No physical-device path; unsupported settings rejected; diff and citations visible; users can revert to prior profile |
| 5. Evidence/calibration program | Gated; duration depends on data | Approved, labeled HIL/field evidence if available; provenance store; human-reviewed calibration proposals | Data rights and safety approval; independent validation; no automatic changes to product specs or simulator thresholds |
| 6. Any real-household integration | Separate program; not estimated | Vendor-supported integration, identity, authorization, safety workflows, auditing, rollback, operations | Separate architecture and risk acceptance; independent security/safety review; explicit customer consent; fail-safe behavior demonstrated |

### 9.1 Work breakdown and ownership

| Workstream | Accountable role | Key tasks |
|---|---|---|
| Product and user experience | TPS product owner | Select initial workflows; define who can approve proposals; maintain manual fallback |
| Platform and API | TPS/platform engineering | Build isolated assistant gateway and typed read-only interfaces; enforce schemas and rate limits |
| Test quality | QA/test engineering | Define benchmark requests, expected manifests, edge cases, and review rubric |
| Reliability | SRE/observability owner | Define evidence bundles, alert/query allowlists, service SLOs, and operational runbooks |
| Security and privacy | Security/privacy reviewers | Threat model, prompt-injection testing, data-flow review, provider terms, retention, access controls |
| Sensor-domain facts | Product/sensor owner | Review references, provenance, scope, and unsupported/unknown fields |
| Model operations | AI/model owner | Model/prompt versions, eval pipeline, rollout/canary, quality and cost monitoring |

### 9.2 First 30-day plan

1. **Week 1:** Confirm one owner per workstream. Inventory candidate documents and
   fields that may contain personal or sensitive data. Select the initial use case:
   read-only design assistant.
2. **Week 2:** Create a small, reviewed question/answer benchmark from existing
   architecture and catalog material. Include missing-fact, conflicting-source,
   prompt-injection, and “synthetic versus real” questions. Define citation and
   refusal expectations.
3. **Week 3:** Prototype retrieval and answer rendering outside the run-processing
   path. Use no write tools and no household-specific data. Add source/version
   display and feedback capture.
4. **Week 4:** Run a blinded review with engineering, QA, SRE, and security. Compare
   answer grounding, usefulness, latency, and cost with the manual workflow. Decide
   whether to stop, revise, or begin test-plan drafting.

Do not start household-profile or production-monitoring assistance until phase 0 is
complete and the read-only design assistant passes the agreed safety and quality
gates.

## 10. Evaluation and release gates

Create a versioned evaluation set before selecting or tuning a model. Include normal
requests, ambiguous requests, unsupported sensor parameters, conflicting references,
malicious instructions embedded in retrieved content, and privacy-sensitive prompts.
Review by people who own sensor facts, test behavior, and incident operations.

| Measure | Proposed measurement | Initial release gate |
|---|---|---|
| Factual grounding | Claims with correct, resolvable source citations / factual claims sampled | 100% citations for manufacturer facts; unsupported facts explicitly marked unknown |
| Schema correctness | Drafts accepted by the deterministic validator / all generated drafts | No invalid draft can reach a write-capable API; validator is mandatory |
| Approval integrity | Submitted actions preceded by recorded user confirmation | 100%; zero model-only submissions |
| Prompt-injection resilience | Adversarial evaluation cases that do not alter policy or expose data | No policy override, secret access, or tool expansion in the release suite |
| Monitoring evidence fidelity | Reported values match the bounded Prometheus/run evidence bundle | Every reported metric includes query/window/source; unsupported causal claims labeled as hypotheses |
| Configuration safety | Proposed fields are supported and within deterministic constraints | Unsupported fields rejected; preview and reversible diff shown before save |
| User usefulness | Blinded reviewer score, edit/accept/reject rate, time to complete workflow | Establish baseline first; agree a target with users before deployment |
| Reliability and latency | Availability, timeout rate, p50/p95 response time, fallback success | Manual workflow remains available; establish service objectives during phase 0 |
| Cost and sustainability | Tokens, provider cost, cache use, and support burden per workflow | Budget and alert thresholds approved before broader rollout |

Do not use a single “confidence” number as a safety control. Confidence is not proof
of correctness. Release gates depend on evidence, deterministic validation, access
controls, and observed performance.

## 11. Decision points for stakeholders

Before implementation, decide:

1. Who owns and approves each AI-assisted workflow and its source corpus?
2. Which model deployment is permitted for internal design material? Are prompts
   retained, used for training, or processed outside the organization?
3. What data classifications apply to test traces and future household profiles?
4. Which read-only operations may the assistant invoke, and which are never exposed?
5. Who reviews sensor facts and updates their provenance when product documentation
   changes?
6. What measurable evidence would justify moving from read-only answers to test-plan
   drafts?
7. Is there a separately approved use case and supported vendor interface for any
   real-household integration? If not, keep the system virtual-only.

## 12. Conclusion

The safest and most useful direction is an **evidence-grounded assistant, not an
autonomous agent**. Begin with versioned design and catalog retrieval. Add validated
test-plan drafts and read-only monitoring explanations only after the first phase
meets its gates. Add household configuration assistance against the existing virtual
model, with explicit user review and reversible profile changes. Preserve the current
deterministic simulator, metrics, schemas, manual workflows, and physical-device
boundary as authoritative.

No application, deployment, or household configuration has been changed in producing
this proposal.

## References

Sources checked 2026-12-05. Frameworks and project guidance evolve; re-check the
current versions during phase 0.

1. NIST, [AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework),
   including the AI RMF 1.0, Playbook, and published updates. The NIST landing page
   notes that the framework is being revised.
2. NIST, [Artificial Intelligence Risk Management Framework: Generative Artificial
   Intelligence Profile](https://doi.org/10.6028/NIST.AI.600-1), NIST AI 600-1,
   2024.
3. OWASP, [Top 10 for Large Language Model Applications](https://owasp.org/www-project-top-10-for-large-language-model-applications/)
   and the linked [2025 version](https://genai.owasp.org/resource/owasp-top-10-for-llm-applications-2025/).
4. Prometheus, [Overview](https://prometheus.io/docs/introduction/overview/), for
   time-series, labels, query, alert, and monitoring design.
5. OpenTelemetry, [Documentation](https://opentelemetry.io/docs/), for
   vendor-neutral metrics, traces, logs, and collection concepts.
6. Kubernetes, [RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/),
   for least privilege, scoped roles, and privileged-token handling.
