# M0 durable worker demo

Run this in a disposable Compose environment from the repository root. The demo uses `tests/fixtures/alerts/checkout-http-500.json`, `seeded-findings-v1`, and `seeded-report-v1`.

## Start and submit

```sh
cp .env.example .env
SYNTHETIC_CHECKPOINT_PAUSE_SECONDS=120 docker compose up --build -d
curl --retry 15 --retry-all-errors --retry-delay 1 -fsS http://127.0.0.1:8000/health/ready
```

Run the [synthetic alert submission](../../README.md#submit-the-synthetic-http-500-alert). Its second submission uses the same idempotency key and asserts the original 202 response. Set the path from the returned `status_url` and inspect the status and first timeline page.

```sh
base=http://127.0.0.1:8000
incident=/v1/incidents/REPLACE_WITH_RETURNED_ID
auth='Authorization: Bearer local-synthetic-operator-token'
curl -fsS -H "$auth" "$base$incident"
curl -fsS -H "$auth" "$base$incident/events?limit=2"
```

## Crash and restart the worker

```sh
docker compose logs -f worker
```

When the log shows `checkpoint_committed` for the first attempt, exit log follow with Ctrl-C. Confirm the incident stage is `reporting` and `findings` are present, then kill and start the worker.

```sh
curl -fsS -H "$auth" "$base$incident"
docker compose kill -s SIGKILL worker
docker compose start worker
docker compose logs -f worker
```

Allow up to 75 seconds from the kill for lease expiry, retry backoff, and the worker's next poll. Look for `lease_claimed` with `attempt` 2 and `resumed` true, then `report_committed`. The pause is applied only on the first attempt. Exit log follow and read the result and second page.

```sh
curl -fsS -H "$auth" "$base$incident"
curl -fsS -H "$auth" "$base$incident/events?cursor=2&limit=2"
curl -fsS -H "$auth" "$base$incident/events?cursor=4&limit=2"
curl -fsS -H "$auth" "$base/metrics"
```

Expect one incident with `occurrences` 1, one evidence checkpoint, and one `investigation_completed` event. The two `lease_claimed` events contain distinct attempts. The completed report references the checkpoint and gives a handoff. The synthetic fixture illustrates the symptom and leaves the cause and recovery unresolved.

## Verify readiness during database loss

```sh
docker compose stop postgres
curl -si --max-time 8 "$base/health/live"
curl -si --max-time 8 "$base/health/ready"
docker compose start postgres
curl --retry 15 --retry-all-errors --retry-delay 1 -fsS "$base/health/ready"
curl -fsS -H "$auth" "$base$incident"
```

Expect HTTP 200 on liveness and 503 on readiness while PostgreSQL is stopped. Readiness returns to 200 after restart. The original completed report is still available. The worker's integration tests exercise three-attempt exhaustion, stale commits, cancellation with retained findings, concurrent workers, and the queue-age threshold.

## Reset

To return to ordinary operation, rerun `docker compose up -d` without the checkpoint pause. To remove the disposable demo database along with the containers, run `docker compose down --volumes`. Save the tested Git revision, configuration, fixture identifiers, observed steps, and any unverified results with the milestone evidence.
