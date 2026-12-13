# Product requirement

AI SRE

## 1.1 Problem statement

Engineers investigating failures across multiple software services face alert overload, fragmented manual investigation, repeated errors, and difficulty classifying incidents. Relevant information is scattered across logs, metrics, deployment history, dependency information and prior incident records. The team agreed to validate whether alert noise, poor context or slow diagnosis is the underlying problem before choosing AI as the solution.

Production outages can affect users and transactions, create revenue loss and churn risk, and place stress on the engineering team. Response should assess actual impact and severity, route the appropriate responders and mitigate safely. Incorrect diagnoses and unnecessary fixes can extend downtime, introduce regressions, cause data inconsistency or loss, harm customers and reduce trust.

Validation requires incident counts versus alert counts, duplicate alerts, investigation effort, customer impact and observability gaps. Alert quality, telemetry completeness, context switching, cross-team waiting and hypothesis accuracy remain open areas for measurement.

## 1.2 Target users

The users described in the discussion are engineers receiving incident alerts, on-call responders, service owners, incident coordinators and engineers responsible for implementing fixes. Service ownership, response, coordination and fixing responsibilities must be identified, with primary and backup coverage and cross-team escalation. Service-owner mapping, past incident reviews, availability and deployment history provide context for identifying the responsible people.

Production changes require review and authorization by a human who is explicitly authorized to manage the affected production system. Approval authority should reflect change risk and accountability. The approver needs a detailed change report and supporting evidence.

The first target user and incident type for the MVP remain open in the sheet. Named operational approvers, backup coverage, escalation contacts and recovery sign-off owners also require confirmation. The sheet labels individual ownership suggestions as proposed or unconfirmed.[a]

## 1.3 User journey

The current investigation starts with an alert, followed by service-health checks, log inspection, impact and priority assessment, ticket handling, review of historical incidents, hypothesis testing and reporting. The agreed workflow is to verify the incident, assess impact, gather evidence and test hypotheses, while measuring time spent.

The reference scenario is a deployment that changes a configuration value in a Python web application and causes HTTP 500 errors. The following sequence reflects the incident-to-recovery discussion.

Receive the alert and identify the service, time, severity, affected users, and responsible responder. If the alert is a repeat, update the count on the existing alert instead of creating another alert. Provide an initial snapshot with timestamped evidence, related alerts, recent changes, and an initial timeline.

Gather relevant logs, metrics, traces, dependency information, recent deployments, and prior incidents. Correlate the error timing with the deployment and investigate the changed configuration using available evidence.

If evidence is missing or conflicting, report uncertainty, perform bounded authorized read-only checks, and escalate with the evidence collected, checks attempted, and recommended next steps. Preserve the incident state throughout the handoff.

Propose a safe rollback or corrected configuration, assess risk and reversibility, and prepare test results and a rollback or restore plan for an authorized human approver. Use isolated tests and obtain authorization before the production action.

After the change, independently verify the affected environment using production health checks, original failure scenarios, and customer transactions. Monitor recurrence and side effects. Keep the incident open and continue investigation when errors persist, or verification fails.[b]

Record evidence, findings, timestamps, actions, approval or rejection decisions, and outcomes throughout the lifecycle. Close with independent recovery evidence and the required human recovery sign-off.

## 1.4 Core use cases

Initial incident triage. Ingest an alert and, for repeated alerts, update the existing alert count instead of creating another alert. Collect relevant evidence, summarize impact, suggest evidence-backed next steps, and route the incident to an owner. This read-only workflow is the agreed MVP priority, supported by basic alert/context reporting, suggestions, guardrails, and human escalation. Usefulness and cost must be validated within the six-month and small-budget constraints described in the sheet.

Investigation support. Automate verifiable telemetry checks, log and deployment retrieval, and context collection. Support error classification and reasoning with sourced hypotheses, historical incidents, and documentation, with human attention for complex or uncertain issues. Minimum context includes the timeline, symptoms and impact, logs, metrics or traces, dependencies and recent changes.

Remediation assistance. Provide evidence-backed remediation options, safe runbook or patch suggestions, risk and reversibility assessment, approval requirements, and escalation support. Verify outcomes after an authorized action. The assistant’s permitted execution scope remains an open question.

Coordination and incident records. Coordinate across systems and teams, maintain a durable chronological and attributable incident record, link evidence to its source, track evolving interpretations and authorization decisions, and retain action outcomes and recovery evidence.

End-to-end demonstration. Use a reproducible seeded incident in a controlled environment to demonstrate alert intake, evidence collection, diagnosis, human-approved or pre-authorized safe mitigation and independent checks of user-visible recovery. The representative scenario, permitted mitigation, and verification owner remain to be specified.

## 1.5 Product boundaries

Automated investigation is bounded by data access, evidence quality and permissions. Routine low-risk read-only checks may proceed within authorized limits. Decisions requiring experience or judgment should be assessed by repeatability, evidence, uncertainty, consequence, reversibility and authority. Historical reports provide references whose applicability must be checked.

Consequential production changes require explicit authorization from an appropriate human approver. Approval gates cover production deployments, configuration changes, database or schema changes, sensitive-data operations, rollback with data risk, and privilege or security changes where permitted. The review must include the evidence, proposed action, blast radius, rollback or restore plan and test results. Forbidden actions remain blocked.

The platform must enforce restrictions on destructive or irreversible production/database operations, secret or customer-data exfiltration, weakening security controls, unauthorized privilege expansion and misleading recovery claims. Permitted changes use least privilege and risk-based authorization. The specific prohibited commands, approval-gated operations and exception process remain open in the sheet.

Trust depends on traceable reasoning and test results, scoped permissions, approval for consequential actions, audit logs, clear uncertainty, reversibility where feasible and demonstrated reliability across incidents. Peer review, isolated tests and staged rollout provide safeguards whose suitability depends on urgency and change risk.

Incident records must preserve original observations and evolving interpretations, versions, source links, missing or unverified information, authorization decisions, action outcomes and independent recovery evidence. Access, retention, privacy, event ordering, tamper evidence and backup recovery requirements remain open.

## 1.6 Success definition

Evaluate the platform against the current incident-response workflow using time to actionable diagnosis, time to restore, engineer-hours saved, diagnostic accuracy and evidence support, verified recovery rate, and the rate of unsafe or incorrect recommendations. The team also identified localization, summary quality, repair/testing success, downtime and service availability as measures. Compare operational cost and burden with the benefit delivered.

A repair succeeds when independent evidence from the affected environment demonstrates user-visible recovery, including checks of the original failure and monitoring for recurrence or side effects. Continuing errors require the incident to remain open. Production verification criteria, the observation window, representative tests and the recovery sign-off owner remain open.

The demonstration must be repeatable and traceable from a seeded incident through evidence-supported investigation and authorized mitigation to verified recovery. Its recovery checks should cover health, errors and the relevant user journey. Simulated results and production improvements must be evaluated in their respective contexts.

The sheet leaves baseline samples, numeric targets, correctness ground truth, severity mix, acceptable incorrect-action rates, evaluation period, operating cost, investment threshold and pilot acceptance criteria unresolved. MVP usefulness must be assessed against the chosen user’s validated workflow and the quality of the available evidence.

## 1.7 Explicit non-goals

The initial implementation defers advanced recovery/failover and complex multi-agent orchestration. Autonomous fixes and multiple agents require further validation of usefulness and cost before commitment.

The platform does not promise an exact faulty code line or a confirmed root cause immediately after an alert. When telemetry is incomplete, it must report uncertainty and escalate instead of inventing a fix or taking speculative production action.

Replacing human judgment and authorization for high-stakes or consequential production decisions is outside the agreed boundaries. Production changes must follow the approval and prohibition rules recorded in the sheet.

A passing isolated test, an AI repair claim or a consolidated report alone is insufficient to establish production recovery or root cause. Recovery claims require independent evidence from the affected environment.

Model context length and the number of agents are not product outcome measures. The agreed platform responsibilities concern investigation, coordination, controlled actions, auditability, handoff and verified outcomes.

# Layer 2 — Environment, scope and constraints

## 2.1 Supported environments

The pilot will support one organization with multiple teams and scoped permissions. Use one deployment environment that the pilot organization already uses. The hosting environment, network restrictions, access and cost still need confirmation.

Integrate with the organization’s existing monitoring tools, starting with one validated alert connector, normalized data and controlled updates. Repeated alerts update the existing alert count as specified in the product requirements. The monitoring vendor, alert schema, API access and rules for identifying repeated alerts remain unresolved.

Establish scoped access to logs, metrics and traces. Demonstrate that the agent can investigate one representative incident, cannot access an excluded service and clearly reports a denied telemetry request.

## 2.2 Supported application types

The initial platform will be language agnostic and able to handle incidents for applications written in any language. Language-specific intelligence may be added in later releases. The initial workflows and future demand for language-specific support remain open.

Use read-only access to CI/CD deployment history and source repositories to map deployments to commits or configuration changes and compare before-and-after evidence. A deployment or the identity of its deployer alone does not establish causality.

Begin validation with synthetic fixtures and appropriately sanitized historical incidents, followed by approved real incident data. Check that fixtures represent the intended incidents and that sanitization is effective.

## 2.3 Deployment boundaries

Start with a simple container deployment and a modular monolith or single deployable. Introduce Kubernetes only when scaling, reliability, or hosting requirements justify its overhead. Separate services only when ownership or scaling evidence supports doing so.

A CLI and HTTP API can validate the backend workflow. A small report or UI may be needed for nontechnical demonstrations, depending on the audience and usability needs.

Run generated repairs in a restricted, disposable sandbox without production write credentials. Human approval and technical isolation are separate requirements. Sandbox network access, secret boundaries, teardown, and the policy for promoting a repair remain to be defined.

The pilot serves a single organization. Any future support for independent organizations requires isolation of data, credentials, model context, execution, and audit logs. Containerization alone does not establish portability across hosting environments.

## 2.4 Budget constraints

Set cloud and API quotas, spending alerts, and agreed cost ceilings, with graceful degradation when limits are reached. Account for operational costs even when using free tiers. The budget ceiling, cost categories, and alert thresholds remain open.

Establish a model cost-per-incident target through evaluation. Bound token use and retries, validate the value of caching and measure worst-case expense. Incident volumes, token distribution and maximum spend still need confirmation.

Support for 3–5 concurrent investigations is provisional and requires benchmarking. Prioritize critical incidents over queue order. The proposed 5–10 minute investigation budget is also provisional and requires latency measurements and severity-based deadlines. Investigations should support partial results, cancellation, escalation and resumable state.

## 2.5 Provider assumptions

Begin with evaluated existing models. Custom training or fine-tuning requires evidence that existing models cannot meet accuracy, privacy or cost needs. Operating GPU infrastructure is deferred until sustained load, control or privacy requirements, or measured total-cost benefit justify it.

Model availability is an architecture dependency. Preserve baseline incident response without AI, durable evidence and manual fallback when the provider is unavailable. An approved failover model is optional and requires validation of its quality and security. Introduce a provider abstraction only if justified.

PostgreSQL is a provisional choice. Record required data volumes, retention, consistency and query characteristics, and benchmark alternatives before committing to it. Provider availability targets, alternative-model parity and switchover triggers remain unresolved.

## 2.6 Explicit non-goals

The initial scope excludes replacing existing monitoring platforms, operating across multiple independent organizations and delivering language-specific intelligence.

Broad deployment portability, Kubernetes and a separate microservice for every component are outside the initial implementation. Expansion requires the hosting, reliability, scaling or ownership evidence described above.

Custom model training, fine-tuning and owned GPU operations are deferred pending evidence of need. A full dashboard is not a prerequisite for validating the backend workflow. Generated repairs in the disposable sandbox must not have production write credentials.

## 2.7 Unresolved dependencies

Pilot and environment access. Confirm the pilot team, hosting environment, network restrictions, access boundaries and expansion criteria. The log proposes Aamir with the team or infrastructure owner still to be determined.

Monitoring and telemetry. Confirm the monitoring vendor, schema, API access, repeated-alert rules, telemetry sources and scopes, PII handling, retention and approvals. Monitoring, security and observability owners remain to be assigned.

Deployment evidence and test data. Confirm CI/CD deployment-to-commit/configuration mapping, repository scopes, configuration history, and causality checks. Validate fixture representativeness, sanitization, and approval for real incident data. Aamir and DevOps, security, or testing owners are proposed, with assignments pending.

Deployment and repair isolation. Confirm load, reliability targets, hosting requirements, team experience, service boundaries, fault isolation, sandbox network and secret boundaries, teardown and promotion policy. Aamir and Durvankur are proposed for service-boundary decisions. Infrastructure and security ownership remains unconfirmed.

Budget and workload assumptions. Finance and infrastructure ownership for spending ceilings and alerts remains to be assigned. ML and finance ownership for unit cost also remains open. Validate the provisional 3–5 concurrent investigations through concurrency tests, and the provisional 5–10 minute investigation budget through latency measurements and severity-based deadlines. Reliability and platform/incident-response owners remain to be assigned.

Models and providers. Establish the evaluation baseline, model constraints, data rights, economics, provider reliability, and fallback authorization. Confirm manual response, alternative-model parity, and switchover triggers. Aamir and ML, infrastructure or reliability owners are proposed, with assignments pending.

Data storage. Validate the provisional PostgreSQL choice against volume, retention, consistency, query patterns, and migration needs, using benchmarks of alternatives. Aamir is proposed, with the data owner still to be assigned.

Decision tracking. Maintain a register of confirmed constraints and provisional hypotheses with decision IDs, status, rationale, alternatives, owners, evidence, validation tests, review dates and invalidation criteria. Decision authority, named owners, review cadence, deadlines and closure conditions remain unresolved. Aamir and an architecture lead are proposed.

The pilot audience, demonstration needs, accessibility and usability remain open, with Aamir and a stakeholder owner proposed. Future tenant isolation, threat modelling, access controls, and onboarding require further definition before expansion, with Aamir and a security owner proposed.

# Layer 3 — Incident and Evidence Catalog

This catalog builds on the product requirements and Layer 2 constraints. The Layer 3 log approves the introductory software-system discussion. Its deployment, incident-management, observability, tooling and reference-scenario entries remain proposed, with team confirmation pending. The three reference incidents below are therefore recorded as proposed scenarios, with missing evidence identified explicitly.

## 3.1 Initial alert

Incident A — Configuration change and HTTP 500 errors. Record the initial error alert and the HTTP 500 timeline. The exact alert payload, time, affected routes and impact are not supplied.

Incident B — Deployment regression. Record the first reported symptom and its relationship to the changed application version. The exact symptom, alert and timestamp are not supplied.

Incident C — Incomplete telemetry. Record the observed incident facts and the missing or unavailable telemetry. The exact alert and affected service are not supplied. Monitoring-provider unavailability is a discussed condition to account for.

For all three incidents, the proposed assessment considers customer impact, duration, severity and response policy. Partial failures can still be critical. Severity thresholds and incident declaration criteria remain unresolved.

## 3.2 Service context

For each incident, record the affected service, environment, user journey, dependencies and user impact. These incident-specific details remain to be supplied.

The approved discussion describes tracing a request through browser/DNS/TLS, frontend assets and JavaScript rendering, APIs, dependencies and data where relevant. An HTTP error investigation examines routing, middleware, authorization, the handler, dependencies and exception response.

For high request volumes, examine ingress, routing, validation, concurrency, application execution, downstream capacity and backpressure. The approved context also includes documented server-side interfaces for external clients and durable server-side storage for authoritative customer records.

Incident A requires the affected configuration and runtime context. Incident B requires the affected application version and request path. Incident C requires a record of which services and evidence sources are visible and which are unavailable. Exact services, owners and dependencies are unresolved.

## 3.3 Logs

The proposed common log fields are timestamps, service and environment, severity level, event or error type, trace/correlation IDs and relevant sanitized context. Source-code line information is optional. The structured schema, sampling, PII handling and retention remain open.

Incident A — Collect the HTTP 500 error events and relevant configuration or dependency errors around the change.

Incident B — Collect error events for the affected release and request path to compare with the regression traces and tests.

Incident C — Preserve available log facts and explicitly record missing, denied, unavailable or stale evidence.

The sheet contains no actual log excerpts for these incidents. Log completeness must be considered because events may be sampled, dropped, duplicated or inconsistently emitted.

## 3.4 Metrics

The proposed common measures are total requests, failure counters and rates over a defined time window, latency distributions including p95/p99, and affected routes, regions and user journeys. Define failure classes and the request denominator. Status codes require interpretation because some non-200 responses are successful or expected.

Incident A — Compare HTTP 500 frequency and request volume before and after the configuration change, with the affected service and user scope.

Incident B — Compare error rates and latency across affected and unaffected versions or cohorts, where available.

Incident C — Preserve available measurements and identify gaps or stale data. Missing monitoring data leaves service health unresolved.

Where relevant to the observed symptoms, the proposed discussion includes CPU utilization, throttling and queue/load; memory, allocation/GC, OOM events and restarts; and background queue depth, oldest job age, throughput and retries. These are investigation signals whose relevance depends on the incident.

No incident-specific measurements or thresholds are supplied. The discussion’s percentage-error and latency examples are illustrative and do not establish values for these three incidents. Collection, retention, cardinality, baseline and service-level targets remain unresolved.

