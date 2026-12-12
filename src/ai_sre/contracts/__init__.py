from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints

ScopeLabel = Annotated[
    str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$")
]
AlertName = Annotated[
    str, StringConstraints(pattern=r"^[A-Za-z_][A-Za-z0-9_:-]{0,127}$")
]
Fingerprint = Annotated[str, StringConstraints(pattern=r"^[0-9a-fA-F]{1,64}$")]


class AlertLabels(BaseModel):
    service: ScopeLabel
    environment: ScopeLabel
    alertname: AlertName


class Alert(BaseModel):
    status: Literal["firing"]
    labels: AlertLabels
    startsAt: AwareDatetime
    fingerprint: Fingerprint | None = None


class AlertmanagerWebhook(BaseModel):
    status: Literal["firing"]
    alerts: Annotated[list[Alert], Field(min_length=1, max_length=1)]
