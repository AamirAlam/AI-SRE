from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints

ScopeLabel = Annotated[
    str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$")
]
AlertName = Annotated[
    str, StringConstraints(pattern=r"^[A-Za-z_][A-Za-z0-9_:-]{0,127}$")
]
Fingerprint = Annotated[str, StringConstraints(pattern=r"^[0-9a-fA-F]{1,64}$")]
IssueCategory = Literal[
    "http_500",
    "database",
    "upstream_api",
    "timeout",
    "unhandled_exception",
    "worker_queue",
    "resource_exhaustion",
    "other",
]
IssueSeverity = Literal["critical", "high", "warning", "info"]


class AlertLabels(BaseModel):
    service: ScopeLabel
    environment: ScopeLabel
    alertname: AlertName
    category: IssueCategory | None = None
    severity: IssueSeverity | None = None


class Alert(BaseModel):
    status: Literal["firing"]
    labels: AlertLabels
    startsAt: AwareDatetime
    fingerprint: Fingerprint | None = None
    annotations: dict[str, str] | None = None


class AlertmanagerWebhook(BaseModel):
    status: Literal["firing"]
    alerts: Annotated[list[Alert], Field(min_length=1, max_length=1)]


class SeededFindings(BaseModel):
    schema_version: Literal[1] = 1
    source: Literal["synthetic/http-500-v1", "synthetic/backend-issue-v1"] = (
        "synthetic/http-500-v1"
    )
    service: ScopeLabel
    environment: ScopeLabel
    alert_started_at: AwareDatetime
    observations: list[str]
    gaps: list[str]


class SeededReport(BaseModel):
    schema_version: Literal[1] = 1
    adapter: Literal["scripted-fake-v1", "claude-v1", "openai-v1"] = "scripted-fake-v1"
    classification: Literal["inconclusive"] = "inconclusive"
    summary: str
    evidence_references: list[str]
    handoff: str
    reason: str | None = None


HttpUrl = Annotated[
    str,
    StringConstraints(
        pattern=r"^https?://[^\s]{1,504}$",
        max_length=512,
    ),
]


class AppRegistration(BaseModel):
    service: ScopeLabel
    environment: ScopeLabel
    health_url: HttpUrl | None = None
    prometheus_url: HttpUrl | None = None
    loki_url: HttpUrl | None = None


class DeployEventIn(BaseModel):
    service: ScopeLabel
    environment: ScopeLabel
    version: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    commit_sha: Annotated[str, StringConstraints(pattern=r"^[0-9a-fA-F]{7,64}$")] | None = None
    deployed_at: AwareDatetime | None = None


class SimpleAlertIn(BaseModel):
    alertname: AlertName = "PythonHttp500"
    starts_at: AwareDatetime | None = None
    fingerprint: Fingerprint | None = None
    category: IssueCategory | None = None
    severity: IssueSeverity | None = None
    summary: Annotated[str, StringConstraints(max_length=512)] | None = None
    error_message: Annotated[str, StringConstraints(max_length=2000)] | None = None
    component: ScopeLabel | None = None
