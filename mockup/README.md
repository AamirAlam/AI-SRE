# AI SRE design prototype

A responsive, clickable mock website based on [`../spec.md`](../spec.md), with the **29 Locked Pilot Decisions taking precedence over earlier provisional values**.

## Run

No installation or build is required. Use Python 3:

```sh
cd /Users/durvankur/WORK/AI-SRE/mockup
python3 -m http.server 4173 --bind 127.0.0.1
```

Open [the local preview](http://127.0.0.1:4173). Alternatively, `npm run dev` starts the same server. `npm run check` checks JavaScript syntax.

## Design

Seven primary views: overview, incident queue, service map, knowledge, evaluations, fixture lab, and workspace settings. The incident workspace adds investigation, evidence, hypotheses, next steps, recovery, and timeline tabs.

Dark evergreen navigation, warm neutral surfaces, sage accents, amber incident signals, compact charts, consistent inline SVG icons, and responsive layouts keep the focus on evidence and the next useful action. There are no remote assets, fonts, packages, trackers, or API dependencies.

## Try the main journeys

1. Open **INC-1042**. Inspect an evidence citation, the configuration diff, three competing hypotheses, and next steps. Evidence captures retain query, source, window, collection time, redaction, and uncertainty.
2. Open **INC-1041**. Inspect the denied dependency capture and inconclusive findings. **Hand off** records the recipient, gaps, and next safe checks locally; it sends no message.
3. Create an incident with `checkout-api`, `Staging`, and fingerprint `HTTP500RateHigh`. It increments INC-1042 rather than creating another incident or job. A fresh fingerprint creates a queued incident with no fabricated diagnosis. Required fields are validated.
4. Cancel a queued run. Its incident and timeline remain. **Request a new run** creates a separate run identity requiring freshness, access, and budget checks. Add a responder note on the timeline.
5. On INC-1042’s **Recovery** tab, record a human remediation reference. Replay a failed check: the incident remains unresolved and requires renewed remediation. Replay a passing set after renewed acknowledgement: final closure still requires the assigned human responder’s sign-off.
6. In **Fixture lab**, load the recorded candidate and inspect recorded tests. Try self-review as Durvankur, then review as Aamir. Revising the artifact clears prior tests and approval. Simulation rechecks digest, target, expiry, reviewer, and recorded test binding. Repeated apply returns the prior local result.
7. Inspect all five settings sections, including the complete **DEC-01–29 register**, budget limits, redaction, ownership, retention, and degraded-provider behavior. Evaluations show the zero-denominator promotion block and M0–M5 evidence gates.
8. Use **Search anything** or **⌘/Ctrl K** to find incidents, services, runbooks, and views. Export incident reports in Markdown or all local records in JSON.

Changes persist in this browser’s localStorage. **Settings → Audit & retention → Reset demo data** restores the initial fixtures. Fixture data can also be reset separately. No user data existed in the initial seed; all telemetry is invented for this prototype. Northstar is a fictional workspace name. Named roles follow DEC-19 and DEC-29.

## Boundaries

This is a frontend design prototype, not the pilot backend. There are no actual monitoring connections, model calls, authentication, authorization services, durable server jobs, PostgreSQL storage, sandbox execution, live deployment, production probes, or benchmark results. Browser-local interactions demonstrate the UX and cannot establish backend enforcement, isolation, security, or real recovery.

Recorded fixture checks replay immediately and are labeled accordingly; no real ten-minute observation occurs. The SHA-256 candidate digest is computed in the browser. The 30-minute fixture review window is an illustrative policy, not a new locked spec decision. Simple pattern-based demo redaction is not a production sanitizer.

## Verification

`node --check app.js` passed. Browser checks covered desktop navigation; evidence dialogs; hypotheses; failure and success recovery; explicit human closure; reload persistence; duplicate alert grouping; fresh intake; cancellation; separate-run request; notes and common-pattern redaction; fixture self-review denial; artifact revision invalidation; digest-bound simulation; duplicate simulation; all settings views; service map, knowledge and evaluation rendering. Console checks reported no warnings or errors during these flows.

Responsive checks and any remaining limitations are recorded in [SPEC_COVERAGE.md](./SPEC_COVERAGE.md).
