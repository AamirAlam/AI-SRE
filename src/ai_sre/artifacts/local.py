import json
import os
import tempfile
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

from ai_sre.contracts import SeededFindings

INLINE_BYTES = 64 * 1024
ARTIFACT_TTL = timedelta(days=30)


def directory() -> Path:
    path = Path(os.environ.get("EVIDENCE_ARTIFACT_DIR", "var/evidence"))
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.is_symlink() or path.stat().st_mode & 0o077:
        raise ValueError("Evidence artifact directory must be private")
    return path


def checkpoint_payload(findings: SeededFindings, now: datetime) -> dict:
    payload = findings.model_dump(mode="json")
    content = json.dumps(payload, allow_nan=False).encode()
    if len(content) <= INLINE_BYTES:
        return payload

    with tempfile.NamedTemporaryFile(
        dir=directory(), prefix="evidence-", delete=False
    ) as artifact:
        artifact.write(content)
        artifact.flush()
        os.utime(artifact.fileno(), (now.timestamp(), now.timestamp()))
        os.fsync(artifact.fileno())

    return {
        "service": findings.service,
        "environment": findings.environment,
        "alert_started_at": findings.alert_started_at.isoformat(),
        "observations": [],
        "gaps": ["Evidence stored in a private artifact."],
        "artifact": {
            "id": Path(artifact.name).name,
            "sha256": sha256(content).hexdigest(),
            "size_bytes": len(content),
            "content_type": "application/json",
            "expires_at": (now + ARTIFACT_TTL).isoformat(),
        },
    }
