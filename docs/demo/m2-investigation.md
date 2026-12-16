# M2 investigation demo

Run from the repository root against the disposable Compose PostgreSQL service. Set
`TEST_DATABASE_URL` to the local test database URL if its password differs from
the default in `tests/conftest.py`.

```sh
docker compose up -d --wait postgres
uv sync --locked
uv run pytest -q -s -m 'not paid' tests/investigation
```

The timing test seeds three reference alerts through durable intake, claims
them directly, and runs the worker with the scripted provider. It prints
receipt-to-report, queue and active durations from PostgreSQL timestamps. The
database fixture creates and removes a fresh schema per test. The direct claims
measure unloaded capability with no polling delay.

The reference fixture records HTTP 500s before the rollout and a later healthy
probe. The report cites the earlier failures and the deploy observation, keeps
the unavailable traces visible, and gives the responder an authorized next
check. The paired zero- and one-revision evaluations both hand off. The
one-revision case replaces the rollout proposal with unknown and records the
specific conflict. The denied and incomplete cases also hand off.

Guidance references resolve to the packaged Markdown documents by path, heading
and SHA-256. Model attempts and reports identify the packaged prompt by SHA-256.
The corpus includes one runbook and one synthetic historical summary. The
available fixtures establish timing and symptoms. Causal accuracy on known-cause
incidents, real-provider quality and queue latency under load remain unmeasured.
