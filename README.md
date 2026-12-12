# AI SRE

T-01 receives a signed synthetic Alertmanager notification, commits the incident and pending job in PostgreSQL, and exposes incident status to a scoped operator.

## Run locally

Use Docker Compose v2, Python 3.12.11, and uv 0.8.3.

```sh
cp .env.example .env
docker compose up --build -d
curl --retry 15 --retry-all-errors --retry-delay 1 -fsS http://127.0.0.1:8000/health/ready
```

The API applies Alembic migrations at startup. PostgreSQL data survives `docker compose restart` and ordinary `docker compose down`. The API and database host ports bind to loopback. The example credentials are for disposable local use. Configure a strong webhook secret and operator token for a controlled pilot. Set `PILOT_SCOPE` and, optionally, `OPERATOR_SCOPE` to comma-separated `service:environment` pairs.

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
- Status starts as `open` at stage `queued`. The deposited job is `pending`.

## Verify

```sh
uv sync --locked
uv run ruff check .
uv run pytest -m 'not integration and not paid'
docker compose up -d --wait postgres
uv run pytest -m 'not paid' tests/intake
```

Integration tests create isolated schemas in disposable PostgreSQL and apply Alembic to each. The default test database is the local Compose database on port 54329. Set `TEST_DATABASE_URL` to a `postgresql+psycopg://` URL for a different disposable database. The integration tests require a reachable database and schema creation privileges.
