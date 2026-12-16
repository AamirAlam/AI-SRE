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

The worker defaults to a scripted provider, so the demo runs without model credentials or spend. Claude and OpenAI are optional providers and use the same PostgreSQL budget reservations and evidence checks. Live provider evaluation, richer telemetry and cited diagnosis, and independent recovery verification are tracked in the [pilot milestones](spec.md#134-milestones-m0m5).

## Quick start

Use this setup to run the API, worker, and PostgreSQL locally and run tests from your checkout. Install Git, Docker with Compose v2, and uv 0.8.3. Start Docker before running the Compose commands. The project uses Python 3.12.11.

### Clone and install dependencies

```sh
git clone --branch dev https://github.com/AamirAlam/AI-SRE.git
cd AI-SRE
cp .env.example .env
uv python install 3.12.11
uv sync --locked
```

For the synthetic alert below, keep the local defaults from `.env.example`. Compose uses them for PostgreSQL authentication, webhook signing, and operator access. The scripted worker runs without an AI provider key or model spend.

### Verify your environment

Run these checks from the repository root after creating `.env`:

```sh
docker compose config --quiet
uv run --locked pytest -q tests/investigation/test_environment.py
```

The Compose check validates your local configuration and reports missing required settings without printing resolved credentials. The unit tests use dummy values to check the API and worker startup rules, including missing database and API credentials and missing or blank Claude settings.

To use a live provider, set `MODEL_PROVIDER` to `claude` or `openai` and fill in that provider's block in [`.env.example`](.env.example) in your local `.env`. For OpenAI, set `OPENAI_MODEL` to an exact model ID that supports Structured Outputs in the Responses API. Set the input and output prices in USD per million tokens for that model, a price revision label, and the monthly organization cap in USD.

```sh
# Claude
AI_SRE_CHECK_CLAUDE_ENV=1 uv run --locked --env-file .env \
  pytest -q tests/investigation/test_environment.py

# OpenAI
AI_SRE_CHECK_OPENAI_ENV=1 uv run --locked --env-file .env \
  pytest -q tests/investigation/test_environment.py
```

Run the check for your selected provider. It fails if the provider is unselected or a required setting is missing, blank, or invalid. It makes no provider requests. Key authentication and model access require a separate live check. Compose passes the provider settings to the worker. Use `MODEL_PROVIDER=scripted` for the offline demo.

### Start the local stack

```sh
docker compose up --build -d --wait
docker compose ps
curl -fsS http://127.0.0.1:8000/health/ready
```

The API applies database migrations on startup and listens on `127.0.0.1:8000`. PostgreSQL is available to host tools on `127.0.0.1:54329`. A successful readiness check confirms that the API can reach the database. If startup fails, inspect `docker compose logs --tail=100 postgres api worker`.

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

### Follow the investigation in the browser

Open [the local incident monitor](http://127.0.0.1:8000/monitor/) to see the latest 50 incidents in scope. The list refreshes automatically. Choose an incident to see its acknowledgement, investigation stage, timeline, and the evidence and next safe check when a report is available.

The loopback-only Compose setup enables browser reads for the monitor. Keep `LOCAL_MONITOR=0` outside a local setup and use the operator-authenticated API with your access controls.

| Endpoint | Purpose |
| --- | --- |
| `GET /v1/incidents/{id}` | Read current status, findings, and the report. |
| `GET /v1/incidents/{id}/events` | Read timeline events in sequence. Pass `next_cursor` as the next request's `cursor`. |
| `POST /v1/incidents/{id}/cancel` | Request cancellation and retain committed findings. |
| `GET /metrics` | Read scoped Prometheus metrics, including worker progress and queue age. |

These endpoints use the operator Bearer token. Stop the stack with `docker compose down`. It keeps the database volume. Use `docker compose down --volumes` only to reset a disposable local database.

### Develop and test

Edit files in your checkout. Rerun `docker compose up --build -d --wait` to run your changed code in the containers. Use `docker compose logs -f api worker` to follow the API and investigation worker during the synthetic alert.

```sh
uv run ruff check .
uv run pytest -m 'not integration and not paid'
docker compose up -d --wait postgres
uv run pytest -m 'integration and not paid'
```

The integration tests create and remove isolated schemas in the disposable local PostgreSQL database. If you changed the database password or use a different local test database, set `TEST_DATABASE_URL` to its `postgresql+psycopg://` URL with a user that can create schemas. See the [contribution guide](CONTRIBUTING.md) for branches and pull requests.

## Contributing

Bug reports, documentation fixes, synthetic incident fixtures, and regression tests are welcome. See the [contribution guide](CONTRIBUTING.md) for setup, checks, and the review process.

License terms are currently unspecified.
