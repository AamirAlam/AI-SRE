import asyncio
import json
import os
from datetime import UTC, datetime, timedelta
from hashlib import sha256

from ai_sre.artifacts.local import ARTIFACT_TTL, INLINE_BYTES, checkpoint_payload
from ai_sre.evidence.pilot import capture
from ai_sre.storage.retention import purge_artifacts
from ai_sre.telemetry.seeded import collect

WHEN = datetime(2026, 1, 1, tzinfo=UTC)


def test_scoped_replay_reports_provenance_and_partial_evidence():
    findings = asyncio.run(collect("checkout", "staging", "PythonHttp500", WHEN))
    items = {entry.source: entry for entry in findings.evidence}
    assert set(items) == {"logs", "metrics", "traces", "deploy", "health"}
    assert items["traces"].status == "unavailable"
    assert items["logs"].observed_at < items["deploy"].observed_at
    assert items["logs"].http_status == 500
    assert items["health"].http_status == 200
    assert findings.window_start == WHEN - timedelta(minutes=2)
    assert findings.collected_at >= WHEN
    assert all(
        entry.query and entry.observed_at <= findings.window_end
        for entry in items.values()
    )

    denied = asyncio.run(
        collect("checkout", "staging", "PythonHttp500", WHEN, "other-org")
    )
    assert denied.scope_denied and denied.gaps
    assert not denied.observations and not denied.evidence


def test_raw_fields_are_discarded_before_serialization():
    observation = capture(
        "logs",
        WHEN,
        {
            "authorization": "Bearer secret-marker",
            "user": "private@example.test",
            "message": "a raw message",
            "http_status": 500,
        },
    )
    serialized = observation.model_dump_json()
    assert observation.http_status == 500
    assert "secret-marker" not in serialized
    assert "@example.test" not in serialized
    assert "raw message" not in serialized


def test_private_artifact_over_inline_limit_expires(tmp_path, monkeypatch):
    directory = tmp_path / "private"
    monkeypatch.setenv("EVIDENCE_ARTIFACT_DIR", str(directory))
    now = datetime.now(UTC)
    findings = asyncio.run(collect("checkout", "staging", "PythonHttp500", WHEN))
    assert "artifact" not in checkpoint_payload(findings, now)
    assert not directory.exists()

    findings.gaps.append("x" * INLINE_BYTES)
    envelope = checkpoint_payload(findings, now)
    reference = envelope["artifact"]
    path = directory / reference["id"]
    content = path.read_bytes()
    assert directory.stat().st_mode & 0o077 == 0
    assert path.stat().st_mode & 0o077 == 0
    assert reference["size_bytes"] == len(content)
    assert reference["sha256"] == sha256(content).hexdigest()
    assert json.loads(content) == findings.model_dump(mode="json")
    assert datetime.fromisoformat(reference["expires_at"]) == now + ARTIFACT_TTL
    os.utime(path, (now.timestamp(), now.timestamp()))
    purge_artifacts(now + ARTIFACT_TTL - timedelta(seconds=1))
    assert path.exists()
    purge_artifacts(now + ARTIFACT_TTL + timedelta(seconds=1))
    assert not path.exists()


def test_capture_preserves_generalized_diagnostic_fields():
    observation = capture(
        "logs",
        WHEN,
        {
            "query": "live/loki/error-logs",
            "error_category": "database",
            "summary": "Loki recorded 3 database log entries in the incident window.",
            "signal_count": 3,
            "raw_secret": "do-not-keep",
        },
    )
    assert observation.query == "live/loki/error-logs"
    assert observation.error_category == "database"
    assert observation.summary == "Loki recorded 3 database log entries in the incident window."
    assert observation.signal_count == 3
    assert observation.http_status is None
    assert "do-not-keep" not in observation.model_dump_json()
