from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field

from ai_sre.contracts import SeededFindings

Source = Literal["logs", "metrics", "traces", "deploy", "health"]


class Observation(BaseModel):
    source: Source
    query: str
    observed_at: AwareDatetime
    status: Literal["observed", "unavailable", "denied"]
    http_status: Literal[200, 500] | None = None
    error_category: str | None = None
    summary: str | None = None
    signal_count: int | None = None


class PilotFindings(SeededFindings):
    collected_at: AwareDatetime | None = None
    window_start: AwareDatetime | None = None
    window_end: AwareDatetime | None = None
    evidence: list[Observation] = Field(default_factory=list)
    scope_denied: bool = False


def capture(source: Source, event_time: datetime, record: dict) -> Observation:
    # Project the synthetic connector response onto the approved fields.
    # Raw messages, labels, credentials and identifiers never enter findings.
    status = record.get("status", "observed")
    code = record.get("http_status")
    query = record.get("query")
    error_category = record.get("error_category")
    summary = record.get("summary")
    signal_count = record.get("signal_count")
    return Observation(
        source=source,
        query=query if isinstance(query, str) and query else f"synthetic/http-500-v1/{source}",
        observed_at=event_time,
        status=status,
        http_status=code if type(code) is int and code in (200, 500) else None,
        error_category=error_category if isinstance(error_category, str) else None,
        summary=summary if isinstance(summary, str) else None,
        signal_count=signal_count if type(signal_count) is int else None,
    )
