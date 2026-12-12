# Spec-to-design coverage

Source: `AI-SRE/spec.md`, especially the final **Locked Pilot Decisions**. This maps requirements to mock screens and interactions; it does not claim backend implementation or acceptance-test completion.

| Spec area | Design surface / behavior |
| --- | --- |
| 1.1–1.4: incident triage and on-call journey | Overview, queue, scoped new-incident form, full incident workspace |
| Repeat alert handling, DEC-02 | Service + environment + fingerprint match increments the unresolved incident; no second local run |
| Minimum incident context | Service, environment, symptom/title and impact are required; fresh records remain queued without fabricated findings |
| 3.1–3.10: incident/evidence catalog | Configuration failure, deployment alert, incomplete telemetry and denied dependency scenarios |
| Logs, metrics, traces, changes | Evidence cards and dialogs with bounded queries, capture windows, source time, redacted excerpts; explicit unavailable traces |
| Symptoms versus causal claims | Investigation mechanism chain, source citations, contradictions, unknown impact, missing request-path evidence |
| Hypotheses and critic, DEC-21 | Up to three alternatives, evidence for/against, one distinguishing safe check, no uncalibrated confidence percentages; revision budget disclosed |
| Inconclusive findings and escalation | INC-1041, denied evidence, handoff form with recipient, partial findings, missing evidence and next check |
| Recommendations and risks | Next steps: known-good configuration, human compatibility/risk review, target scope, rollback prerequisites and independent verification |
| Cancellation / separate run, DEC-17 | Queued-run cancellation preserves evidence; new run has a separate identity and explicit freshness/access/budget prerequisites |
| Timeline and audit | Attributable sequenced events, user notes, source observations separated from interpretations; local exports |
| Budgets, DEC-06/07/24 | 3 concurrent / worker, 5-minute claim-time deadline, 30s connector timeout, $1 / 150k tokens, monthly demo setting, no automatic extensions |
| Worker reliability, DEC-09/20 | Settings disclose PostgreSQL polling, 5s poll, 60s lease, 20s heartbeat, 3 attempts, >2m queue alert, late-result rejection contract |
| Models, DEC-04/22 | Connections identify Anthropic/Claude serving, fake offline adapter, Tinker offline benchmark; provider outage returns partial findings and handoff |
| Knowledge, DEC-15/23 | Versioned runbooks, historical cases, local BM25 design, corpus revision, relevance/freshness and source governance |
| Scope and safety, DEC-11/12/13 | Service boundaries, excluded-target 403 example, no production writes, redaction examples, no raw model prompt retention |
| Payloads and retention, DEC-14/16 | 64KB evidence, SHA-256 private artifacts / 30d, incident/events / 90d, daily backup/restore, 50 default / 200 max event paging; SSE deferred |
| Ownership, DEC-19/29 | Durvankur target-service owner, Aamir platform/release sign-off; backups/escalation contacts labeled unconfirmed |
| Fixture remediation, DEC-25 | Separate fixture lab; recorded diff/base/target; 1 candidate + 1 revision; recorded trusted-harness examples; no actual execution |
| Fixture review and approval | Distinct reviewer, exact SHA-256 artifact, target, base, illustrative expiry; revision invalidates prior review and tests; rejected/expired decision blocks simulation |
| Fixture action reconciliation | Stable versioned action ID; repeat simulated apply returns prior result rather than a second effect; local audit history |
| Verification, DEC-08/26 | Acknowledged human change, 10 consecutive independent /healthz and zero-500 original-failure checks, recorded 10m/60s window; failure leaves unresolved; renewed remediation resets observations |
| Human closure | Successful checks permit a separate review/checkbox/sign-off by assigned demo on-call owner; diagnosis alone does not resolve |
| Evaluation, DEC-10/27 | Required cited evidence/escalation, triage target, explicit denominators and gaps, fabricated-claim count, no executed-run claims, 0/0 category blocks promotion |
| Implementation milestones, DEC-28/29 | M0–M5 delivery/evidence gates, paired provider comparison, restore drill and named human release sign-off; standardized commands in decision register |
| Full locked decision register | Settings → Decision register contains DEC-01 through DEC-29 |
| Deferred capabilities | Live writes/approvals, Kafka/outbox, Temporal, multi-organization support and multi-agent execution remain labeled deferred |

## Validation notes

Browser interaction checks: desktop views and settings rendered without page overflow; evidence citations opened their own source records; failure remained unresolved; passing fixture observations required human closure; local reload retained changes; duplicate intake incremented the original record; cancellation retained events; new run identity incremented separately; secret/email examples were masked; requester self-review was rejected; a changed artifact disabled simulation until new tests/review; duplicate apply produced one simulated event.

These checks exercise the design UI. Backend tests, real provider evaluations, identity validation, server-enforced scope, worker recovery, database outages, backup/restore, independent health probes, and isolated runner security remain **not implemented / not verified** in this frontend mock.

Final responsive verification: 1440px desktop and 390px mobile layouts were inspected. All seven primary views, all six incident tabs, and all five settings sections rendered without page-level horizontal overflow in the mobile checks. The fixture layout and incident tab container were corrected during this pass. Viewport overrides were reset and the initial local seed state restored. Final console inspection reported no warnings or errors.
