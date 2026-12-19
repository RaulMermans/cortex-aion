"""Typed action registry. Not a general function runner."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Optional, Type

from pydantic import BaseModel, Field, field_validator

from app.datasets.models import SECRET_KEYS
from app.governance.errors import ActionNotFound

ActionKind = Literal["application_local", "external_provider", "unsupported"]
RiskClass = Literal["low", "medium", "high"]


def _reject_secrets(value: str) -> str:
    lowered = value.lower()
    if "http://" in lowered or "https://" in lowered or "sig=" in lowered:
        raise ValueError("URLs and signed tokens are not allowed.")
    if any(token in lowered for token in SECRET_KEYS):
        raise ValueError("Credentials are not allowed.")
    return value


class FollowUpPayload(BaseModel):
    investigation_id: str = Field(min_length=8, max_length=36)
    description: str = Field(min_length=3, max_length=2000)
    assigned_identity: Optional[str] = Field(default=None, max_length=64)
    due_date: Optional[datetime] = None
    decision_id: Optional[str] = Field(default=None, max_length=36)

    @field_validator("description")
    @classmethod
    def _description(cls, value: str) -> str:
        return _reject_secrets(value.strip())


class PipelineRerunPayload(BaseModel):
    pipeline_id: str = Field(min_length=8, max_length=36)
    connection_id: Optional[str] = Field(default=None, max_length=36)
    reason: str = Field(min_length=3, max_length=2000)

    @field_validator("reason")
    @classmethod
    def _reason(cls, value: str) -> str:
        return _reject_secrets(value.strip())


class UnsupportedPayload(BaseModel):
    note: str = Field(default="This action is not available.", max_length=200)


@dataclass(frozen=True)
class RegisteredAction:
    id: str
    version: str
    display_name: str
    description: str
    kind: ActionKind
    risk: RiskClass
    execution_category: ActionKind
    required_capabilities: tuple[str, ...]
    required_provider_types: tuple[str, ...]
    requires_approval: bool
    supports_dry_run: bool
    enabled: bool
    payload_model: Type[BaseModel]


ACTIONS: tuple[RegisteredAction, ...] = (
    RegisteredAction(
        id="investigation.follow_up",
        version="1",
        display_name="Record investigation follow-up",
        description="Create an application-local follow-up on an existing investigation after approval.",
        kind="application_local",
        risk="low",
        execution_category="application_local",
        required_capabilities=(),
        required_provider_types=(),
        requires_approval=True,
        supports_dry_run=True,
        enabled=True,
        payload_model=FollowUpPayload,
    ),
    RegisteredAction(
        id="pipeline.rerun_request",
        version="1",
        display_name="Request pipeline rerun",
        description="Propose an Azure pipeline rerun. Dry-run validates locally; the application never starts the pipeline.",
        kind="external_provider",
        risk="high",
        execution_category="external_provider",
        required_capabilities=("operations_observe",),
        required_provider_types=("data_factory", "synthetic"),
        requires_approval=True,
        supports_dry_run=True,
        enabled=True,
        payload_model=PipelineRerunPayload,
    ),
    RegisteredAction(
        id="azure.unrestricted_mutate",
        version="1",
        display_name="Unrestricted Azure mutation",
        description="Unsupported. Cortex Aion does not expose arbitrary Azure or SQL execution.",
        kind="unsupported",
        risk="high",
        execution_category="unsupported",
        required_capabilities=(),
        required_provider_types=(),
        requires_approval=True,
        supports_dry_run=False,
        enabled=False,
        payload_model=UnsupportedPayload,
    ),
)

_BY_ID = {item.id: item for item in ACTIONS}


def get_action(action_id: str) -> RegisteredAction:
    action = _BY_ID.get(action_id)
    if action is None:
        raise ActionNotFound(f"Unknown action: {action_id}")
    return action


def parse_payload(action: RegisteredAction, payload: dict[str, Any]) -> dict[str, Any]:
    return action.payload_model.model_validate(payload).model_dump(mode="json")