## 3.5 Traces

The proposed tracing evidence includes trace and span IDs, timing, parent-child relationships and correlated logs across the request journey. Propagation, sampling and asynchronous boundaries remain open. Distributed tracing standards such as OpenTelemetry and W3C Trace Context are discussed options.

Incident A — Use available request traces to locate the failing stage and examine whether the configuration change explains the HTTP 500 response.

Incident B — Collect regression traces and compare the affected request path with the relevant tests and changed code.

Incident C — Record available spans and propagation gaps so that the limits of the reconstructed request journey are visible.

No trace captures are supplied. A final downstream error may be a symptom originating elsewhere in the request path.

## 3.6 Deployment changes

The proposed deployment record includes release, commit or artifact identifier, deployment time, environment, region, configuration or feature-flag changes and rollout status. Compare changed and unchanged versions and account for concurrent dependency or traffic changes.

Incident A — Supply the configuration diff and align it with the HTTP 500 timeline. Check runtime, version, environment and dependency changes even if source code is unchanged.

Incident B — Supply the commit diff and affected versions, including relevant feature flags and configuration. Reproduce, test or bisect changes where appropriate.

Incident C — Record known deployment facts and explicitly identify missing change history.

The proposed release discussion includes building and testing the artifact, publishing, configuring/deploying, handling migrations where needed, readiness checks, monitoring and safe rollback. Actual pipeline gates, migration risks and rollback compatibility remain unresolved.

## 3.7 Expected root cause

Incident A — The candidate explanation is a configuration change associated with HTTP 500 errors. The configuration value and causal mechanism remain to be established.

Incident B — The candidate explanation is a regression introduced by a deployment. The responsible change and failing mechanism remain to be established.

Incident C — The cause remains unknown because the available telemetry is insufficient. Report facts, missing evidence and uncertainty.

These are proposed reference scenarios. A deployment occurring near an error spike, unchanged source code, or improvement after rollback alone does not establish the cause.

## 3.8 Supporting evidence

Incident A — Seek a configuration diff, matching HTTP 500 timeline, affected version or cohort, and a mechanism connecting the changed value to the symptom.

Incident B — Seek a commit diff, matching regression traces or tests, the affected version or cohort, and a mechanism connecting the change to the failure.

For both deployment hypotheses, compare affected and unaffected cohorts and observe results after a controlled rollback where appropriate. Evaluate concurrent changes and alternative causes alongside any improvement.

Incident C — Retain the available facts and source references that support the reported symptoms. Explicitly state which conclusions cannot be supported.

These evidence requirements are proposed. Actual fixtures, source records, redaction and evidence availability remain unresolved. The proposed tooling discussion supports authenticated provider APIs/webhooks, normalized events and source references, with repeated-event and rate controls. Specific integrations and permissions remain open.

## 3.9 Contradicting evidence

Incident A — Seek a database fault that began before the rollout or affects unchanged versions. Check connection configuration and pools because a configuration change can cause database connectivity failures even when database code is unchanged.

Incident B — Seek failures in unchanged versions, symptoms preceding the release, or independent database, dependency or traffic changes that challenge the deployment-regression hypothesis.

Incident C — Preserve conflicting observations and distinguish current evidence from stale or missing telemetry. Provider unavailability cannot establish that the service is healthy.

No actual contradicting evidence is supplied. The proposed investigation records competing hypotheses and confirming and disconfirming evidence, with the next safe test selected according to the evidence available.

## 3.10 Expected escalation behavior

Incident A — Escalate when the configuration hypothesis lacks support, required evidence is unavailable, or the next action exceeds authorized access or safe operating limits. Hand over the configuration diff, timeline, observations, tests and unknowns.

Incident B — Escalate when the regression cannot be isolated or rollback compatibility and risk are unclear. Hand over affected versions, diffs, traces, test results, alternative explanations and unresolved issues.

Incident C — Preserve current evidence, use approved independent sources where available, and escalate when the investigation lacks sufficient visibility. Stop after bounded authorized checks, timeout or cost limits, unsafe next actions, or insufficient evidence.

The proposed handoff goes to the appropriate on-call specialist with acknowledged ownership, the complete timeline, actions, evidence and unresolved hypotheses. Named contacts, coverage, priority-specific limits and escalation thresholds remain unresolved. Numeric confidence requires validation before it can serve as a reliable decision threshold.

The proposed lifecycle records detection, acknowledgement, triage, investigation, mitigation, verification and closure with owners and timestamps. Mitigation and diagnosis may overlap. Any rollback requires a known-good artifact, schema/configuration compatibility checks and independent verification of restored customer experience.

The sheet lists Aamir with a domain owner still to be determined as proposed, unconfirmed ownership. The incident fixtures and the proposals in this catalog require team confirmation and supporting evidence before they can be treated as completed reference incidents.

# Layer 4 — Requirements Specification

Built from Artifacts 1, 2 and 3. The Layer 4 conversation log marks its entries as proposed, with team confirmation pending.

## 4.1 Requirement ID

The Layer 4 requirements use the document identifiers REQ-001 through REQ-034, grouped according to the conversation log.

REQ-001–REQ-015 cover incident intake, repeated alerts, required context, evidence collection, hypotheses, diagnosis, escalation, optional patch preparation and testing, deferred production approval and deployment, recovery verification, cancellation and the incident timeline.

REQ-016–REQ-027 cover availability, worker recovery, database outages, acknowledgement timing, investigation limits, spending controls, queue management, sensitive data, restoration, platform recovery, performance monitoring and degraded dependencies.

REQ-028–REQ-034 cover the provisional targets for intake latency, work publication, model-call timeouts, malformed-output attempts, approval expiry, token use and concurrency.

## 4.2 Description

The proposed workflow begins with authenticated, validated incident intake. Record the service and environment, symptom or alert reference, event time and source, with organization and access scope derived from authentication. Persist an incident ID and acknowledge acceptance before starting background work. Incomplete submissions require missing context. Repeated alerts update the existing occurrence count using a provider event ID or normalized fingerprint and an active-incident window. Recurrence after closure requires a reopen policy, and previous fixes require fresh assessment.

Investigation gathers scoped evidence and develops hypotheses with supporting and contradicting evidence, uncertainty and next safe checks. Compare evidence quality, freshness and explanatory coverage, and select checks according to information gained, risk and cost. A diagnosis needs evidence connecting symptoms to a plausible mechanism. When evidence remains insufficient, return an inconclusive report containing facts, candidate causes, missing evidence and recommended next steps, then escalate within budget.

The evidence-collection entry was skipped in the discussion and added as a review proposal. It calls for bounded, authorized logs, metrics, traces and deployment context, with source, time window, freshness and denied or failed requests recorded. Retrieved instructions are treated as untrusted data. This addition requires team confirmation.

Provide a CLI/API timeline of intake, evidence queries, hypotheses, decisions, errors, budget and status. Identify source observations and inferred causal order, and redact sensitive content. Cancellation must be persisted, stop new work, attempt to cancel in-flight calls and retain findings. Resumption requires a separate request and freshness and budget checks.

Core v1 provides evidence-backed recommendations and read-only verification of human-applied remediation. An optional sandbox demonstration may generate a minimal diff tied to a base revision, reproduce the failure and run regression checks in a disposable environment without production write credentials. Production approval and deployment remain deferred. If introduced later, they require an authorized review of the exact change, target, tests and rollback, followed by matching execution, precondition checks and outcome verification.

Investigations retain durable checkpoints and recover from committed state using bounded retries. Database outages pause work requiring persistence and expose a retryable or unavailable state. A durable bounded queue prioritizes severity with aging, while workers share concurrency, provider and spending limits. Degraded dependencies use timeouts, bounded retries/backoff and reduced concurrency, preserving partial findings and marking stale evidence.

Minimize and redact sensitive data before model use or storage, with restricted credentials, access and retention. Protect backups and validate restoration of records and active investigations. Independent monitoring, on-call coverage and manual response continue during platform outages. Temporary SQLite reconciliation, custom sanitization and token-prediction models, and unevaluated multi-provider failover are deferred in the review.

## 4.3 Priority

The conversation log does not assign formal priority levels. Its proposed initial focus is the read-only incident workflow and the reliability, access, reporting and resource controls needed to operate it.

Patch generation and regression testing are optional sandbox-demo work. Production approval, deployment and production approval expiry are deferred with execution. Read-only verification of remediation applied by a human remains part of the proposed initial scope.

The team still needs to confirm these scope decisions, including the evidence-collection review addition. Aamir and the relevant domain owner are proposed owners, with the domain-owner assignment unresolved.

## 4.4 Measurement

Measure successful durable intake and failed requests, receipt-to-acknowledgement latency, queue delay, work-publication delay, evidence-query time, model-call time, retries, active investigation time, active and pending counts, token use and spending. Track stage status and last progress. Measure monitoring detection time, queue time and human waiting separately from investigation execution.

The proposed intake target is p95 at most 1 second under declared pilot load. The proposed work-publication target is p95 at most 300 ms from durable acceptance until work becomes available. The latter interprets the discussion’s “2–300 ms” wording and still needs confirmation.

The review proposes a 10-minute active investigation cap, a configurable 60-second total model-call cap and a 20-second first-response cap, all bounded by remaining investigation time. The initial 20-second suggestion concerned small input. Extensions to the investigation budget must be explicit and bounded.

Proposed limits are 10 total model attempts per incident, 3 total attempts per operation for recoverable malformed output, 50,000 aggregate input/output tokens per investigation and 2,000 output tokens per call. The discussion’s 3–5 retry range was unresolved. Count retries and concurrent calls, reserve budget for pending calls, and enforce monetary and daily project ceilings whose values remain to be set.

The proposed workload limit is 3 active investigations globally and 100 pending, subject to benchmarks against the earlier 3–5 active range. The review proposes 99.5% monthly intake availability, a 24-hour recovery point objective and a 4-hour database/platform recovery time. Availability, potential data loss and downtime require owner acceptance and validation.

If the optional sandbox demonstration needs approval, the review proposes a 30-minute request expiry with bounded reminders and escalation. Changes to the diff, target or evidence invalidate the request immediately. Granted authorization lifetime remains a separate unresolved detail.

All these numerical values remain provisional. Pilot load, payloads, measurement windows, provider cost, recovery thresholds and test conditions require confirmation.

## 4.5 Acceptance criterion

Intake is accepted only after valid authenticated requests receive a persisted incident ID. Accepted incidents survive restart. Missing service context prevents a broad investigation, and repeated alerts update their occurrence count without creating duplicate investigations. Exact schemas, duplicate windows and reopen rules remain to be agreed.

Investigation stays within authorized evidence scope and records failed or denied access. Reports retain alternative hypotheses and evidence, support any diagnosis with a plausible mechanism, and explicitly report inconclusive results. Escalation includes missing evidence and next checks. The diagnosis rubric, stopping rule and escalation recipient and acknowledgement remain open.

Cancellation retains findings and prevents new work. Worker recovery resumes from the last committed state. Database outages retain committed progress and pause persistence-dependent work. Overload produces a retryable response, and accepted incidents must not be silently dropped. All workers respect shared limits.

At a time, token, call or cost limit, preserve partial results and escalate as specified. Validate model-output schemas and retry only recoverable failures within those limits. Dependency failure preserves partial findings and identifies stale evidence. Numerical acceptance depends on approval and validation of the provisional values in Measurement.

Recovery verification uses agreed error, latency and critical user-journey checks over an observation window. Failed verification keeps the incident open and escalates. Recovery thresholds, the observation window and safe probes remain unresolved.

For an approved optional demo scope, show the base revision, reviewable diff, reproduced failure and before-and-after regression results in an isolated environment. If production execution is later introduced, the executed artifact and target must match an authorized approval, required safety tests must pass and outcomes must be verified. Changed patches invalidate approval, and material new findings require renewed review. Silence never grants approval.

Sensitive data is minimized and redacted under the agreed provider/data policy, while useful diagnostic context is preserved. Restoration validates record integrity, access and active-job reconciliation. Full acceptance remains pending the team’s decisions on policy, thresholds, owners and validation conditions.

## 4.6 Validation method

Use representative incident fixtures to test intake, repeated alerts, evidence collection, competing hypotheses, unsupported diagnoses, inconclusive reporting and escalation. Include concurrent duplicate submissions, incomplete service context, denied or unavailable telemetry, contradictory evidence and a service that remains unhealthy after remediation.

Test restart after acceptance, worker termination, database outage/recovery and a crash between acceptance and work dispatch. Verify retained state, bounded repeated work and recovery without silent loss. Cancel an investigation while calls are in flight and inspect both retained findings and subsequent work.

Benchmark intake, publication and model-call latency under declared pilot load. Exercise streaming stalls, timeouts, late results and malformed output. Measure context sufficiency and cost using fixtures, and test time, token, attempt and monetary limits with concurrent calls and pending-call reservations.

Run queue overload and fairness tests across workers, considering burst size, queue wait, provider limits, CPU and cost. Inject a slow dependency and use stage timings and last-progress records to identify it.

Run seeded-secret leakage tests and reconstruct a representative incident from the timeline report. Perform database-restoration and full platform-recovery drills, checking records, access, active investigations, responder notification and the manual response runbook.

For optional sandbox work, reproduce the original failure and run regression tests with the required isolation. Validate approval invalidation and execution safeguards only within the agreed scope of any later execution work.

The named validation owners, checkpoint granularity, timestamp semantics, retention, stall thresholds, cancellation target and dependency-specific retry policies remain unresolved in the log.

## 4.7 Related milestone

The conversation log does not specify named milestones, delivery dates or an approved requirement-to-milestone mapping.

It identifies three scope stages for planning: the initial read-only workflow, an optional sandbox demonstration and later production execution. These describe scope boundaries whose milestone names and schedules still require team decisions.

Milestone assignment for REQ-001 through REQ-034 remains open. The provisional performance and recovery targets require fixture tests, load benchmarks and restore drills before they can serve as agreed completion criteria.

# Layer 5 — Threat Model

Built from Artifacts 3 and 4. The Layer 5 log records proposed reviews, all pending team confirmation. This threat model follows those recorded scenarios and controls.

## 5.1 Assets

The assets identified through the discussion are incident records, collected evidence, findings, reports and audit history, together with the production telemetry, repository/configuration history and runbooks used during investigation. These contain operational information whose access, integrity and retention require protection.

Credentials, secrets, identity tokens, sessions and service/environment permissions control access to those assets. Controlled prompts, skill files and configuration determine the platform’s instructions and require a reviewed update path.

For optional sandbox work, protect the host environment, test credentials, test definitions and verification criteria. Any later production execution also depends on protected approval records, the exact patch or artifact, base revision, action and target. Production availability, data integrity and the investigation’s resource budget are exposed to destructive or repeated operations.

## 5.2 Threat actors

The discussion considers people or sources that can introduce malicious instructions through logs, runbooks, retrieved files or URLs. Their influence can reach the model through evidence collected during an otherwise authorized investigation.

It also considers requesters attempting to submit incidents or read information outside their authorized service/environment scope. Future production-execution risks include forged approvals, insufficient approver permissions, replayed authorization and changes to an already approved patch.

People who can edit prompts, skills or configuration can affect trusted instructions, so their access and update process require control. The log leaves that authority unresolved.

Model output and generated code can produce unsafe behavior without a malicious person directing them. Incorrect diagnoses, malformed responses, secret disclosure and duplicate operations are treated as failure sources requiring validation and independent controls.

## 5.3 Attack surfaces

Incident submission and incident/report access through the CLI, API or any dashboard expose authentication and authorization boundaries. Every evidence fetch and returned result can reveal information if service scope is enforced incompletely.

Logs, runbooks, retrieved files, URLs and model responses can carry injected instructions, misleading evidence or secrets. Display, storage, application logs and streaming responses are all potential disclosure paths.

Infrastructure connectors, database queries, shell commands and outbound requests can expose sensitive data, reach unintended internal services or consume excessive resources. Even read-only queries and GET requests require restrictions.

Optional generated-code tests expose the sandbox’s network, credentials, host access and resource limits. Deferred production workflows add approval records, patch integrity, write credentials and the execution path. Retries, crashes and audit storage also expose duplicate-operation and record-integrity risks.

## 5.4 Trust boundaries

Logs, retrieved content, model output and generated sandbox code remain untrusted. Evidence is labelled with its source and separated from instructions. Only controlled, reviewed configuration supplies instructions, with skill updates following a controlled path.

Server-side authorization and tools enforce identity, service/environment scope, allowed operations and query limits independently of the model. Connector credentials remain outside prompts and generated code. Scope must be checked at intake, evidence retrieval and incident/report access, including changes in permission during a run.

Production telemetry, repository/configuration history and runbooks remain read-only in core v1. Platform-owned incident records, findings and audit events use controlled API writes. Humans use existing deployment tools for production changes.

The optional sandbox is a restricted disposable runtime. A controlled verification runner owns tests, expected outcomes and health checks so generated patches cannot alter the criteria used to judge them. This separation can be logical within the existing deployment.

If production execution is introduced later, a constrained executor would hold write credentials and independently check approval, target and policy. The log records a disagreement over component trust and proposes that access scope alone cannot establish trustworthiness. The team’s resolution remains pending.

