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

[a] Needs to confirm Individual ownership

[b] rethink about the scope after the fix
