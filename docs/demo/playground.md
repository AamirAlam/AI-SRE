# Incident playground

The playground adapts the visual language of the
[design/issue-2 mock UI](https://github.com/AamirAlam/AI-SRE/tree/design/issue-2/mockup)
and connects a minimal incident generator to the real AI SRE backend.

From the repository root, with Docker running and `.env` created from `.env.example`:

```sh
MODEL_PROVIDER=scripted docker compose --profile demo up --build -d --wait demo
```

Open [http://127.0.0.1:8001](http://127.0.0.1:8001). Select a scenario and click
**Generate incident**, or use **Run all four cases**. Each click creates a fresh
incident. Inspect the model proposal, final report, evidence, expected-behavior
checks, timeline, and report JSON. Run history and aggregate timings cover this
page session; the incidents and reports persist in the dedicated database.

The demo runs its own API and worker against `demo-postgres`, using the separate
`demo-db` volume. It does not use the normal stack's incident database. Credentials
stay on the server. Telemetry is generated at the connector boundary; signed
intake, durable jobs, leases, model budgets, citation validation and report
storage use the existing implementation. There are no new dependencies.

| Case | Expected system behavior |
| --- | --- |
| Failures before rollout | Cite the timing conflict; reject rollout as the initiating cause. |
| Failures after rollout | Keep rollout unverified; correlation is insufficient. |
| Missing telemetry | Expose evidence gaps and request an authorized capture. |
| Access denied | Respect denied telemetry access and hand off to its owner. |

The current report contract supports only **inconclusive** reports and the model
can propose only **rollout** or **unknown**. These cases measure handoff behavior,
timing conflicts, citation validity and missing evidence handling. They do not
measure known-cause diagnostic accuracy. A model proposal can be wrong while the
final system checks pass; the UI calls this out. Expected outcomes are kept in
the demo evaluator and never passed to the provider. These are public development
fixtures, not a protected holdout benchmark or evidence of improvement.

The default scripted provider makes no external model requests and costs nothing.
To evaluate a real model, configure the existing OpenAI or Claude environment
block as described in [the README](../../README.md), then recreate the demo:

```sh
docker compose --profile demo up -d --force-recreate --wait demo
```

The UI shows the configured model and report adapter. Real provider runs incur
provider charges and use the existing per-incident and organization budgets.
Report time is measured from durable receipt to report commit, including queue
time; the timeline also shows queue time separately.

```sh
# Logs and stop (database retained).
docker compose --profile demo logs --tail=100 demo
docker compose --profile demo stop demo demo-postgres

# Checks; PostgreSQL integration tests use isolated test schemas.
uv run pytest -q tests/investigation/test_demo.py -m 'not integration'
docker compose up -d --wait postgres
uv run pytest -q tests/investigation/test_demo.py -m integration
```

The server is intended for local use and binds to loopback. It rejects untrusted
Host headers and cross-origin demo writes. The original authenticated `/v1`
endpoints remain available; the browser uses the local demo wrapper.