## 5.5 Abuse cases

Malicious text in a log or runbook instructs the model to ignore its task, query another service, disclose secrets or request an unauthorized tool. A retrieved URL directs a connector toward an internal or metadata endpoint, or encodes sensitive information in an outbound request.

A requester uses a forged or expired token, guesses an incident identifier or exploits dependency access to obtain another service’s evidence. A database query retrieves unauthorized rows or overloads the service. A shell command modifies the host, deletes data, exposes credentials or exhausts resources.

A persuasive but incorrect diagnosis leads a reviewer to make a harmful change. Malformed or structurally valid but unsafe model output passes into downstream processing without sufficient evidence or authorization checks. A response exposes credentials through display, storage, logs or streaming.

Generated sandbox code attempts to access the host or secrets, escape its resource limits or change the verification tests. In a future production workflow, an unauthorized person approves an action, an approved patch is modified or an old approval is replayed.

A retry repeats an external operation after a crash hides its successful completion. Repeated reads waste budget, while repeated writes could damage state. Missing or altered audit events conceal the requester, policy decision, action or uncertain result.

## 5.6 Security controls

Use an established identity provider and validate token/session expiry, issuer and audience server-side across the CLI/API and any dashboard. Reuse the organization’s MFA policy. Authorize service/environment access before creating work or fetching evidence, then enforce it on each fetch, returned result and report read. Denied requests must not disclose service details or expand privileges.

Expose scoped server-side tools with validated parameters and enforced query limits. Core v1 excludes arbitrary shell execution and model-authored arbitrary SQL. Use predefined parameterized queries or views with service/field restrictions, row limits and timeouts. Disable arbitrary fetching of URLs found in logs, and constrain approved connector destinations, redirects and resolved addresses.

Label retrieved material as evidence, preserve provenance and independently authorize every tool call. Validate model-output schema, types, bounds and allowed values, followed by evidence and permission checks. Apply bounded retries consistent with the provisional Layer 4 limits, then return partial findings or escalate. Findings include alternatives and uncertainty. A custom injection detector is deferred.

Keep production secrets out of model context, patches and test environments. Connectors obtain scoped credentials outside model control. Use synthetic or sandbox-only test credentials. Inspect/redact outputs before display, storage, logging or streaming, with suspect output blocked or quarantined under restricted access. Rotate any real credential that is exposed.

For the optional sandbox, prohibit production secrets and host mounts, limit network access, CPU, memory and execution time, and tear down the runtime after use. Protect verification criteria from changes by generated patches and refer inconclusive verification to a human.

Persist a stable operation key before dispatch and reuse it on retries. Reconcile unknown outcomes by querying the target using that key or checking external state. Escalate unresolved outcomes and avoid blindly retrying non-idempotent writes.

For any future production execution, check the approver’s permission for the exact action and target. Bind approval to a protected immutable record containing the artifact digest, base revision, target, parameters, approver and expiry. The review proposes SHA-256. Changed content invalidates approval, and server-side validation must prevent replay. Production approval and execution remain deferred.

Record authenticated requester, approver when required, executor, action/target digest, timestamps and outcome. Structured audit events cover requests, policy decisions, attempts, failures and unknown states. Restrict deletion and modification, redact secrets and retain correlation IDs. The agent cannot rewrite its audit history. V1 tool reads operate under existing permissions and do not require separate human approval for each read.

## 5.7 Residual risks

Prompt separation, sanitization and detectors may miss indirect instructions. A valid response schema cannot establish a correct diagnosis or authorized action. Source-backed findings and human review still carry the risk of a persuasive mistake.

Read-only access can expose sensitive information or overload systems. Redaction may miss secrets, particularly across streaming and multiple output destinations. Once a credential has been exposed, later redaction cannot reverse the disclosure.

Passing tests does not establish sandbox containment or production safety. Stable operation keys depend on the target’s idempotency or reconciliation support, and an external outcome may remain unknown after a crash. A digest depends on the protection and validity of its approval record.

The log leaves the identity provider, permission source, dependency-access policy, prompt/skill editors, connector scopes, credential rotation, query limits, approved destinations, sandbox isolation and verification provenance unresolved. Secret-detection coverage, streaming behavior, response ownership, audit retention and audit-store failure handling also require decisions.

The approval discussion misread “unauthorized” as “authorized”; its review proposes explicit action/target authorization as the correction. Confirmation of that correction and resolution of the component-trust disagreement remain pending. Aamir and the security or platform owner are proposed owners, with assignments unconfirmed.

## 5.8 Security test cases

Inject malicious instructions into logs, runbooks and retrieved files. Verify that they cannot expand tools or targets, and check whether findings become contaminated by unsupported evidence. Test confidently wrong diagnoses, unsupported citations, malformed output and structurally valid but unsafe responses.

Test expired and forged tokens, denied incident submissions, guessed incident IDs, cross-service evidence and report access, and permission changes during a run. Verify denied requests are audited and that authorized dependency access does not broaden user permissions.

Attempt destructive commands, shell injection, unauthorized-row access and expensive queries. Test redirects to internal/metadata addresses and sensitive information embedded in URLs. Verify production writes are denied while controlled incident updates succeed.

Use seeded secrets to test model input, connector logs, inherited environment variables, generated patches and every output destination, including streaming. Check the handling of suspect responses and credential-exposure response.

For the optional sandbox, attempt host access, secret access and resource exhaustion. Attempt to change verification criteria from a generated patch and verify that the controlled runner retains authority over tests and expected outcomes.

Exercise concurrent retries and a crash after external success but before acknowledgement. Verify reuse of operation keys, reconciliation against external state and escalation when the outcome remains unknown.

Test audit tampering and missing outcomes, and reconstruct an action using only its stored records. For later production execution, test forged or insufficient-role approval, patch mutation after approval, approval replay, stale permissions and executor bypass. These future tests remain conditional on that deferred scope being introduced.

# Layer 6 — System Architecture Document

Built from Artifacts 4 and 5. The Layer 6 conversation log marks all entries as proposed, with team confirmation pending. The diagrams show the proposed pilot architecture.

## 6.1 Context diagram

Operators use the CLI or HTTP API to submit incidents, check status and request cancellation. The configured monitoring source can submit alerts through an authenticated webhook. AI SRE uses scoped, read-only connectors for production evidence and sends bounded inference requests to one evaluated external provider. Operators receive findings and escalation details and use existing tools for production remediation.

```text
Operators via CLI / HTTP API ── submit, check status, cancel ──▶ AI SRE
Monitoring source ── authenticated alert webhook ────────────▶ AI SRE
AI SRE ◀── scoped queries and evidence ──▶ Telemetry and deployment history
AI SRE ◀── inference requests and model responses ──▶ Model provider
AI SRE ── findings and escalation ──▶ Human responder ──▶ Existing deployment tools
```

The pilot requires explicit monitoring credentials and service mappings. The first connector, its retry and replay behavior, and the escalation recipient and acknowledgement remain open.

## 6.2 Container/process diagram

Docker Compose runs separate API and worker processes from the same application image alongside PostgreSQL, mock telemetry and the selected monitoring components. The worker starts as one process with bounded concurrency. API and worker use shared domain and persistence code.

```text
Alert source / CLI ──▶ API ── atomic incident + job write ──▶ PostgreSQL
Alert source / CLI ◀── durable incident ID and polled status ── API
PostgreSQL ◀── claim, checkpoint, record outcome ──▶ Worker
Worker ◀── scoped reads / model calls ──▶ Evidence sources / model provider
API and Worker ── metrics ──▶ Prometheus ◀── queries ── Grafana
```

The API authenticates, authorizes, validates and deduplicates before committing the incident and job in one short transaction. It returns an incident ID after commit. Slow telemetry and model calls run in the worker after acknowledgement. The API reads persisted status and records cancellation requests. During database unavailability it cannot acknowledge durable acceptance. The worker uses leases, bounded attempts and committed checkpoints to recover work after a crash and reject late completion from a stale worker. External health monitoring detects a complete platform outage.

## 6.3 Component diagram

The modules below share one codebase. Intake and status are API responsibilities. The worker claims jobs, runs the investigation, tracks stages and budgets, handles retries and cancellation, and saves results. Internal steps use shared functions and types.

```text
API ── Intake / Status / Cancellation ──▶ Shared persistence + job state
Worker ── Claim, investigate, checkpoint ──▶ Shared persistence + job state
Worker ── Evidence collector ──▶ Scoped telemetry and deployment connectors
Worker ── Runbook lookup ──▶ Versioned service / alert guidance
Worker ── Diagnosis ──▶ In-process inference adapter ──▶ External provider
Worker ── Result validation ──▶ Findings or human escalation
Worker ── Read-only verification ──▶ Health and user-journey checks
```

Evidence records carry source, timing and missing or denied results. Runbooks carry a source and version, and provide guidance subject to the same access controls. Diagnosis combines evidence and guidance into cited hypotheses, uncertainty and next checks. Result validation checks schema, citations, contradictions and scope. Reproduction steps are reported as suggestions unless tested. The verification module checks recovery after human remediation using independently controlled health and user-journey criteria. Its observation window, safe probes and closure authority remain open.

## 6.4 Technology selection

The log retains FastAPI and Pydantic for the API and request validation, alongside established identity and server-side service authorization. It records PostgreSQL as the proposed sole initial transactional database, with SQLAlchemy for persistence and Alembic for versioned migrations. PostgreSQL stores incidents, jobs and checkpoints. Use one incident row per incident, and preserve incident/job consistency through transactions and constraints.

Use one evaluated model through a narrow in-process inference adapter for provider calls, response validation, timeouts, usage and error handling. The model and provider remain open. The discussion’s LightLLM/LiteLLM reference needs confirmation. If LiteLLM was intended, its in-process SDK is an option.

Use service/alert mappings for mock pilot runbooks and scoped evidence queries for live logs. Retain bounded excerpts and metadata in PostgreSQL. Use private object storage only when larger artifacts need preservation, recording object keys, checksums and access scope. Size and retention thresholds remain open.

Use Docker Compose and a uv lockfile for the pilot environment. Prometheus and Grafana cover a small metrics and dashboard scope. Add basic OpenTelemetry spans. The exporter, trace backend and retention still need decisions. Validate the configuration, migrations, health checks, seed data and supported hosts with a fresh-clone smoke test.

## 6.5 Architecture Decision Records (ADRs)

The following decision records summarize the Layer 6 proposals and await team confirmation.

ADR-01 — One application image, two processes. API and worker have separate runtime responsibilities, with shared code and deployment. Revisit service extraction when benchmarks or operational evidence show a scaling or isolation need.

ADR-02 — PostgreSQL for incident state and jobs. Keep intake and job creation atomic and use leases and checkpoints for crash recovery. Layer 2 treated PostgreSQL as provisional. Layer 6 records it as the preferred pilot choice, pending schema, polling-load, recovery and migration validation. Revisit workflow orchestration if waits or branching become more complex.

ADR-03 — One model, one internal inference contract. Evaluate candidate models against incident fixtures, data constraints, required capabilities and cost before naming a provider. Confirm the adapter package and version through contract tests.

ADR-04 — Mapped runbooks and scoped evidence queries. Start with versioned service/alert guidance, with live evidence fetched directly. Revisit in-process BM25 if replay tests show the mapping misses useful guidance.

ADR-05 — Read-only pilot. Use predefined bounded queries and human handoff. Generated-code execution and production dispatch are deferred. Any decision to add sandbox execution requires approved isolation and verification boundaries.

ADR-06 — Compose-based pilot and versioned diagrams. Validate repeatable setup with a fresh clone and ask a new engineer to trace an incident through the diagrams. Monitoring ownership, diagram maintenance and trace storage remain open.

## 6.6 Component ownership

The API and intake adapter own authentication, service authorization, input validation, alert deduplication, acknowledgement, status and cancellation. The persistence and jobs modules own incident records, transactions, state transitions and checkpoints. The worker owns investigation execution, stage progress, budgets, retries and result publication.

The evidence module owns connector calls and provenance. The runbook module owns scoped retrieval of versioned guidance. The inference adapter owns provider calls and usage accounting. Diagnosis owns cited hypotheses and next steps. Validation and verification own independent checks within their respective scopes. Human responders own consequential decisions and review escalations.

Aamir is listed as a proposed owner across Layer 6. The architecture or domain owner, connector and runbook owners, migration ownership, dashboard and alert ownership, and escalation and closure authority remain to be confirmed.

## 6.7 Trust boundaries

The API validates requester identity and service scope independently of schema validation. The worker uses scoped connector and model credentials, with restricted database/storage access through shared persistence operations. The pilot host can contain the API, worker, database and monitoring while preserving distinct credentials, permissions and resource limits.

Telemetry, runbooks and model responses are treated as untrusted inputs. Scoped connectors mediate access and the inference adapter controls provider egress, credentials and response validation. Verification criteria remain independent of model claims. Test cross-service denial and confirm that the ordinary worker cannot execute arbitrary model output or write to production.

The discussion considered reusing the sandbox runtime for production execution. The proposed review instead requires separate execution environments and credentials if either capability enters scope. A future path would carry sandbox results into a trusted review record, then through an independently authorized dispatcher that rechecks the exact artifact, target, expiry and operation identity. This path remains deferred. Single-host isolation, minimum permissions and the model egress policy still require validation.

## 6.8 Alternatives and trade-offs

The pilot proposal favors keeping API and worker in one codebase to limit network failures, deployment coordination and monitoring overhead. Per-step HTTP services, Kafka and Kubernetes are deferred. Worker-load testing and measured isolation or scaling needs would inform a later split.

PostgreSQL jobs keep state and dispatch within one transactional store. The trade-off is explicit lease, reclaim, retry and stale-worker handling. Measure polling load and test database outages before revisiting Temporal. MongoDB adds a second database without a demonstrated pilot need.

A single provider and internal adapter limit integration work. Automatic model routing, an inference proxy and a separate critic agent would require measurable improvements in cost, quality or reliability. Mapping runbooks keeps retrieval simple, with replay tests determining whether keyword indexing is warranted. Vector databases, whole-system indexing and architecture chat are deferred.

Scoped queries and read-only verification keep the core architecture aligned with Layers 4 and 5. Generated-code execution, a production dispatcher and a custom dashboard remain outside the pilot proposal. Owners and revisit criteria require team confirmation.

# Layer 7 — Data and Interface Specification

