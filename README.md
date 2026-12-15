# AI SRE

AI SRE helps on-call engineers investigate HTTP 500 alerts in Python services. During an incident, responders often have to piece together repeated alerts, error logs, metrics, and deployment history by hand. AI SRE gives them one incident record with a timeline, the evidence behind the findings, and a next step when the cause is unclear.

The first pilot focuses on read-only triage. An authorized responder owns production changes and incident closure. Remediation exercises use disposable synthetic fixtures.

[Quick start](#quick-start) · [Contributing](CONTRIBUTING.md) · [Product specification](spec.md)

## How it works

1. **Accept the alert.** The API authenticates a signed Alertmanager payload and commits the incident and investigation job to PostgreSQL before acknowledging it. Retries with the same idempotency key return the original result. A new delivery for the same open alert updates the occurrence count.
2. **Investigate within scope.** A separate worker leases the job and saves checkpoints in PostgreSQL so another worker can resume after interruption. The planned investigation gathers authorized logs, metrics, traces when available, and recent deployment or configuration changes.
3. **Report or escalate.** Findings cite the observations that support them. If evidence is missing, conflicting, or the investigation reaches its time or model budget, the handoff preserves what was found and gives the responder a next safe check.
4. **Verify recovery.** After a human makes a change, the planned recovery checks probe the original failure and service health. The on-call responder decides when to close the incident.

## Pilot status

The local build includes signed intake, duplicate handling, durable worker recovery, and a deterministic report from a synthetic checkout incident. Operators can read scoped incident status, replay the timeline, and cancel work while retaining saved findings.

The worker defaults to a scripted provider, so the demo runs without model credentials or spend. A configurable Claude adapter and PostgreSQL budget reservations are implemented. Live provider evaluation, richer telemetry and cited diagnosis, and independent recovery verification are tracked in the [pilot milestones](spec.md#134-milestones-m0m5).

## Quick start

Install Docker with Compose v2, Python 3.12.11, and uv 0.8.3. From a fresh checkout:

```sh
git clone https://github.com/AamirAlam/AI-SRE.git
cd AI-SRE
cp .env.example .env
docker compose up --build -d --wait
curl -fsS http://127.0.0.1:8000/health/ready
```

The API applies the database migrations on startup. The example credentials and loopback ports are for local development. A pilot deployment needs distinct credentials, explicit service and environment scopes, and an approved signing hop for Alertmanager.

### Submit the synthetic HTTP 500 alert

Run this from the repository root with the example credentials. It signs the sample alert, submits it twice with the same key, and prints the incident's status URL.

```sh
uv run --locked python - <<'PY'
import hmac
import json
from pathlib import Path
from urllib.request import Request, urlopen
from uuid import uuid4

base_url = "http://127.0.0.1:8000"
body = Path("tests/fixtures/alerts/checkout-http-500.json").read_bytes()
signature = hmac.digest(b"local-synthetic-webhook-secret", body, "sha256").hex()
alert = Request(base_url + "/v1/incidents", data=body, headers={
    "Content-Type": "application/json",
    "Idempotency-Key": str(uuid4()),
    "X-Alertmanager-Signature": "sha256=" + signature,
})
with urlopen(alert, timeout=5) as response:
    assert response.status == 202
    accepted = json.load(response)
with urlopen(alert, timeout=5) as response:
    assert response.status == 202 and json.load(response) == accepted

print(json.dumps(accepted, indent=2))
PY
```

Read the status URL with the operator token. Repeat the request after a few seconds if the worker is still processing the alert.

```sh
curl -fsS -H 'Authorization: Bearer local-synthetic-operator-token' \
  http://127.0.0.1:8000/v1/incidents/REPLACE_WITH_RETURNED_ID
```

Expect an inconclusive report that cites the seeded observation and leaves the incident open. To see checkpoint recovery, event replay, and database readiness during an outage, run the [durable worker demo](docs/demo/m0-durable-worker.md).

| Endpoint | Purpose |
| --- | --- |
| `GET /v1/incidents/{id}` | Read current status, findings, and the report. |
| `GET /v1/incidents/{id}/events` | Read timeline events in sequence. Pass `next_cursor` as the next request's `cursor`. |
| `POST /v1/incidents/{id}/cancel` | Request cancellation and retain committed findings. |
| `GET /metrics` | Read scoped Prometheus metrics, including worker progress and queue age. |

These endpoints use the operator Bearer token. Stop the stack with `docker compose down`. It keeps the database volume. Use `docker compose down --volumes` only to reset a disposable local database.

## Contributing

Bug reports, documentation fixes, synthetic incident fixtures, and regression tests are welcome. See the [contribution guide](CONTRIBUTING.md) for setup, checks, and the review process.

License terms are currently unspecified.
