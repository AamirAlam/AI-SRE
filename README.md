# AI SRE

The M0 pilot accepts signed synthetic Alertmanager notifications, stores incidents and jobs in PostgreSQL, and runs a separate worker that produces a deterministic report from seeded HTTP 500 evidence. Operators can read the incident and its timeline or request cancellation within their service and environment scope.

## Run locally

Use Docker Compose v2, Python 3.12.11, and uv 0.8.3.

```sh
cp .env.example .env
docker compose up --build -d
curl --retry 15 --retry-all-errors --retry-delay 1 -fsS http://127.0.0.1:8000/health/ready
```

The API applies Alembic migrations at startup, and the worker starts after the API becomes ready. PostgreSQL data survives `docker compose restart` and ordinary `docker compose down`. The API and database host ports bind to loopback. The example credentials are for disposable local use. Configure a strong webhook secret and operator token for a controlled pilot. Set `PILOT_SCOPE` and, optionally, `OPERATOR_SCOPE` to comma-separated `service:environment` pairs. `OPERATOR_SCOPE` defaults to `PILOT_SCOPE`.

## Submit the synthetic HTTP 500 alert

The route accepts one firing alert per body up to 64 KiB. The signer computes HMAC-SHA256 over the exact UTF-8 body. Pass its lowercase hexadecimal digest as `X-Alertmanager-Signature: sha256=<digest>`. Send a stable `Idempotency-Key` for each delivery. A real Alertmanager sender needs the approved trusted signing hop.

With the unmodified local example credentials:

```sh
uv run python - <<'PY'
import hmac
import json
from pathlib import Path
from uuid import uuid4
from urllib.request import Request, urlopen

base_url = "http://127.0.0.1:8000"
body = Path("tests/fixtures/alerts/checkout-http-500.json").read_bytes()
signature = hmac.digest(b"local-synthetic-webhook-secret", body, "sha256").hex()
request = Request(base_url + "/v1/incidents", data=body, headers={
    "Content-Type": "application/json",
    "X-Alertmanager-Signature": "sha256=" + signature,
    "Idempotency-Key": str(uuid4()),
})
with urlopen(request) as response:
    accepted = json.load(response)
    print(response.status, accepted)
with urlopen(request) as response:
    assert response.status == 202 and json.load(response) == accepted

request = Request(base_url + accepted["status_url"], headers={
    "Authorization": "Bearer local-synthetic-operator-token",
})
with urlopen(request) as response:
    print(response.status, json.load(response))
PY
```

- Successful intake returns 202 after commit. The same key and normalized JSON replay the original response for 24 hours. Reusing a current key with changed JSON returns 409.
- A fresh key for an open alert increments the occurrence count. Alerts match within the organization, service, and environment by fingerprint, falling back to alert name when fingerprint is absent. A fresh delivery after closure creates an incident linked to its predecessor.
- Invalid credentials return 401, authenticated requests outside their scope return 403, and malformed alert context returns 422. Only validated alert fields and a request digest are retained. The intake never retains webhook annotations or raw bodies.
- Incident status starts as `open`. The investigation stage begins at `queued` and worker progress appears in subsequent status reads. Once the report completes, independent incident recovery remains a separate decision.

## Read progress and recover a worker

Use `GET /v1/incidents/{id}/events` for replay and `POST /v1/incidents/{id}/cancel` to cancel an investigation. Both accept the same Bearer credential as incident status. Event pages contain up to 50 entries by default and 200 at most. Pass the last page's `next_cursor` to continue in sequence order. Cancellation preserves committed findings.

The worker polls every five seconds, runs up to three investigations, and renews 60-second leases every 20 seconds. A replacement worker resumes committed findings after lease expiry and backoff. The original five-minute deadline and three-attempt cap still apply.

Use the operator Bearer credential on `GET /metrics` to read the Prometheus metrics for authorized services and environments. The scrape includes API intake response counts and latency only when the operator can see every webhook scope. `ai_sre_queue_age_alert` becomes `1` when the oldest eligible job is more than two minutes old. See the [M0 demo](docs/demo/m0-durable-worker.md) for the checkpoint crash, replay, and database restart steps.

## Verify

```sh
uv sync --locked
uv run ruff check .
uv run pytest -m 'not integration and not paid'
docker compose up -d --wait postgres
uv run pytest -m 'not paid' tests/intake tests/worker
```

Integration tests create isolated schemas in disposable PostgreSQL and apply Alembic to each. The default test database is the local Compose database on port 54329. Set `TEST_DATABASE_URL` to a `postgresql+psycopg://` URL for a different disposable database. The integration tests require a reachable database and schema creation privileges.