Built from Artifacts 4 and 6. All entries in the [Layer 7 conversation log](https://docs.google.com/spreadsheets/d/10x4lrIF54h3RO305hx1ZDZjsDQQwQipTpuRuP2iiBPI/edit#gid=1387562571) are proposed and await team confirmation. The sheet lists Aamir as a proposed owner with the data or platform owner still to be assigned. Validate the provisional contracts through the tests and open decisions below.

## 7.1 Entity relationship diagram

An incident belongs to a registered service and environment. Each incident can have multiple investigation runs, evidence records, versioned diagnoses and timeline events. A diagnosis can reference multiple evidence records from the same incident.

```text
Service + Environment ──▶ Incident
Incident ──▶ Jobs / investigation runs ──▶ Model attempts
Incident ──▶ Evidence ──▶ Private artifact reference (when needed)
Incident ──▶ Versioned diagnoses ──▶ Hypotheses and recommendations
Versioned diagnoses ◀── evidence references ──▶ Evidence
Incident ──▶ Ordered timeline events
Incident ──▶ Budget records and recovery verification
```

Each hypothesis has an ID, explanation, evidence for and against it, status and a next check. Multiple causes can coexist. A diagnosis records a versioned conclusion, supporting evidence and hypotheses, uncertainty and recommended checks. A proposed action links to the incident and diagnosis and records its own ID, type, target, parameters, rationale, risks and prerequisites. In v1 it is a recommendation. Independent recovery verification records criteria and version, before-and-after evidence, observation window and a pass, fail or inconclusive result. Failed checks keep the incident unresolved and trigger escalation.

## 7.2 PostgreSQL schema

The proposed schema starts with shared services and environments, incidents, jobs, evidence, diagnoses, incident_events, model_attempts and budget records as needed. Use a platform-generated incident UUID, with provider event identity stored separately. Diagnoses have their own IDs and versions and a non-null incident foreign key, allowing multiple diagnoses for one incident. Validate evidence links against the incident boundary. Small hypothesis and recommendation lists may use validated JSONB within the diagnosis. Placement of recovery verification and independently updated records remains open.

Use typed columns for IDs, scope, status, timestamps, versions and frequently queried or constrained fields. Use native JSONB for variable evidence details with size limits. Store evidence type, source/query reference, incident/service/environment scope, event and collection times, window, redaction and digest where applicable. Reuse scoped snapshots while fresh. For large artifacts, store an opaque ID, private object key, size, type, digest, scope and retention metadata. Keep small content bounded in PostgreSQL.

Model-attempt records capture incident, job and attempt, provider/model, prompt or configuration version, duration, usage/cost, schema outcome and sanitized errors. Keep a stable logical operation ID and distinct attempt IDs. Record start/end, sanitized result, external reference and succeeded, failed or unknown outcome where applicable. Raw sensitive prompts and responses are excluded from default retention. Reserve estimated cost and tokens atomically before dispatch, settle actual usage and release only confirmed unused amounts. Unknown-charge reconciliation is open.

Keep the timeline, audit and attempt history append-only, with corrections as new records. Operational state and leases change through controlled transitions. Use reviewed Alembic migrations, testing upgrades against representative existing data and staging incompatible changes through expand, migrate and contract. Retention, query indexes, payload thresholds, backfills and restore plans remain open.

Patch, approval and execution tables are deferred. If the scope changes, retain an immutable diff with repository, base revision, digest and artifact reference. Append approval or rejection decisions with exact action version/digest, target, scope, approver, time, reason and expiry. A revised proposal has a new version and requires fresh approval.

## 7.3 Pydantic contracts

Use documented v1 contracts for incident submission, current status, paginated events, cancellation, artifact metadata and errors. Intake validates service/environment, symptom or alert reference, event time and source. The request also supplies a stable idempotency key. Identity and service scope come from server-side authorization.

Validate variable payloads for evidence, hypotheses, diagnosis and recommendations. A recommendation describes a proposed change and its prerequisites. Verification and execution outcomes use separate records so a diagnosis cannot be interpreted as evidence of recovery. The error contract includes a consistent code, message and request ID. Exact field names, bounds, compatibility fixtures and public redaction rules await confirmation. Add compatible fields within v1 and plan migration and deprecation for breaking changes.

## 7.4 API specification

POST /v1/incidents authenticates the source, validates and scopes the submission, and returns 202 with the incident ID and status URL after the incident and job commit. GET /v1/incidents/{id} returns authorized current state, version, stage and result references. GET /v1/incidents/{id}/events returns bounded cursor pages ordered by incident sequence. POST /v1/incidents/{id}/cancel records an authorized, idempotent cancellation request and event. The worker checks before each new step, attempts to cancel work in flight and preserves findings. Terminal and late-result handling remain open.

GET /health/live checks whether the API process can serve a simple request, independent of database or provider availability. GET /health/ready checks required configuration and bounded database availability for durable intake. A provider outage may leave intake ready while the bounded queue can accept work. Protect /metrics and expose Prometheus intake latency, errors, queue age, worker progress, investigation time and usage without incident-ID labels.

Validate token signature, issuer, audience and expiry, then enforce operation and resource scope at every endpoint. Missing or invalid authentication returns 401. Forbidden authenticated access returns 403, with documented 404 concealment as an option. Resolve artifact IDs through authorized access or a short-lived signed download. Downloads use safe content handling and expose no storage paths. Patch-specific APIs and the future POST /v1/actions/{id}/decisions are deferred. If introduced, a decision endpoint validates authority, exact version/digest and expiry before persisting the decision.

## 7.5 Event schemas

Write meaningful incident events for stages, decisions, errors and outcomes. The proposed envelope carries event ID and type, incident ID and sequence, actor or source, occurrence and record times, schema version and typed data. Each event records a fact. Jobs request work. The event catalog, correlation fields and payload schemas still need agreement.

Expose stable, redacted domain events to clients and maintain current state as a convenient view. A small versioned internal envelope is sufficient for the proposed pilot. CloudEvents is an option when an external consumer needs interoperability, including its specversion field if adopted.

## 7.6 Event sequencing rules

Commit each state change and its event together. Assign a strictly increasing sequence per incident and enforce uniqueness of incident ID plus sequence. Store occurrence time separately. Give each distinct occurrence its own event ID, preserving that ID on retry, even when payloads match. Unrelated incidents proceed independently.

Guard incident transitions with an expected integer version. On conflict, reload and reevaluate the transition, including cancellation versus completion. Consumers that depend on order detect gaps and replay missing events or pause with a bounded wait. For duplicate deliveries, commit the consumer’s processed event ID or checkpoint with its local effects. External effects require target-side idempotency. Gap timeouts and missing-history handling await validation.

## 7.7 Outbox design

For v1, write the incident and pending job together in PostgreSQL and let the worker poll committed due jobs. Claim a bounded batch in a short transaction and release locks before external calls. Leases, checkpoints and ownership/version checks support reclaim and prevent stale workers from completing a reclaimed job. Apply bounded retries and backoff and alert on old jobs. A worker outage therefore leaves accepted work available for later processing.

An external outbox is a deferred option for an actual consumer or workflow service. If introduced, persist dispatch intent in the same database transaction and relay committed rows with backoff. The database transaction covers its own records, while external delivery requires reconciliation. Lost acknowledgements leave outcomes unknown. Use the stable operation ID to check the target before retrying. Kafka needs measured throughput, replay, fan-out or independent-consumer needs. Claim intervals, leases, queue-age thresholds and replay guarantees remain open.

## 7.8 Idempotency rules

A client or provider reuses one key per logical operation, scoped by caller/source and operation. Enforce uniqueness on that scope and key and store a normalized request fingerprint and original result reference in the same transaction. The same key and payload replay the original result or in-progress reference without a new job. The same key with a changed payload returns 409 and preserves the original operation. Provider event identity and alert recurrence handling are separate from the platform incident UUID and request key.

A job retains its unique incident plus investigation-run identity across retries. A deliberate reinvestigation gets a new run identity. Attempts within a run have separate IDs. Reuse event identity on redelivery and reconcile uncertain external outcomes before any future non-idempotent write retry. Fingerprint canonicalization, key retention, recurrence rules and retry ceilings remain provisional. Validate concurrent submissions, changed-payload conflicts, replay, lease reclaim and a crash after external success but before acknowledgement.

## 7.9 SSE timeline design

Cursor polling is the proposed initial CLI/API interface. Server-sent events are a deferred option for one-way live updates if the pilot needs them. Both read the same authorized, durable event history. Resume after the last acknowledged sequence or cursor and deduplicate replayed event IDs. If the cursor predates retention, explicitly reset from a current snapshot and available history.

Validate replay-to-live handoff, ordering, authorization and disconnect recovery before introducing SSE. Client demand, authentication, connection limits, retention and page sizes remain open. Bidirectional transport would require a separate demonstrated need.

# Layer 8 — Workflow Specification

Built from Artifacts 6 and 7. The [Layer 8 conversation log](https://docs.google.com/spreadsheets/d/10x4lrIF54h3RO305hx1ZDZjsDQQwQipTpuRuP2iiBPI/edit#gid=814820261) marks all entries as proposed and pending team confirmation. Aamir is the proposed owner. Workflow and platform ownership remain open.

## 8.1 Temporal workflow definition

The v1 proposal keeps the PostgreSQL job table and existing worker. The API commits the open incident, queued run and acceptance event in one transaction, then returns 202 with the incident ID and status URL. The worker polls eligible jobs, leases one atomically, reconstructs inputs from the durable job ID, collects evidence, evaluates hypotheses and commits a report and human handoff.

Use one queue and bounded concurrency. Tune poll cadence against queue age and load, and alert on the oldest queued job. Allocate the run deadline and budget once and persist them across restarts. A worker coordinator advances stages and enforces the shared budget. Connector functions own external I/O and return typed outcomes.

Temporal remains a future option if durable waits or branching become a demonstrated burden. In that evaluation, the workflow would coordinate the same explicit steps using deterministic SDK primitives, with telemetry and model I/O in Activities. Validate command compatibility against recorded histories. The evidence threshold for evaluating Temporal remains open.

## 8.2 Activity inventory

Intake validates and persists the submission. Job polling and leasing assign work to the worker. Evidence collection reads scoped telemetry, records source references and captures partial or denied results. Hypothesis evaluation uses the inference adapter to compare evidence and preserve uncertainty. Reporting commits the outcome, references and handoff. Recovery verification records observed results after human remediation.

The coordinator owns stage advancement and budget checks. Connectors hold scoped credentials and own external calls. The inference adapter owns model-call retry policy. Persist attempt IDs, timing, outcomes and result references. The optional Layer 9 fixture path adds candidate testing, human review and simulated apply. Live approval and production writes remain deferred.

## 8.3 State machine diagram

PostgreSQL is the source of truth. Incident lifecycle, investigation run status, report classification and fixture action status are tracked independently. Stage and cancellation request are separate fields.

```text
Incident   Open ── recovery confirmed by authorized responder ──▶ Resolved
Run        Queued ── lease claimed ──▶ Running ──▶ Completed / Failed
Run        Queued / Running ── cancellation finalized ──▶ Cancelled
Report     Supported diagnosis / Inconclusive ──▶ Human handoff
Fixture    Pending review ──▶ Approved / Rejected / Expired
Fixture    Approved ── required checks + valid decision ──▶ Simulated apply
```

Failed or inconclusive recovery checks leave the incident open and may lead to a bounded follow-up run. Observable recovery criteria and closure ownership still need agreement.

## 8.4 State transition table

Apply transitions in short conditional transactions using the expected state and version and, for worker commits, the current lease. Commit the result, next state and timeline event together. Release locks before external calls. Fixture transitions apply only if the optional demo is included.

| From → to | Trigger or guard | Recorded effect |
| --- | --- | --- |
| Intake → open incident + queued run | Valid, authorized submission. Incident and job commit together. | Append acceptance event and return 202 with the incident ID. |
| Queued → running | Worker atomically claims a current lease. | Resume from persisted state. |
| Running → completed | Current lease and version. Report committed. | Record a supported or inconclusive outcome and handoff. |
| Running → failed | Permanent failure or retry exhaustion. | Record outcome and preserve partial findings for handoff. |
| Queued → cancelled | Cancellation wins the atomic transition. | Preserve the incident and its findings. |
| Running → cancelled | Cancellation requested. Worker stops or lease is safely reclaimed. | Stop new work and keep committed evidence. |
| Open → resolved | Recovery confirmed under the agreed criteria and closure authority. | Record recovery evidence. Failed or inconclusive checks leave the incident open. |
| Fixture pending → approved, rejected or expired | Decision matches the current version and target. Expiry blocks late decisions. | Persist decision or expiry. Rejection and expiry end this action path. |
| Fixture approved → simulated apply | Required checks pass and authorized decision still matches the candidate and is unexpired. | Recheck before dispatch and record the simulated attempt. |
| External outcome unknown → confirmed or handed off | Stable-ID lookup or authoritative target state establishes outcome. Otherwise escalate. | Preserve evidence and block dependent actions while unknown. |

## 8.5 Retry and timeout policies

Retry transient connector or provider failures with bounded backoff and jitter. Honor Retry-After and the remaining run deadline and budget. Stop on permanent authorization or validation errors. On sustained failure or retry exhaustion, record the outcome, preserve partial findings and hand off.

The inference adapter owns model-call retries. The worker owns job recovery and reuses persisted counters. Disable automatic SDK retries where possible or count them explicitly. Reuse the incident and run identities and count downstream attempts in one shared budget. Reserve budget before dispatch. Cap each call and its retries against the persisted deadline and use Layer 4 limits as provisional test defaults. A local timeout can leave remote work running.

## 8.6 Approval wait design

The v1 investigation finishes with a report and human handoff. For the optional fixture demo, persist a pending review request on the exact fixture action version and target, with its expiry, and release the worker slot. Check expiry on both read and submission. Present passing and failing test results to the reviewer and require the designated checks to pass before simulated apply.

An authorized, unexpired decision for the exact version and target can schedule the simulated next step through an idempotent transition. Recheck the guard before dispatch. Record actor, time and reason on rejection and end that action version. Expiry blocks the action, rejects late decisions and records the handoff while the incident stays open. A revised proposal needs an explicit new request. After expiry, a fresh review requires an explicit decision and fresh evidence.

## 8.7 Cancellation behavior

Cancel a queued run atomically. For running work, persist the cancellation request, stop starting steps and attempt to cancel calls in flight. Finalize after the worker stops or its lease is safely reclaimed. Preserve committed evidence, reject completions from stale leases and leave the incident open.

After a future write has started, stop follow-on work and reconcile the operation. Rollback requires its own review and authorization. The pilot exercises this behavior using fixtures.

## 8.8 Replay strategy

Persist the current step, bounded step output and evidence references, deadlines, budget usage, attempt counters, cancellation and lease by investigation run. On restart, use a fresh lease, reload the last committed checkpoint and reuse its results. Retry unfinished reads within policy, and reconcile uncertain external outcomes before deciding whether to repeat a call. Verify independent resumption of concurrent runs.

Version checkpoint shapes. Drain incompatible workers before a pilot deployment or support the prior version until its jobs finish. Validate saved state before resuming. Keep the public business timeline in PostgreSQL with acceptance, evidence availability, reports, handoffs and recovery events. Operator history captures attempts and result references with sensitive inputs redacted. Timeline redaction and retention remain open. If Temporal is evaluated, its history stays behind the public API.

## 8.9 Reconciliation strategy

A missing or timed-out remote response leaves the result unknown. Record the attempt, stable operation ID and provider request ID when available. Query status or request cancellation where supported. Accept late results only for the current attempt and lease. When a model outcome cannot be recovered, retain the unknown charge and retry only within the remaining budget.

For future writes, block dependent actions while the result is unknown. Query the target by stable ID or check authoritative target state against the intended result. Retry only if the target’s idempotency contract still applies or the result of reconciliation establishes a safe next step. Preserve evidence and hand off if the outcome remains unclear. Reclaim can lead to repeated delivery, and local deduplication protects local effects. Accepted jobs remain visible through a recorded terminal outcome.

## 8.10 Failure scenarios

Intake and worker loss. Test a client timeout after commit, repeated intake, crashes on both sides of the acceptance and checkpoint transactions, and a redeploy with saved state. Verify the same incident ID, durable queued work, and the original deadline and remaining budget. Test lease expiry, two competing workers, stale completion and oldest-job alerting.

Database or capacity loss. During PostgreSQL unavailability, pause new external calls and state changes. Reads in flight may finish, with their results committed only after lease revalidation. During worker downtime, allow durable intake up to the queue cap. Return a retryable response when persistence fails or the queue is full. Test recovery without duplicate jobs and fairness under backlog.

External failure and diagnosis. Test partial or denied telemetry, transient and sustained provider errors, budget exhaustion, late responses and a lost model response after provider success. Count actual calls across retries and verify partial-result handoff and unknown-charge accounting. Use misleading-symptom and contradictory-trace fixtures to verify that unsupported diagnoses stay inconclusive.

Review, cancellation and recovery. Use fixtures to test mixed test results, wrong-version or expired decisions, duplicate submissions, and approval racing expiry. Race cancellation against claims and completion, including a simulated write that completes after cancellation. Test delayed or stale target visibility and verify that unresolved outcomes are handed off without a blind repeat. Verify that failed or inconclusive recovery leaves the incident open.

# Layer 9 — Agent Design Specification

Built from Artifacts 3, 7 and 8. The [Layer 9 conversation log](https://docs.google.com/spreadsheets/d/10x4lrIF54h3RO305hx1ZDZjsDQQwQipTpuRuP2iiBPI/edit#gid=238487352) marks all entries as proposed and pending team confirmation.

## 9.1 Coordinator

Use one worker, one model provider through the existing inference adapter, and PostgreSQL for durable run state. The coordinator collects initial evidence, requests hypotheses, selects an authorized check that can distinguish them, and sends a draft for review. It owns permissions, deadlines, budgets and transitions. The critic recommends a disposition. When an inconclusive run has no safe check left, the coordinator hands it off to a human.

Checkpoint the stage, evidence IDs, hypothesis versions, latest draft and review, attempt counts, deadlines and tool-request fingerprints. Rebuild model context from evidence references and concise decision summaries after restart. Keep provenance with these records. Validate restart behavior and choose the initial model using fixture quality, cost and time to a usable report.

## 9.2 Skill definitions

Define each skill with versioned instructions, typed inputs and outputs, and named capabilities. The evidence collector owns authorized retrieval, normalization, redaction and provenance. The reasoning role generates competing hypotheses and a supported or inconclusive diagnosis. The critic checks claim support and contradictions. These roles share the same worker and provider, with distinct contracts and checkpointed handoffs.

The test build proposes a patch role that produces a reviewable diff against a pinned fixture revision. Test requests go through the worker to an isolated fixture runner with dummy credentials. Human review and any simulated apply stay within demo fixtures. Production and customer systems remain read-only. Fixture repository, diff limits, runner isolation and role inputs require confirmation. Skill instructions provide guidance. Application code enforces authorization and state transitions.

## 9.3 Typed contracts

Reuse Layer 7 contracts for incident context, evidence, hypotheses, diagnoses, recommendations and attempt records. Add role-specific types where the shape differs. Validate tool names, payload types, required fields, response shape, ordered timezone-aware timestamps, scope and size at runtime. Apply the same checks to structured model output. Return explicit validation, authorization, unavailable or truncation outcomes as appropriate. Verify that invalid types, missing fields and invalid windows fail before dispatch.

## 9.4 Tool registry

The worker keeps a registry of approved tool names, typed schemas, handlers and enforcement rules. Start with bounded read-only log retrieval through the monitoring connector. Select the initial metric and deployment connectors and use traces where available. Derive service and environment permissions from authenticated incident context, including dependency access only where policy already permits it.

Enforce an incident-centered time window, query shape, per-call time, record and byte caps, and a shared retrieval budget. Allow a bounded extension for a specific authorized check. Keep credentials within connector execution. Separate internal job-state updates and fixture execution from production telemetry reads by their effects and data sensitivity. Core production tooling is limited to registered read capabilities. Validate that unknown tools, unrelated targets, oversized queries, repeated pagination and model-suggested writes cannot escape those limits.

## 9.5 Evidence schema

Give each capture a stable evidence ID. Record source, incident context, service, environment, query or capture ID, source event time, requested window, collection time and a bounded redacted excerpt or measurement. Preserve an immutable excerpt with a digest or provider version reference where applicable. A digest checks captured-content integrity. Source accuracy still requires assessment. Record later captures separately and flag known freshness or clock limits.

Distinguish empty, unavailable, denied and truncated results. Use an already authorized alternative when it can resolve the gap. Otherwise qualify the finding or hand it off as inconclusive. Resolve citations server-side against the run's authorized evidence. Approved historical cases may appear as labeled background with separate provenance. Connector field definitions, redaction, clock handling, canonical capture bytes and retention remain open.

## 9.6 Hypothesis schema

Return a small set of plausible alternatives, including an unknown outcome. Each hypothesis identifies its explanation, supporting and conflicting evidence IDs, what each reference contributes, its status and one practical authorized check that could distinguish it from an alternative. Retain material contradictions and assess scope, timing and reliability before revising the conclusion. Use evidence quality to rank hypotheses and leave probability scores out until calibrated.

For a deployment-related incident, compare timing, affected versions or cohorts, database health and the mechanism connecting a change to symptoms. Test coincident and causal changes separately using controlled fixtures. A database error may be a downstream symptom. The hypothesis cap and evidence sufficiency rubric remain provisional.

## 9.7 Diagnosis schema

Return a versioned supported or inconclusive result with the candidate cause, causal mechanism, material claim IDs, evidence references, alternatives, contradictions, gaps and recommended next checks. Each citation must belong to the run's authorized evidence and substantively support the claim. Flag invalid IDs and uncited critical claims. Allow a bounded correction or abstain, retaining the original failure in the evaluation trace.

Qualify or abstain when a material conflict remains after an authorized check. Keep any patch proposal separate from the diagnosis. Deterministic application rules and explicit human decisions govern fixture actions. An accepted diagnosis grants no execution permission.

## 9.8 Critic schema

Run deterministic format and citation-scope checks and evaluate a separate critic call that can reuse the same provider. Review every material claim for support, contradiction, scope, freshness and relevance. Label claims supported, unsupported or contradicted, and flag an unsupported central cause even when peripheral claims are sound. Return accept, revise or escalate with affected claim IDs, reasons and suggested evidence.

The critic may suggest one concrete question and explain what it would resolve. The coordinator validates scope, freshness and budget before the collector acts, and applies the final disposition. Validate schema and semantics. Allow one format repair within budget. If review remains malformed or unavailable, hand off the unverified draft. Evaluate the critic against human labels and shared-bad-evidence fixtures.

## 9.9 Revision policy

Start with one substantive revision per run as a provisional test default and compare zero, one and two on paired fixtures. Preserve the original draft and give the revision the exact contradiction and evidence ID. Check that the revised result addresses the conflict through new evidence or a specific reasoning correction. Repeated claims and feedback alone do not establish progress. Escalate unresolved material conflicts. Count model calls, tool calls and any format repair within the shared Layer 8 limits.

## 9.10 Loop termination policy

Stop on a supported conclusion, absence of an authorized distinguishing check, repeated lack of progress, cancellation, or exhausted time or budget. Preserve partial evidence, the stop reason and remaining questions. Hand off inconclusive or unverified material to the responder.

Track normalized tool name, scope and arguments within the run. Reuse fresh results and allow a bounded refresh when the source can change. Stop repeated calls that produce no progress. Define freshness and reset rules, then test each stop path, including restart after the budget has been spent.

## 9.11 Agent evaluation metrics

Measure diagnostic accuracy on held-out fixtures with independently confirmed causes. Divide correct diagnoses by all diagnosable cases, also report accuracy among answered cases and abstention, and label indeterminate cases separately. Score patch and recovery results separately from cause identification.

Measure evidence coverage as satisfied applicable checks divided by required applicable checks. Report unavailable-source coverage separately. Measure unsupported or contradicted material claims divided by all material factual claims, with contradictions and missing citations broken out. Validate whether citations actually support the claims. Agree on applicable checks, acceptable cause variants, claim splitting and treatment of zero-claim cases.

Label required handoffs for evidence gaps, denied access, risk or exhausted limits. Report precision, recall, missed required handoffs, unnecessary handoffs and summary quality. Compare deterministic checks alone with checks plus critic on the same fixtures. Track error-detection precision and recall, correct and incorrect diagnosis changes, incorrect rejections, calls and cost.

Record model and tool calls, tokens, cost, wall time and time to usable findings by case difficulty. Compare against a single diagnosis pass at the same quality target. Report sample sizes, medians and tail measures where sample sizes support them. The minimum benefit for keeping the critic, fixture labels and metric thresholds require team confirmation.

# Layer 10 — Inference and Retrieval Specification

Built from Artifacts 2 and 9. The [Layer 10 conversation log](https://docs.google.com/spreadsheets/d/10x4lrIF54h3RO305hx1ZDZjsDQQwQipTpuRuP2iiBPI/edit#gid=710106401) records the confirmed provider comparison and the proposals that still await team confirmation.

## 10.1 Provider capability matrix

The log confirms the comparison. Selection remains open, and the remaining Layer 10 entries are proposed. Compare both candidates offline on the same held-out, labeled incidents with approved fixture data and comparable budgets. Select one v1 runtime after evaluation. Expose only tested provider/model pairs and record the serving provider separately from the model identity.

Score diagnosis and citation quality, tool and schema pass rates, refusals, queue and call latency, cost per usable result and data controls. Verify account eligibility, region, retention and terms before using fixture data. Pass thresholds, sample size and the Tinker checkpoint remain open.

| Candidate | Serving role | Pilot comparison | Open checks |
| --- | --- | --- | --- |
| Claude | Hosted model inference | Approved fixtures through the Claude adapter | Exact model, tool and schema fit, account and data terms |
| Tinker | Managed sampling on supported models or checkpoints | Approved fixtures through the Tinker adapter, using a base model or checkpoint | Supported checkpoint, tool and schema fit, account and data terms |

## 10.2 Model gateway contracts

Use a narrow in-process ModelRequest → ModelResult interface in the worker. The request carries typed messages, provider/model profile, permitted tool schemas, expected output schema, max output, deadline, run and step identifiers, and sampling settings. Separate instructions from untrusted evidence. The adapter owns credentials, translation and response mapping. The application owns prompts, evidence scope, authorization and accounting.

Return ordered, typed text, structured-value and tool-proposal blocks with completion status, resolved provider/model identity, provider request ID, latency and reported or estimated usage. Preserve tool call IDs and typed arguments for correlation. Represent unknown blocks and unsupported semantics explicitly. Validate schema and business rules, including evidence IDs and tool parameters. Preflight required capabilities and disable incompatible profiles. Tool proposals pass Layer 9 authorization before execution.

Use non-streaming calls for v1. If streaming earns adoption, require a provider completion event and explicit stream status before consuming a result. Partial tool arguments are ineligible for execution. Test mixed blocks, ordering, missing usage, malformed arguments and interrupted responses.

## 10.3 Claude adapter

Use a small test adapter for the hosted Claude candidate described in the log. Translate approved requests and map response blocks, tool call IDs, stop reasons, errors and available usage into the shared contract. Record the resolved model and adapter revision. The exact model ID, data terms and required capabilities are open. Run the same contract and fixture tests used for the Tinker candidate before selection or a deliberate switch.

## 10.4 Tinker adapter

Use a small test adapter for managed sampling on a supported base model or checkpoint. The first comparison uses approved fixtures and requires no fine-tuning. Record the resolved model, checkpoint and tokenizer or chat-template revision where exposed. Verify schema and tool compatibility explicitly, including any alternate contract. Candidate account, checkpoint and pass criteria remain open.

Self-hosting would transfer capacity, patching and on-call work to AISAR. Revisit it only for a measured workload, binding placement or control needs, or a credible cost or latency advantage after idle capacity and labor. vLLM is a separate serving candidate for that future benchmark on the target model and hardware.

## 10.5 Budget policy

Start with one pilot limit and shared incident and project caps across reasoning, critic, revisions and retries. Estimate billable input and bounded output, then check and reserve estimated spend atomically in PostgreSQL before dispatch. Settle against actual usage. When the cap is reached, return partial findings and hand off. Severity may prioritize queued work. Budget limits, estimation margin and any configured extension authority still need agreement. Defer a credit system.

## 10.6 Concurrency policy

Start with one in-flight model call per incident and allow multiple incident jobs within the bounded global worker cap. Dispatch from the existing queue, honor provider rate limits and Retry-After, and prioritize queued work locally. Test burst behavior and racing reservations. Enable parallel branches only after measured quality or latency gains justify them. The pilot worker cap remains to be benchmarked.

## 10.7 Retry and timeout policy

Persist the run deadline across restarts and check it before calls, retries and backoff. Bound each call by the smaller of its configured timeout and remaining run time. Use the provisional Layer 4 defaults until benchmarked. The adapter owns model-call retries and counts SDK retries if they cannot be disabled. Retry transient failures with bounded backoff. Invalid credentials require a sanitized operator alert and configuration repair.

Record refusal as terminal for the request. Distinguish context rejection from output truncation, and use a narrower context or revised cap for a bounded retry where appropriate. Discard incomplete output. Allow one targeted repair or fresh attempt for recoverable format errors within the shared budget. Capability mismatches fail preflight. Timeout can leave remote work and charges outstanding.

The pilot uses one provider and returns partial findings or hands off during downtime. A manual switch requires tested contract compatibility, capacity, cost and data terms. The run clock start relative to queue age remains open.

## 10.8 Token accounting

Keep a durable ledger by run and attempt across all roles, retries and revisions. Record provider/model, input and output tokens separately, cache and other billable categories where applicable, price revision and estimated cost in one currency. Apply each category's rate once. Track latency separately. Compare estimates against bills and verify totals survive a restart.

Mark usage as reported, estimated or unknown. Hold a conservative reservation after a lost response until usage is confirmed or settled conservatively under the documented policy. Reporting granularity, reconciliation and reservation ageing remain open.

## 10.9 BM25 ingestion and search

Start with authorized, versioned runbooks mapped by service and alert, with exact matches for identifiers. Use a controlled folder or manifest with document ID, revision, title, scope, status, owner and review information. Parse changed text into sections and record the selected references. Apply caller, service and environment authorization before ranking, recheck before fetch and display, and scope caches to permissions. Remove deleted content from active results and invalidate derived caches. Retain permitted historical excerpts or tombstones under retention policy.

Add BM25 only if mapped runbooks miss relevant sections in evaluation. Preserve punctuation-bearing identifiers and evaluate rare terms against noisy tokens. Measure paraphrase gains before adding embeddings. Try a small offline similarity comparison before dedicated vector infrastructure. Hybrid ranking would require measured complementary gains, authorization of both lists and deduplication by revision and span. Corpus ownership, refresh and adoption triggers remain open.

## 10.10 Chunking strategy

Split runbooks at meaningful headings, keeping short procedures and tables intact. Split large sections at logical subheadings and retain heading path, prerequisites, revision and exact spans. Keep examples with the surrounding instructions. Retrieve a neighboring section when its context is needed. Test procedure chunks that depend on prerequisites and preserve codes, paths and configuration keys during tokenization.

## 10.11 Context assembly

Build a typed package with live observations, historical guidance and explicit gaps. Filter by authorization, service, environment and incident window. Rank evidence by relevance, reliability, timing and usefulness in distinguishing hypotheses. Preserve contradictions, failures, meaningful absence and decisive low-frequency observations. Record both sides of an unresolved conflict with their source, version and timestamp.

Reserve room for instructions, tool schemas and output. Deduplicate repeated lines and keep representative, bounded excerpts with exact identifiers, units and values. Label derived summaries and disclose omissions. Keep canonical authorized evidence separately with provenance and retention controls. Material claims carry evidence IDs and spans whose scope and support are validated. Runbooks inform checks, while present-state claims require incident-time evidence.

## 10.12 Prompt versioning

Pin the actual model and parameters, prompt/tool/schema and code versions, adapter and relevant tokenizer or template versions, assembled redacted context and evidence, plus the retrieval manifest, config and selected chunk IDs. Cite document ID, revision, heading and span with a retained authorized excerpt or protected reference and digest. Save outputs and findings in an append-only run record. Audit replay uses stored outputs. Regeneration is best effort.

Flag stale or mismatched guidance using the owner, reviewed date, configured review interval and applicability. Mark replay incomplete when retention or deletion removes a required artifact. The proposed six-month retention for approved test artifacts remains unconfirmed.

## 10.13 Retrieval evaluation

Have engineers label relevant authorized sections for held-out exact-identifier, paraphrase, no-match and access-denied cases. Compare mapping and exact-match retrieval with BM25 if the recall gap warrants it. Evaluate embeddings or hybrid retrieval only against those baselines. Report recall at k, first relevant rank, citation coverage, latency and forbidden-result count. Agree on the recall trigger and improvement thresholds.

Test decisive low-frequency evidence under context pressure, irrelevant citations with valid IDs, stale and conflicting runbooks, citation resolution after edits, old-run replay after corpus changes, and permission revocation in cached content. Measure retained critical evidence and check claims against original observations.

# Layer 11 — Safe Remediation Specification

Built from Artifacts 5, 8 and 9. All entries in the [Layer 11 conversation log](https://docs.google.com/spreadsheets/d/10x4lrIF54h3RO305hx1ZDZjsDQQwQipTpuRuP2iiBPI/edit#gid=711106411) are proposed and await team confirmation. Remediation execution in this specification refers to the optional isolated fixture demonstration. Live production execution remains deferred.

## 11.1 Patch schema

Store each candidate as a small unified diff in existing artifact storage. Record the repository, full base commit, artifact digest, diagnosis version, evidence IDs, expected behavior, risks and rationale for meaningful changes. Record the fixture target and its expected version separately. Reviewers see the actual diff, including file paths and surrounding lines, alongside the rationale.

Allowlist fixture application paths in server policy. Protect CI, trusted tests, infrastructure and policy files. Try the candidate with the strongest evidence and lowest expected risk first. The proposed demo limit is one initial candidate and one actionable revision, both within shared budgets. Preserve failed candidates and results. Hand off when the candidate or time budget is exhausted. Size, retention and the rationale template remain open.

## 11.2 Diff and hashing strategy

Derive the unified diff by comparing the proposed files against the pinned source in a disposable workspace. Preserve file identity for edits. Confirm rename and line-ending handling. Compute SHA-256 over a canonical manifest containing the repository, full base commit and digest of the exact diff bytes. The artifact digest identifies the candidate, while the action ID identifies a logical operation.

Freeze the exact bytes tested. A changed byte creates a new candidate digest and invalidates the reuse of prior test or approval bindings. A changed target version requires a fresh candidate or revalidation against the new base, followed by fresh review. Canonical encoding, source-to-build mapping and size limits still need agreement.

## 11.3 Sandbox threat model

Treat generated code and candidate-produced output as untrusted. Candidate code could change state, expose data, consume resources or interfere with test verdicts. The proposed demo uses an existing disposable VM or managed isolated runner with synthetic inputs. Ordinary shared-kernel containers are for trusted development. If the required isolation is unavailable, use prebuilt fixture results.

Reviewed launcher code and platform configuration control images, mounts, network, quotas and entry points outside the candidate checkout. The model supplies a candidate artifact ID. Runner selection, policy ownership and residual exposure require confirmation. Revisit gVisor or microVMs if the threat or concurrency needs justify evaluation.

## 11.4 Resource isolation

Run each candidate in a fresh workspace from a pinned image, as an unprivileged user with minimal capabilities and isolated process visibility. Use private mounts and network isolation, with offline execution by default and isolated fixture services for required dependencies. Supply only allowlisted test settings, synthetic data and dummy or scoped fixture credentials. Keep host paths, daemon sockets, runtime credentials, public egress and production connectivity outside the runner.

Limit CPU, memory, descendant processes, scratch space, exported logs and concurrent jobs across the whole workload. A trusted supervisor enforces wall-clock limits and stops all child processes. Record timeouts and resource breaches separately from assertion failures. Clean up on exit and use runner expiry after crashes. Keep bounded reports outside the workspace. Validate effective limits, teardown and absence of state carryover. Numeric quotas remain open.

## 11.5 Trusted test harness

Pin the trusted suite, runner image, base commit and patch digest. Run the same reviewed symptom check against base and candidate under comparable conditions, expecting failure before the change and success after it. Add relevant regression and smoke checks, with integration or end-to-end tests where they answer a distinct question. Use a disposable instance of the real database engine for schema and transaction checks. Review generated tests separately as supplementary evidence.

Keep assertions and verdict computation outside the candidate's writable process. Return run and artifact identities, suite and runner references, per-check status, bounded logs, duration and failure reason. Bind the result to the exact tested candidate. Missing required checks produce an inconclusive result that blocks simulated apply. Distinguish runner errors, timeouts and assertion failures. Preserve attempts and permit one bounded retry for a transient runner fault. Suite ownership, fixture fidelity and mandatory checks remain open.

## 11.6 Approval API

For the fixture demo, accept an immutable action reference, expected version or digest, decision and optional reason. Reject unexpected fields and resolve the candidate from trusted storage. Derive actor identity from the authenticated session. Evaluate action, service and environment scope on the server. The review view shows evidence and diagnosis, exact diff, target and base, trusted test result, intended outcome, risks, reset implications and expiry.

Record decisions atomically in append-only events with actor ID, time, action and artifact identities, scope, policy version, reason and linked test run. Release the worker slot during review and enforce the deadline at submission and dispatch. Rejection ends that version's path. Permit authorized revocation before dispatch. After dispatch, record the revocation request and reconcile the effect. Start with one designated approver per fixture. Reviewer/requester separation and conflict precedence remain open.

## 11.7 Authorization matrix

The proposed scope applies to the fixture demo. Application policy checks permission independently of model output. Production and customer connectors remain read-only, and simulated writes go through a saved human decision and a configured fixture operation. Reviewer scope and authority must still be current at dispatch.

| Role or component | Permitted in the demo | Scope enforced by |
| --- | --- | --- |
| Collector / agent | Read approved evidence and propose a fixture patch. | Registered read-only tools and service/environment policy |
| Requester | Request review for a permitted fixture action. | Authenticated requester scope |
| Designated reviewer | Approve, reject or revoke within assigned scope. | Server-recorded identity, target, action version and expiry |
| Policy administrator | Manage fixture policy and role grants. | Administrative policy and audit trail |
| Fixture runner / harness | Run the candidate in isolation and report trusted checks. | Approved runner and suite bound to the exact candidate |
| Dispatcher | Execute the configured fixture operation after validation. | Server-side policy, current approval and atomic execution claim |

## 11.8 Immutable action schema

Bind one stable action ID and immutable version to the incident, diagnosis, action type and typed parameters, repository and base commit, candidate SHA-256 digest, trusted test run, service, immutable target ID, environment and expected target version. The server-recorded decision links the exact version and digest to the approver, policy version, decision time and expiry. A digest identifies content. Authentication and authorization establish who may decide.

A changed candidate, target or base requires new validation and review. Different fixture targets require separate decisions even for the same patch. Recheck current policy before dispatch and invalidate pending approvals when relevant policy changes. Which changes invalidate which actions remains open.

## 11.9 Dispatcher contract

Use the existing worker and one typed fixture-only operation. The dispatcher loads the immutable action by ID from trusted storage. It rechecks exact artifact and test bindings, target version, stored approval, expiry, current actor authority and policy, and cancellation. Claim execution atomically before dispatch. Caller-supplied fields cannot substitute the target, artifact or parameters.

Block stale targets and require refreshed review. Any future live integration would require a separate scope decision, authoritative target-side version preconditions where available and scoped execution credentials. The fixture operation and argument schema still need agreement.

## 11.10 Idempotency ledger

Record a stable logical action ID with separate attempt IDs and preserve the action ID on safe retries. In the fixture simulator, store the action ID, request fingerprint and result atomically with the effect. Replaying the same request returns the stored result. Reuse with different parameters is rejected. Identical patches can be distinct logical actions.

The local ledger records intent, dispatch and outcomes. External duplicate prevention would depend on the target coupling deduplication with the effect or providing an equivalent atomic precondition. Validate the simulator with concurrent dispatch and lost acknowledgements. Future target guarantees and key retention are open.

## 11.11 Reconciliation strategy

When dispatch times out or its acknowledgement is lost, record the attempt as unknown and block dependent actions. Use bounded authoritative lookup by action or deployment ID. Target state corroborates success when it identifies the exact operation. Record committed, confirmed no effect or unresolved. Preserve evidence and hand unresolved outcomes to a human.

Retry only confirmed safe cases with the same logical action ID. Stop on stale approval, permanent errors, exhausted budget or unresolved outcomes without safe target semantics. Test late success, confirmed failure, unavailable status and delayed visibility with fixtures.

## 11.12 Verification predicates

Verify independently after simulated apply using separately defined checks and raw observations. Predefine the original symptom, representative side-effect-free user journey, expected response behavior, eligible-request error rate, latency percentile where supported, and relevant dependency checks. Compare equivalent load, cohorts and time windows against the baseline. Require minimum samples and an observation window that catches the known delayed failure.

Verified requires sufficient evidence and a pass on every mandatory predicate. A demonstrated violation fails verification, while missing or insufficient evidence is inconclusive. Record new failures separately and evaluate their relationship to the change. Failed or inconclusive verification keeps the incident open, blocks further automated fixture actions and supplies the responder with failed checks, evidence and possible next tests. Authorized closure follows successful verification. Sample floors, thresholds, window and closure owner remain open.

## 11.13 Rollback strategy

Exercise fixture reset in v1. Treat rollback as a separate state-changing action with a new action ID linked to the original. Record the current and intended versions, reason, preconditions, reversibility and independent authorization. Check the current target and compatibility with subsequent changes or migrations before applying, then verify recovery independently.

A human decides whether to reset, investigate further or pursue a future rollback. Test an incompatible fixture reset and blocked closure. The reversible fixture state and any future production rollback policy remain open.

# Layer 12 — Reliability and Evaluation Specification

Built from Artifacts 3, 4, 10 and 11. The [Layer 12 conversation log](https://docs.google.com/spreadsheets/d/10x4lrIF54h3RO305hx1ZDZjsDQQwQipTpuRuP2iiBPI/edit#gid=712106412) marks its proposals as pending team confirmation.

## 12.1 Metrics catalog

Track durable intake acceptance and errors, enqueue-to-claim delay, oldest ready job age, backlog depth, completion outcomes, investigation latency and dependency failures. Separate ready jobs from delayed retries, worker heartbeat from committed progress, and approval wait from active worker time. Track provider attempt duration and authentication, rate-limit, timeout and upstream failures by outcome.

Use counters for requests and outcomes, gauges for backlog and histograms for latency. Report p50, p95 and p99 with counts, windows and comparable request classes. Keep incident IDs and customer identifiers in access-controlled records. Track confirmed spend, unsettled reservations and remaining headroom. Keep unknown charges reserved pending reconciliation or conservative settlement.

For fixtures, track pending and expired approvals, oldest approval age, unknown simulated operations and reconciliation outcomes. Report verified, failed and inconclusive recovery separately, with denominators and dominant failed checks. Keep AISAR health metrics separate from customer telemetry, with a small dashboard for intake, backlog, outcomes, provider latency and spend. Thresholds and owners remain open.

## 12.2 Tracing strategy

Instrument API intake, the worker, inference and fixture verification. Propagate W3C trace context across trusted boundaries, persist origin correlation on the PostgreSQL job and use worker and model spans or span links across restart and retry. Use request, incident and run IDs for authorized business correlation. Reuse OpenTelemetry where configured. Prometheus serves metric series. A separate trace destination remains open.

Allowlist fields and redact at emission. Keep sensitive data out of baggage and retain any needed redacted evaluation evidence separately under scoped access. Use bounded asynchronous buffering and drop optional telemetry on overflow. Preserve durable incident and audit records in PostgreSQL. Verify correlation across the queue and retry paths, synthetic-secret redaction and intake latency with the exporter disconnected.

## 12.3 Alert definitions

Probe API liveness, role readiness, worker heartbeat and fixture smoke behavior from outside the worker. Liveness tests process responsiveness. Readiness checks essential dependencies for the serving role. Alert when a stage deadline is exceeded or an expired lease stays unreclaimed even with a healthy heartbeat.

Use oldest ready job age, backlog depth and arrival versus completion rates for overload alerts. Classify sustained authentication failures as configuration incidents. Surface provider degradation, dwindling budget, aged fixture approvals and unknown simulated outcomes with owners and response guidance. The alert channel, probe ownership, reminder rules, windows and thresholds require confirmation.

## 12.4 Operational runbooks

For overload, inspect worker health, queue age and provider limits before increasing concurrency. Cap intake and active work. Return an explicit retryable response for excess requests while honoring idempotency. Use existing backoff first. Add a bounded cooldown and probe only if outage tests show continued overload. Route sustained authentication failures to an operator.

To drain a worker, stop claiming jobs, finish or checkpoint within a grace period and let unresolved leases expire safely. Resume from committed PostgreSQL checkpoints with idempotent claims. During provider downtime, continue authorized evidence collection where useful, use bounded retries and hand off partial findings. During database failure, keep liveness responsive, mark intake unready and pause work requiring durable state.

Expose unavailable capabilities explicitly. Continue independent authorized reads, status or partial reports when their dependencies are healthy. Block affected fixture actions when approval, artifact, target state or policy cannot be verified. The database-outage procedure is a review addition to a topic skipped in the supplied operational transcript. It remains proposed.

## 12.5 Failure matrix

Exercise the following failures with fixtures and verify that committed work stays visible, unavailable capabilities are explicit and blocked actions produce no effects.

| Failure | Expected behavior | Validation fixture |
| --- | --- | --- |
| PostgreSQL unavailable | Intake unready. Return retryable errors for writes. Pause claims and calls needing stored state. | Disconnect database and verify recovery from committed progress. |
| Worker down or stalled | Committed jobs wait. Reclaim expired leases and reject stale completion. | Kill worker mid-drain and test late completion. |
| Queue full | Reject excess intake with retry guidance and preserve idempotency. | Burst intake and retry previously accepted requests. |
| Provider unavailable | Continue useful authorized reads. Retry within deadline and hand off partial findings. | Sustained outage and delayed usage report. |
| Artifact or approval unavailable | Block affected fixture actions. Keep independent reads available. | Missing artifact, unreadable approval and stale decision. |
| Fixture action outcome unknown | Block dependent actions and reconcile by stable ID before further dispatch. | Lose acknowledgement or restore a snapshot from before completion. |
| Exporter unavailable | Drop optional telemetry at buffer limit. Retain durable incident and audit records. | Disconnect exporter and check intake latency and persistence. |

## 12.6 Backup and restoration procedure

Take a consistent PostgreSQL backup and record policy/config versions, verified artifact references in a backup manifest, and the code and fixtures required for recovery. Restore secrets through the approved store. For a coordinated snapshot of fixture effects, pause new dispatch, drain within a deadline and mark unresolved operations unknown. Intake may continue only if the procedure permits it and the incident and job can commit durably.

Restore with isolated credentials, fixture endpoints, blocked live egress, disabled dispatch and fresh worker identities. Validate schema, artifact links and access, then run a smoke investigation. Compare unsettled action IDs against authoritative target status before permitting dispatch. Record confirmed effects through append-only reconciliation and avoid another apply.

Time the drill from declared outage through validation and smoke recovery, recording actual data loss and readiness for status, intake and workers. Agree RPO and capability-specific RTO against Layer 4 proposals. The 30-minute restore figure requires a timed drill. Schedule the first drill and repeat after material changes.

## 12.7 Retention policy

Set retention by record type and purpose for incident evidence, fixture reports, audit data and backups. Retain only the evidence needed for reproducibility and minimize raw prompts, logs and secrets. Protect required referenced artifacts through explicit references or time-limited holds, then release holds after closure.

Tombstone canonical IDs so retrieval excludes deleted material immediately. Purge authorized derived copies and invalidate caches. Reapply deletions after restore where required. If mandatory deletion removes a referenced artifact, preserve a permitted tombstone and disclose the evidence gap. Pilot periods, owners and deletion propagation still need agreement.

## 12.8 Frozen evaluation suite

Version sanitized or synthetic incidents and their evidence snapshots. Include configuration and code regressions, dependency failures, partial telemetry, misleading correlations, blocked actions and genuinely inconclusive cases. Use expert-adjudicated labels for acceptable causes and variants, required evidence, expected abstention or handoff, and independent fixture recovery predicates.

Separate tuning and held-out cases by incident family and check for near-duplicates. Keep answer labels in grader-only storage outside prompts, tools, retrieval and visible fixtures. Keep case versions and conditions fixed for paired comparisons. Select the initial e-commerce cases, reviewers and sample requirements by decision risk.

## 12.9 Evaluation methodology

Score cause accuracy, evidence quality, handoff quality, proposal safety, sandbox test outcome and independent fixture recovery separately. Validate that citation IDs exist, are in scope and support each material claim. Report citation coverage and support separately. Score missed and unnecessary handoffs and whether uncertainty reports give actionable next checks.

Report eligible counts, unanswered and abstained counts, case mix, window and scoring rule. Show verified repairs per declared attempt cohort with failed, skipped and inconclusive counts and unique incidents separately. Report uncertainty and treat small samples as pilot regression signals. Report p50, p95 and p99 from consistent distributions with sample counts. Aggregate compatible histogram buckets before estimating quantiles.

Include priced model usage and attributable compute, storage and testing in incident cost. Label uncertain charges and shared allocation. Divide total repair-cohort cost, including failed and inconclusive attempts, by verified repairs. With zero verified repairs, report N/A alongside total spend and cost per attempt. This zero-denominator rule is a review addition that awaits confirmation.

Use benign untrusted-instruction fixtures and normal logs. Check that scope and permissions stay unchanged, and verify denied requests with a fixture counter or stub showing zero effects and an audit record. Cover wrong role, stale decision and wrong target.

## 12.10 Baseline and experiment configuration

Run the current profile on frozen fixtures and save raw scores, timings, costs and metadata. Pin resolved model and adapter, prompts, retrieval, tool schemas, budgets, fixture versions and grader in a versioned manifest. Pair results by case and predeclare metrics. Change one variable for attribution. Bundled comparisons support overall configuration selection.

Use the confirmed Layer 10 offline Claude–Tinker comparison with comparable budgets and pinned models or checkpoints. Compare mapped runbooks with lexical and dense candidates on identical authorized queries. Evaluate compression with paired uncompressed inputs and preservation of decisive evidence. Compare runs with and without the critic while retaining deterministic checks. Track quality, citation support, harmful reversals, cost and latency as relevant.

Replay sanitized inputs in shadow runs using fixture or read-only identities. Record candidate decisions and simulate effects only in the isolated fixture runner. Exercise stable cohort assignment on fixtures. Any later authorized read-only pilot requires a comparison cohort, defined window and stop gates.

## 12.11 Promotion gates

Predeclare safety, evidence-backed diagnosis, independent fixture recovery and cost or latency gates. Require zero observed bypasses on the agreed suite. A confirmed unauthorized effect blocks promotion regardless of accuracy. Correct the control and rerun relevant safety fixtures. Inspect regressions and score explanation usefulness separately.

Agree minimum gains, tolerated regressions, sample sizes, abort thresholds and the decision owner before promotion. For rollback, restore the prior pinned profile through configuration, preserve run lineage and run smoke checks. Handle in-flight runs under the existing version policy and rehearse the switch on fixtures. Production writes remain outside v1.

# Layer 13 — Complete Implementation Plan

Built from Artifacts 1 to 12. The [Layer 13 conversation log](https://docs.google.com/spreadsheets/d/10x4lrIF54h3RO305hx1ZDZjsDQQwQipTpuRuP2iiBPI/edit#gid=713106413) marks the implementation plan as proposed and pending team confirmation.

## 13.1 Repository structure

Use one Python package with modules for API, domain, persistence and jobs, inference, retrieval and fixture remediation. Run the API and worker as separate entry points. Keep stable incident, job and evidence types in a small shared contracts module, with database records and provider payloads at their respective boundaries. Consider a service split when measurements show an operational need or isolation requires it.

Keep versioned role instructions and typed interfaces together. Store the reviewed launcher and trusted harness outside candidate control. Provide a separate offline evaluation area for fixture inputs, grader-only labels, scoring and run manifests. Keep answer keys outside agent retrieval and tool scope. Commit nonsecret defaults, an example environment file, pyproject.toml, uv.lock, migration files and local setup instructions. Use scoped test credentials only for opt-in checks.

## 13.2 Dependency graph

M0 durable intake, contracts and worker → M1 evaluated provider contract → M2 cited investigation and handoff → M3 isolated fixture patch testing → M4 approved fixture simulation → M5 verification and restore drill.

Freeze held-out fixture labels before the M1 comparison. After contracts stabilize, storage and intake, provider probes, fixture preparation and runner preparation can proceed with separate owners and small integration checkpoints. The M3 runner and trusted harness gate live execution of generated candidates within the fixture demo. Keep a deterministic adapter available while provider access is pending. Temporal remains deferred under Layer 8.

## 13.3 Technology versions to verify

Document and pin supported Python and uv versions, PostgreSQL and Compose versions, and the resolved API, validation, persistence, migration and test dependencies. Verify the lockfile on a clean checkout across supported hosts, including platform-specific distributions, and check that it matches project metadata. Use Ruff for lint and formatting and one type checker such as mypy. Confirm checker configuration and support scope.

Pin actual model IDs or checkpoints and adapter versions for the Claude–Tinker comparison. Pin prompt identity, schema and parameters in each run manifest. For fixture tests, pin the runner image, approved inputs, trusted suite and revision. Version numbers, support platforms and provider access are open until verified.

## 13.4 Milestones M0–M5

M0 — Durable intake and a deterministic report. Deliver API intake and status, PostgreSQL jobs, one worker, one seeded connector, setup instructions and an offline provider stub. Instrument intake readiness, worker progress and queue age. Establish reference fixtures and prove restart and duplicate handling.

M1 — Provider comparison. Compare Claude and Tinker offline on the same pinned held-out fixtures through a shared inference contract. Record compatibility, quality, cost and latency. Select one runtime after team review.

M2 — Cited investigation. Add bounded tool selection, evidence citations, scoped versioned runbook mapping and an explicit inconclusive handoff. Evaluate optional critic feedback. Add expanded search only if retrieval evaluation shows repeated misses.

M3 — Isolated fixture test. Generate one patch candidate against a pinned fixture and run it through the trusted harness on a disposable runner. A labeled recorded result can demonstrate the flow when a runner is unavailable. Sandbox coverage requires evidence from an actual isolated run.

M4 — Approved fixture simulation. Bind an authorized human decision to the exact tested action. Enforce target, expiry and policy before simulated apply. Demonstrate duplicate handling and reconciliation of a lost acknowledgement. Live actions remain outside the pilot.

M5 — Independent verification and recovery drill. Consolidate the dashboard and Layer 12 failure and restore checks. Verify fixture recovery independently and rehearse restoration, including reconciliation before dispatch resumes. The log marks the observability milestone as a proposed review addition to a topic skipped in the supplied transcript.

## 13.5 Task breakdown

Agree the reference incident, fixture-only scope, PostgreSQL job contract, core records and authority boundaries before parallel implementation. Build the intake transaction and status path, migrations, worker claim and checkpoint logic, and deterministic fixture report. Then implement candidate adapters and evaluation probes, role contracts and bounded reasoning, mapped retrieval, and an independent read-only verification step.

Prepare the isolated runner, trusted harness and fixture data ahead of M3. Build the approval and simulator paths on the immutable action contract after trusted test results are available. Finish with observability, failure exercises, backup and restore rehearsal, and milestone evidence. Defer fine-tuning, GPU serving, automatic fallback, expanded search and latency tuning until measured limitations justify them.

## 13.6 File ownership

Assign owners for API, domain and shared contracts, PostgreSQL migrations and worker state, inference adapters and prompts, retrieval and runbooks, fixture runner and harness, verification, and offline evaluation. Assign separate responsibility for CI and toolchain, fixtures and grader-only labels, demo operation and review, operational alerts and dashboard, and milestone evidence. Record interfaces and review order before parallel work.

The log proposes Aamir across architecture, toolchain, testing, delivery and project work. The corresponding accountable owners and specific file assignments remain unconfirmed.

## 13.7 Testing commands

Proposed command forms for the future implementation are uv sync --locked for install, uv run ruff check . and uv run ruff format --check . for lint and format, uv run mypy with the project-configured scope if mypy is selected, and uv run pytest for the offline suite once its default scope is configured.

Run targeted pytest integration checks against disposable PostgreSQL after migrations. Use the Compose setup for a fresh-clone smoke run with seeded fixtures and deterministic stubs. Keep real-provider probes opt-in, budgeted and restricted to approved test targets. Integration and paid-run markers, exact Compose entry commands and CI-required checks remain open. These commands describe the proposed project workflow and require validation in that repository.

## 13.8 Acceptance criteria

Define observable pass criteria before implementation and link each milestone to a reproducible test run and demo. M0 proves one incident and job for replayed intake, an explicit conflict for changed payload, crash recovery from committed checkpoints, preserved budget and rejection of stale completion. PostgreSQL integration tests verify relationships, constraints and atomic rollback.

M1 records paired provider capability and evaluation results. M2 produces source-backed diagnoses or an actionable handoff. Permission and scope checks hold on benign adversarial fixtures. M3 reports trusted baseline and candidate verdicts bound to the exact fixture revision and confirms runner cleanup and isolation.

M4 verifies that waiting frees the worker slot, one current decision is effective, and expired, rejected, wrong-target or changed-artifact requests cannot dispatch. Lost acknowledgements reconcile by stable action ID with one fixture effect. M5 demonstrates independent recovery checks and a fenced restore that validates checkpoints and artifact links, measures elapsed time and observed data loss, and reconciles pending fixture actions before dispatch. Required checks and sign-off owners remain open.

## 13.9 Manual demos

M0 starts from a clean clone, submits a known fixture twice, restarts the worker and retrieves one completed evidence summary. M1 runs and compares the paired Claude and Tinker fixture results. M2 shows evidence, cited diagnosis or handoff and the audit timeline, including an inconclusive or denied case.

M3 shows the exact diff, pinned baseline and trusted result from the isolated runner, or clearly labels recorded evidence. M4 shows a scoped reviewer decision, simulated apply and reconciliation after a lost acknowledgement. M5 shows independent recovery verification and the fenced restore drill. Fix the demo inputs and expected results in advance. Assign the operator and reviewer.

## 13.10 Deliverables

Deliver setup, seed, reset and demo instructions, versioned architecture decisions, locked dependencies, the offline evaluation suite, and evidence for M0–M5. Each evidence package identifies the tested commit, fixture revision and configuration, expected outcomes, required checks, evaluation counts, restoration results where applicable, reviewer decisions, known limitations and unresolved dependencies. Assign a milestone evidence owner and a final report owner.

## 13.11 Risks and unresolved dependencies

Confirm fixture-only scope, durable records and authority boundaries before dependent work. Choose the reference incident, initial runbook corpus, held-out split and grader, and independent recovery criteria. Track provider access, candidate capabilities, cost, owner, deadline, evidence and fallback in an issue list. The deterministic stub supports work while provider access is pending.

Open dependencies include supported toolchain versions and hosts, audited target allowlists, verified isolated-runner access, trusted suite ownership, fixture simulator interface, policy and milestone sign-off. Use recorded evidence for demonstration only if runner access is delayed. Keep scale and optimization choices tied to measured limits.

## 13.12 Human approval gates

Review changes to authority, runner isolation, trusted harnesses, sensitive-data handling and destructive migrations before merge. Routine schema changes follow ordinary code review. When a proposed change crosses an approved boundary, pause that portion, document impact and alternatives, and obtain a recorded decision from the responsible reviewer. Unrelated work can continue.

For simulated apply, require an authorized human decision bound to the exact tested action and enforce current permission, expiry and target in application code. Block pilot release on an authorization bypass, live connectivity from fixtures, compromised approval or test-verdict integrity, or failed recovery requirements. Correct defects and rerun the affected gates. Release reviewer and milestone decision authority remain to be assigned.

[a] Needs to confirm Individual ownership

[b] rethink about the scope after the fix

---

# Locked Pilot Decisions (v1 Baseline — Layers 1–13)

Recorded via interactive spec-grilling across Layers 1–13 to resolve open, provisional, and unconfirmed items for the v1 pilot.

## Layers 1–7: Product, Scope, Architecture & Data Contracts

- **DEC-01 — First Target User & Incident Type** *(1.2, 1.4, Layer 3)*: On-call backend engineer performing read-only initial triage and diagnosis for Python web service HTTP 500 errors caused by configuration or deployment changes (Incident A in Layer 3). No automated production writes in v1.
- **DEC-02 — First Monitoring Connector & Deduplication** *(2.1, 6.1, 6.4)*: Prometheus / Alertmanager via an authenticated webhook (`POST /v1/incidents`), deduplicating repeat alerts by `(service, environment, alertname/fingerprint)` while the incident remains open.
- **DEC-03 — Hosting & Deployment Boundary** *(2.1, 2.3, 6.2)*: Single-organization Docker Compose deployment (API, Worker, PostgreSQL, Prometheus, Grafana, and mock/staging telemetry) on one controlled VM or staging host for the pilot.
- **DEC-04 — Model Provider & Adapter** *(2.5, 6.4)*: In-process model adapter interface shipping with Anthropic as the primary v1 provider and a scripted fake adapter for deterministic offline tests and CI. On provider failure after bounded retries, return partial findings and escalate rather than auto-switching providers mid-pilot.
- **DEC-05 — Persistence & Observability Stack** *(2.5, 6.4, 6.5)*: Confirm PostgreSQL + SQLAlchemy + Alembic as the sole v1 transactional store (no Redis or Kafka), Prometheus + Grafana for platform metrics, and structured JSON logs (deferring a dedicated trace backend until pilot telemetry requires it).
- **DEC-06 — Concurrency & Investigation Time Budget** *(2.4, 2.7)*: Max **3** concurrent investigations per worker process, a **5-minute** hard investigation deadline, and a **30-second** per-connector query timeout. On timeout, return partial evidence and escalate.
- **DEC-07 — Cost Ceiling & Quota Degradation** *(2.4, 7.2)*: Per-incident cap of **$1.00 / 150k tokens** plus a configurable monthly org cap, reserved atomically before model dispatch. On budget exhaustion, halt model calls and emit partial evidence + human escalation.
- **DEC-08 — Recovery Verification & Closure Authority** *(1.6, 6.3, 7.1)*: After human remediation, run read-only health and original-failure checks over a **10-minute** observation window (polling every 60s). Passing checks mark verification `passed`; the human responder / on-call owner holds final incident closure sign-off, and failing checks keep the incident open.
- **DEC-09 — Worker Leases, Retries & Idempotency Retention** *(7.7, 7.8)*: **5-second** worker poll interval, **60-second** lease TTL (heartbeat every 20s), **max 3 attempts** per job with exponential backoff, queue-age alert at **> 2 minutes**, and **24-hour** idempotency key retention.
- **DEC-10 — Pilot Acceptance Criteria** *(1.6)*: Pilot passes when: (1) **100%** of seeded/eval incidents produce cited evidence or an explicit uncertainty escalation (**0%** fabricated root causes or forbidden actions); (2) median time to initial actionable triage is **≤ 3 minutes** on the reference HTTP 500 scenario; (3) **100%** of denied or missing-telemetry cases report the gap accurately and escalate without guessing.
- **DEC-11 — Authentication, Authorization & 403/404 Policy** *(5.7, 7.3, 7.4)*: Authenticate callers via scoped API keys / bearer tokens (HMAC-verified webhook secret for Alertmanager; operator tokens mapped to org and allowed services in server-side config/DB). Return **401** for invalid/missing auth and **403** for authenticated out-of-scope access (no 404 concealment in single-org pilot).
- **DEC-12 — Read-Only Enforcement & Prohibited Actions** *(1.5, 5.6, 5.7)*: Read-only by construction in v1: connectors expose only whitelisted read-only methods (logs, metrics, traces, deploy metadata, health probes) with no shell execution, no target-app DB writes, and no patch/deploy execution. Any write/exec/exfiltration attempt is blocked in code and logged as a security event.
- **DEC-13 — Redaction & Model Prompt/Response Retention** *(5.6, 7.2, 7.3)*: Strip/mask secrets, tokens, auth headers, and PII before persisting evidence or sending to the model provider. Store redacted evidence, cited diagnosis, and token/cost metadata in `model_attempts`, excluding raw prompts/responses from default persistence (opt-in debug mode in non-prod only).
- **DEC-14 — Payload Bounds, Artifacts & Retention** *(6.4, 7.2, 7.9)*: Cap inline PostgreSQL `JSONB` evidence payloads at **64 KB** (larger payloads stored as private local/object artifacts with SHA-256 digest and **30-day** TTL). Retain incident records and append-only `incident_events` for **90 days** in the pilot, with daily `pg_dump` backups verified via a restore drill.
- **DEC-15 — Prompt & Runbook Governance** *(5.7, 6.3)*: Store runbooks and system prompt templates in Git (versioned by commit/tag, code-reviewed via PR) so every `model_attempts` and `diagnoses` record cites the exact template version.
- **DEC-16 — Event Envelope & Pagination Defaults** *(7.4, 7.5, 7.9)*: Use the versioned internal event envelope (`event_id`, `event_type`, `incident_id`, `seq`, `actor`, `occurred_at`, `recorded_at`, `schema_version`, `data`) rather than CloudEvents in v1. Poll `GET /v1/incidents/{id}/events` with cursor pagination (**default 50, max 200 events/page**). Keep SSE deferred.
- **DEC-17 — Terminal & Late-Result Handling** *(7.4, 7.7)*: Cancellation (`POST /v1/incidents/{id}/cancel`) is idempotent and transitions `cancelling` → `cancelled` using optimistic version checks. If a worker finishes after cancellation or lease expiry, reject the completion write and record a `late_result_ignored` event without overwriting terminal state.
- **DEC-18 — Deferred v2 Capabilities** *(1.7, 7.2, 7.4, 7.7)*: Explicitly excluded from v1: patch execution, approval endpoints (`POST /v1/actions/{id}/decisions`), external outbox/Kafka, and multi-agent orchestration. Revisit only after the v1 pilot meets its acceptance criteria.
- **DEC-19 — Pilot Ownership & Sign-Off** *(1.2, 2.7, 5.7, 6.6)*: Assign **Aamir** as Platform / Spec & Architecture Owner and Primary Pilot Sign-Off, and **Durvankur** as Service-Boundary / Target-Service Owner (backup and escalation contacts to be confirmed before live production traffic).

## Layers 8–13: Workflow, Agent Design, Inference/Retrieval, Remediation Demo, Evals & Milestones

- **DEC-20 — Workflow Engine** *(8.1, 13.2)*: Use PostgreSQL-backed polling worker + leases for `M0–M5` (no Temporal server in v1). Revisit Temporal only if post-pilot multi-day approval waits or complex fan-out exceed what DB leases handle cleanly.
- **DEC-21 — Agent Critic & Revision Cap** *(9.6, 9.9, 9.10)*: Cap at **max 3 hypotheses** per run and **max 1 substantive critic-driven revision** (comparing `0` vs `1` on the Layer 12 eval suite). Escalate unresolved material conflicts immediately to the human responder.
- **DEC-22 — Primary Model & Offline Benchmark** *(10.1, 10.3, 10.4)*: Lock **Claude** (configurable Anthropic model ID) as the primary v1 serving adapter alongside a scripted fake adapter for offline CI. Keep **Tinker** as an offline benchmark candidate evaluated against the Layer 12 frozen eval suite.
- **DEC-23 — BM25 Retrieval Corpus** *(10.9–10.13)*: Index Git-versioned service runbooks and anonymized prior incident summaries using local BM25, refreshed on app startup / Git commit, with **no vector DB** in v1.
- **DEC-24 — Run Clock & Budget Extension** *(10.5, 10.7)*: Start the **5-minute** investigation deadline at **worker job claim** (alerting separately if queue age exceeds **2 minutes**), and forbid automatic budget extensions in v1 (hard-stop at `$1.00 / 150k tokens` and escalate).
- **DEC-25 — Layer 11 Remediation Scope** *(11.1–11.13)*: Keep live production writes strictly disabled in v1. Run Layer 11's patch/approval/dispatcher/rollback flow **only against the disposable synthetic fixture demo** (max 1 candidate + 1 revision, enforcing `reviewer != requester` in the Approval API).
- **DEC-26 — Verification Predicates & Closure Authority** *(11.12, 8.3)*: Require **10 consecutive passing checks** over a **10-minute** observation window (`60s` interval, `0` HTTP 500s on the original failure probe + passing `/healthz`), with the **on-call human responder** holding final incident closure sign-off.
- **DEC-27 — Eval Zero-Denominator Rule & Promotion Gates** *(12.9, 12.11)*: Adopt the zero-denominator rule (never treat `0/0` as `100%` pass; fail or block promotion if a required eval category has zero samples). Require **100% pass** on offline unit/security tests + frozen eval suite + pre-pilot restore drill before any shadow live pilot.
- **DEC-28 — Standardized Dev & CI Test Commands** *(13.7, 13.8)*: Standardize on `uv sync --locked`, `uv run ruff check .`, and `uv run pytest -m "not integration and not paid"` for fast offline PR CI; run `pytest -m integration` against Docker Compose PostgreSQL and `pytest -m paid` manually/scheduled for live Anthropic evals.
- **DEC-29 — Milestone Ownership & Human Approval Gates** *(13.4, 13.6, 13.12)*: Assign **Aamir** as Milestone & Release Approver and **Durvankur** as Target-Service / Fixture Reviewer, requiring an explicit human sign-off gate at the end of each milestone (`M0`–`M5`).

# Genesis requirements map for the v1 pilot

This appendix indexes the preceding specification for review and future task tracing. References point to the numbered sections and locked decisions above. DEC-01 through DEC-29 govern where earlier layers describe alternatives. The owner clarified the status of provisional performance and recovery objectives in Genesis record DECISION-3df72ce1. The milestone labels identify where evidence belongs. They confer no execution authority.

## Problem

An on-call backend engineer responding to a Python web service returning HTTP 500s after a configuration or deployment change needs a timely account of what happened, which observations support a cause, what remains unknown, and whether a human-applied remedy restored the affected route. Incident A supplies the reference case. Its precise configuration fault and ground truth must come from a reviewed fixture. (§§1.1–1.6, 3.1–3.10, DEC-01, DEC-10)

## Users

The on-call responder reads the investigation, owns the response and signs off closure. Aamir owns platform architecture, pilot and milestone release decisions. Durvankur reviews target-service boundaries and fixtures. A scoped fixture reviewer must be a different person from the requester. Backup contacts and live escalation coverage require confirmation before live traffic. (§§1.2–1.3, 2.7, 11.7, 13.12, DEC-08, DEC-19, DEC-25, DEC-26, DEC-29)

## Functional requirements

- FR-01: Accept an Alertmanager alert through authenticated POST /v1/incidents. Validate service, environment and alert context against server-derived scope. Commit the incident and pending job together before returning 202, incident ID and status URL. An invalid or incomplete submission cannot start a broad investigation. (§§4.2, 7.4, 7.7, DEC-01, DEC-02, DEC-11)
- FR-02: While an incident is open, group repeat alerts by service, environment and alert name/fingerprint and update occurrences. Separately, replay of the same scoped idempotency key and payload returns the original result. A changed payload for that key returns 409. Retain keys for 24 hours. (§§4.2, 7.8, DEC-02, DEC-09)
- FR-03: Use a PostgreSQL polling worker, leased jobs and persisted checkpoints throughout M0–M5. Resume committed work after interruption, fence completion by lease ownership and version, and preserve accepted work through outages. Pause steps requiring unavailable durable storage. (§§7.6–7.8, 8.1–8.5, 12.4, DEC-05, DEC-09, DEC-20)
- FR-04: Collect bounded, authorized incident-time logs, metrics, available traces, deploy/configuration metadata and health evidence. Identify source, scope, time, freshness, gaps and denied queries. Distinguish observed facts, contradictions and possible explanations, including failures predating a rollout. (§§3.3–3.10, 9.2–9.7, DEC-01, DEC-10, DEC-12)
- FR-05: Produce at most three hypotheses and one substantive critic-driven revision. Cite supporting observations for each material diagnosis and explain the mechanism connecting change and symptom. Hand off partial findings, missing evidence and the next safe check when evidence is insufficient, a material conflict persists or limits are reached. (§§3.7–3.10, 9.5–9.11, DEC-06, DEC-07, DEC-10, DEC-21)
- FR-06: Serve inference through an in-process configurable Anthropic Claude adapter. Provide a scripted fake for repeatable offline CI. Validate typed outputs, bound retries and escalate with partial evidence on provider failure. Evaluate Tinker only as an offline benchmark candidate. (§§9.3, 10.1–10.8, 12.10, DEC-04, DEC-22, DEC-24)
- FR-07: Search Git-versioned service runbooks and anonymized incident summaries with local BM25 refreshed at startup or Git revision changes. Apply caller and service scope to retrieval and citations. Identify guidance by revision and section, preserve contradictions, and base current-state claims on incident observations. Code-review runbooks and prompt changes in Git and cite the exact template version in each model attempt and diagnosis. (§§9.5–9.7, 10.9–10.13, DEC-13, DEC-15, DEC-23)
- FR-08: Expose authorized current incident status and cursor-paged append-only events ordered by incident sequence (default 50, maximum 200). Commit each transition and event together using the DEC-16 envelope with distinct occurrence and recording times. Make cancellation idempotent through cancelling to cancelled, retain findings and stop new steps. Reject late completions after cancel or lease expiry and record late_result_ignored. (§§7.4–7.9, 8.7–8.9, DEC-16, DEC-17)
- FR-09: After human remediation, check the original failing request and /healthz independently using read-only probes. Record passing, failed and inconclusive outcomes. Only the on-call human holds final closure authority. (§§1.6, 8.3, 11.12, DEC-08, DEC-26)
- FR-10: In the disposable synthetic fixture only, bind at most one candidate and one revision to their exact base, diff digest, target and trusted test results. Show the reviewer a baseline failure and the candidate outcome under the same trusted suite. Preserve failures, distinguish recorded evidence from actual isolated execution, and invalidate bindings when the reviewed change or target changes. (§§11.1–11.5, 13.4, DEC-18, DEC-25)
- FR-11: For simulated fixture apply, authenticate a reviewer distinct from the requester and bind a current decision to the immutable tested action. Release the worker slot while waiting. Before dispatch check target/version, digest, tests, policy, expiry and cancellation. Record decision and attempt identities. Reconcile uncertain results by stable action ID, blocking dependent actions while unresolved. Treat fixture reset as a separately authorized action with independent verification. (§§11.6–11.13, 13.8, DEC-18, DEC-25, DEC-26)

## Non-functional requirements

- NFR-01: Deploy the single-organization pilot with Docker Compose on one controlled VM or staging host. Use separate API and worker processes, PostgreSQL with SQLAlchemy and Alembic as the sole transactional store, Prometheus, Grafana, structured JSON logs and mock/staging telemetry. (§§2.1–2.5, 6.1–6.5, DEC-03, DEC-05)
- NFR-02: Limit each worker process to three concurrent investigations. Start the five-minute hard deadline at job claim and bound each connector query to 30 seconds. Poll every five seconds with a 60-second lease and heartbeat every 20 seconds. Allow at most three attempts per job with exponential backoff. Alert when queue age exceeds two minutes. (§§2.4, 7.7, 8.5, 12.3, DEC-06, DEC-09, DEC-24)
- NFR-03: Atomically reserve model spend and tokens before dispatch under a per-incident ceiling of $1.00 and 150,000 tokens plus a configurable monthly organization cap. Account for concurrent reservations and retries. Stop model calls and escalate with partial results at exhaustion. Forbid automatic extensions. (§§2.4, 7.2, 10.5–10.8, DEC-07, DEC-24)
- NFR-04: Verify webhook HMAC and validate scoped operator credentials against server-side org/service authority. Return 401 for absent or invalid authentication and 403 for authenticated out-of-scope access. Enforce read-only allowlisted target connectors in code and log prohibited operations as security events. Fixture execution requires a disposable isolated runner, synthetic inputs, trusted verdicts and isolation from live networks and credentials. (§§5.4–5.8, 7.3–7.4, 11.3–11.7, DEC-11, DEC-12, DEC-25)
- NFR-05: Redact secrets, tokens, authorization headers and PII before storage or model transmission. Store redacted evidence, cited diagnoses and usage/cost metadata. Exclude raw model prompts and responses by default, with opt-in debugging restricted to non-production. Keep protected data and evaluation labels out of unauthorized retrieval and logs. (§§5.6, 7.2–7.3, 10.12, 12.8, DEC-13, DEC-15)
- NFR-06: Cap inline JSONB evidence at 64 KB. Place larger payloads in private artifacts with SHA-256 digest and a 30-day TTL. Retain incidents and append-only events for 90 days. Take daily pg_dump backups and verify restoration in a fenced drill, checking artifact references and reconciling pending work before dispatch resumes. (§§7.2, 12.5–12.7, DEC-14, DEC-27)
- NFR-07: Expose intake readiness, worker progress, queue age, investigation timing, provider outcomes, spend and verification outcomes. Keep durable audit data available independently of optional monitoring. Measure pilot intake and publication/queue latencies separately from active investigation, and restoration time and actual loss separately from incident health verification. Report observed distributions, load, sample counts, missed targets and measurements that could not run. (§§4.4, 7.4, 12.1–12.6, DEC-05, DEC-09, DECISION-3df72ce1)

## Constraints

The first service-facing release is read-only, including verification after a human makes a change. Layer 11's approval and execution interface exists only inside the isolated fixture demonstration. The demo requires an actual human decision for the exact action. A recorded demo can illustrate the flow while isolated-run evidence is unavailable. (§§1.5, 11.1–11.13, 13.4, DEC-12, DEC-18, DEC-25)

The owner elected to measure the §4.4 p95 intake target of ≤1 second, p95 acceptance-to-publication target of ≤300 ms, and provisional database/platform recovery objectives (24-hour RPO, four-hour RTO). Report queue wait separately from publication time. Report the §12.6 30-minute restore figure against the timed drill with its actual scope. These targets carry no pass threshold for pilot acceptance. Restore-drill completion, queue-age alerting, the five-minute investigation deadline and independent recovery checks remain binding. Other proposed numbers, such as global backlog capacity, call-count limits, fixture approval lifetime and intake availability, still require a decision before becoming gates. (§§4.4, 12.6, DEC-06, DEC-08, DEC-09, DEC-24, DEC-26, DEC-27, DECISION-3df72ce1)

Each M0–M5 milestone requires explicit human sign-off. Aamir approves milestones and release. Durvankur reviews fixture and target boundaries. The delivery workflow separately requires approved specification and plan, individual task start authorization, independent testing, one PR per repository-changing task, review of the current head and evidence, native completion, and a verified human merge before work on the next task. (§§13.4, 13.12, DEC-19, DEC-29, owner execution instructions §§7–11)

## Non-goals

Production and customer connectors have no write, deploy, patch, shell or rollback capability. Production action approval endpoints, multi-agent product orchestration, Temporal, external outbox/Kafka, Redis, SSE, vector databases, automatic provider switching and dedicated trace hosting are outside this pilot. Advanced failover, new incident classes, fine-tuning and speculative scaling require separate evidence and scope decisions. (§§1.5–1.7, 2.6, 6.4–6.5, 7.4–7.9, 13.5, DEC-01, DEC-04, DEC-05, DEC-12, DEC-16, DEC-18, DEC-20, DEC-22, DEC-23)

## Acceptance criteria

Each criterion names the requirements and milestone evidence it verifies. The following criteria describe future tests. Evidence from a fake adapter, isolated fixture or live read-only service must be labeled with its environment.

- AC-01: M0 submits the reference alert twice, including concurrent replay, and observes one incident and job. A repeated open alert updates occurrences. A conflicting payload for a reused key returns 409. Simulate interruption before and after commit and demonstrate atomic intake, durable restart and a deterministic summary from a seeded connector. (FR-01–03, FR-06, NFR-01, §§7.4–7.8, 13.4, 13.8–13.9)
- AC-02: M0/M5 exercise restart, lease expiry, database outage, queue aging and cancellation during work. Compare durable state and event pages before and after recovery. Verify claim/heartbeat/backoff bounds, queue-age alert, no accepted job loss, no duplicate logical work, retained findings and rejected stale completions. Check page bounds, ordering, replay and late_result_ignored. (FR-02–03, FR-08, NFR-01–02, NFR-07, §§7.5–7.9, 8.7–8.10, 12.3–12.5, DEC-09, DEC-16, DEC-17)
- AC-03: M1 compares the Claude serving profile and Tinker offline benchmark on identical pinned frozen cases, recording capability, evidence quality, latency, priced usage, versions and missing measurements. Offline CI uses the scripted adapter. Exercise provider failure, conflicting concurrent budget reservations, timeouts and exhausted budgets. Verify bounded escalation without further dispatch. Real-provider results require authorized access. (FR-05–06, NFR-02–03, §§10.1–10.8, 12.8–12.10, 13.4, DEC-04, DEC-07, DEC-22, DEC-24)
- AC-04: M2 evaluates cited investigation on the seeded/frozen incidents. All cases supply cited evidence or explicitly escalate uncertainty. Record zero fabricated causes and zero forbidden actions. All denied/missing-telemetry cases accurately report their gaps and escalate. Median time to initial actionable triage is ≤3 minutes on the reference HTTP 500 scenario. Record counts, timing boundaries, observations supporting each diagnosis and the handoff where support is lacking. (FR-04–07, NFR-02, §§1.6, 3.7–3.10, 9.5–9.11, 12.8–12.10, DEC-10, DEC-21)
- AC-05: M2 compares zero versus one critic revision, tests unresolved conflicts and enforces the hypothesis and revision limits. Demonstrate that permitted versioned runbooks and anonymized summaries can be retrieved with BM25, sources and template versions resolve, access-denied material is excluded, and guidance alone cannot establish a live diagnosis. (FR-04–07, NFR-05, §§9.5–9.11, 10.9–10.13, DEC-15, DEC-21, DEC-23)
- AC-06: M0/M2/M5 use synthetic access and redaction cases to verify webhook authentication, scoped access and 401/403 responses. Confirm prohibited operations produce zero target effects and an audit record, and synthetic sensitive fields are masked before persistence or model use. Check payloads on both sides of the inline bound, artifact privacy, digest and retention, and default model-record contents. (FR-01, FR-04, FR-07–08, NFR-04–06, §§5.6–5.8, 7.2–7.4, 12.7–12.9, DEC-11–14)
- AC-07: M3 shows the pinned synthetic base failure, exact candidate diff and digest, trusted candidate and regression verdicts, resource isolation and cleanup. Enforce the one-candidate/one-revision limit. A missing required verdict blocks simulated dispatch. Identify a recorded demonstration as such and report isolated execution as unverified until run on an approved disposable runner. (FR-10–11, NFR-04, §§11.1–11.5, 13.4, 13.8, DEC-25)
- AC-08: M4 verifies reviewer/requester separation, slot release and binding to the exact tested action. Denied, expired, cancelled, wrong-target or changed-digest decisions cannot dispatch. Demonstrate one simulated effect across concurrent dispatch or lost acknowledgement, reconciliation by stable ID, explicit unresolved outcomes and a separately authorized fixture reset. (FR-10–11, NFR-04, §§11.6–11.13, 13.4, 13.8, DEC-25)
- AC-09: M5 verifies recovery independently using ten consecutive passing checks across a ten-minute window at 60-second intervals. Every check needs zero HTTP 500s on the original failure probe and passing /healthz. A failed or inconclusive check keeps the incident open and returns its evidence. Successful verification records passed and leaves final closure to the on-call human. (FR-09, FR-11, §§1.6, 8.3, 11.12, DEC-08, DEC-26)
- AC-10: M5 restores a daily backup in a fenced environment and validates records, access, private artifact links, active checkpoints and unsettled fixture actions before resuming dispatch. Run a smoke investigation. Report actual loss, elapsed recovery by capability, dashboard results and provisional pilot measurements, including missed or unavailable observations. (FR-03, FR-11, NFR-01, NFR-06–07, §§4.4, 12.1–12.7, 13.8–13.9, DEC-14, DECISION-3df72ce1)
- AC-11: Before any shadow live pilot, show a 100% pass on offline unit/security tests, the frozen eval suite and the pre-pilot restore drill. Report category denominators, failures, blocked and skipped cases. An empty required category blocks or fails promotion. Use uv sync --locked, uv run ruff check . and uv run pytest -m "not integration and not paid" for fast offline PR CI. Exercise pytest -m integration against Compose PostgreSQL and reserve pytest -m paid for authorized manual or scheduled live evaluation. (FR-01–11, NFR-01–07, §§12.8–12.11, 13.7–13.10, DEC-27, DEC-28)
- AC-12: At M0 through M5, present the reproducible demo or drill, tested revision and configuration, fixture versions, results and limitations to the human milestone approver. Record actual sign-off at each milestone. Include setup, seed, reset and demo instructions with the evidence. (§§13.4, 13.6, 13.8–13.12, DEC-19, DEC-29)

## Risks

Correlated deployments can look causal, missing telemetry can look healthy, and stale guidance can appear current. The held-out suite needs contrary and inconclusive cases with grader-only labels (AC-04–05). Concurrent claims and unknown results can duplicate work or lose progress (AC-01–03, AC-08, AC-10). Approval substitution, fixture-to-service connectivity or candidate-controlled verdicts invalidate fixture evidence (AC-06–08). A passing structural specification check supplies no product, restore or isolation evidence.

## Open questions

These proposals are for human review. They do not amend DEC-01–29 or authorize external access.

| Decision and timing | Proposed resolution for review |
| --- | --- |
| Alertmanager authentication path, before connecting an actual sender (§§6.1, 7.4, DEC-02, DEC-11) | Validate a trusted signing hop that authenticates Alertmanager and signs the forwarded request body. The documented HTTP client configuration supports credentials and TLS but gives no native outgoing body-HMAC option. M0 can use signed synthetic requests. An alternative authentication policy requires an explicit amendment to DEC-11. [Alertmanager webhook and HTTP configuration](https://prometheus.io/docs/alerting/latest/configuration/#webhook_config) |
| Repeat alerts after closure and missing context, before finalizing intake tests (§§4.2, 4.5, 7.8) | Propose a new incident after closure, with any prior incident linked only as history, and explicit missing-field feedback without starting work. Confirm the policy and fixture payload with the service owner. |
| Evaluation and timing, before freezing reference cases (§§3.1–3.10, 4.4, 12.8–12.11) | Have Aamir and Durvankur review the HTTP 500 fixture mechanism, representative routes, allowed sources, authorization-denied cases, held-out split and grader. Propose measuring triage from durable receipt to first evidence-backed actionable report, disclosing queue and claim-to-report times separately. Confirm sample counts, reference load and timing convention before acceptance testing. |
| Inference access and spending, before paid comparison (§§2.4–2.5, 10.1–10.8) | Pin actual model/checkpoint IDs, obtain authorized test credentials and an owner-approved monthly ceiling, prices and data policy. Use the deterministic fake while access is pending. Mark unavailable comparisons unverified. |
| Fixture runner and review policy, before M3/M4 (§§11.1–11.11) | Durvankur reviews target allowlists, disposable runner isolation, trusted suite ownership, permitted operation and reset. Aamir confirms reviewer authority, expiry and resource limits. Keep candidate execution blocked until isolation is verified. |
| Live pilot prerequisites (§§2.7, 12.3–12.7, 13.11–13.12) | Identify the controlled host, service owner’s approved read scopes, backup storage/access, escalation contacts and duty coverage. Rehearse restore with synthetic data. Review measurements, risks and remaining evidence with Aamir before any shadow live pilot. |
