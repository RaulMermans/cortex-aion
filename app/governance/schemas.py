from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.datasets.models import SECRET_KEYS

ProposalStatus = Literal["draft", "pending_approval", "approved", "rejected", "cancelled", "blocked"]
ProposalOrigin = Literal["user", "investigation", "agent_context", "agent_event", "system"]
ValidationOutcome = Literal["none", "validated_local", "external_verification_required", "blocked", "unsupported"]
ExecutionOutcome = Literal["executed", "failed"]
DecisionAction = Literal["approve", "reject"]


def _reject_secrets(value: str) -> str:
    lowered = value.lower()
    if "http://" in lowered or "https://" in lowered or "sig=" in lowered:
        raise ValueError("URLs and signed tokens are not allowed.")
    if any(token in lowered for token in SECRET_KEYS):
        raise ValueError("Credentials are not allowed.")
    return value


class PolicyCheck(BaseModel):
    code: str
    passed: bool
    detail: str


class PolicyDecision(BaseModel):
    action_id: str
    can_propose: bool
    can_approve: bool
    can_dry_run: bool
    can_execute: bool
    deny_by_default: bool = True
    restrictions: list[str] = Field(default_factory=list)
    checks: list[PolicyCheck] = Field(default_factory=list)
    risk: Optional[str] = None
    requires_approval: bool = True
    execution_category: Optional[str] = None


class ActionDefinition(BaseModel):
    id: str
    version: str
    display_name: str
    description: str
    kind: str
    risk: str
    execution_category: str
    required_capabilities: list[str]
    required_provider_types: list[str]
    requires_approval: bool
    supports_dry_run: bool
    enabled: bool
    input_schema: dict[str, Any]
    policy: PolicyDecision


class OriginClaim(BaseModel):
    """Client-supplied origin hints. Authorization is resolved on the server."""

    kind: ProposalOrigin = "user"
    investigation_id: Optional[str] = Field(default=None, max_length=36)
    conversation_id: Optional[str] = Field(default=None, max_length=36)
    turn_id: Optional[str] = Field(default=None, max_length=36)
    event_id: Optional[str] = Field(default=None, max_length=36)
    quality_contract_id: Optional[str] = Field(default=None, max_length=36)
    pipeline_id: Optional[str] = Field(default=None, max_length=36)


class EvidenceRef(BaseModel):
    kind: str = Field(max_length=40)
    id: str = Field(max_length=80)
    label: Optional[str] = Field(default=None, max_length=200)


class ProposalCreateRequest(BaseModel):
    action_id: str = Field(min_length=3, max_length=80)
    payload: dict[str, Any]
    justification: str = Field(min_length=3, max_length=4000)
    origin: OriginClaim = Field(default_factory=OriginClaim)
    evidence: list[EvidenceRef] = Field(default_factory=list)
    connection_id: Optional[str] = Field(default=None, max_length=36)

    @field_validator("justification")
    @classmethod
    def _justification(cls, value: str) -> str:
        return _reject_secrets(value.strip())


class ProposalPatchRequest(BaseModel):
    payload: Optional[dict[str, Any]] = None
    justification: Optional[str] = Field(default=None, min_length=3, max_length=4000)

    @field_validator("justification")
    @classmethod
    def _justification(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        return _reject_secrets(value.strip())


class ProposalDecisionRequest(BaseModel):
    rationale: str = Field(min_length=3, max_length=4000)
    revision: int
    payload_hash: str = Field(min_length=16, max_length=64)

    @field_validator("rationale")
    @classmethod
    def _rationale(cls, value: str) -> str:
        return _reject_secrets(value.strip())


class ProposalSummary(BaseModel):
    id: str
    workspace_id: str
    action_id: str
    action_version: str
    action_name: str
    origin: str
    status: ProposalStatus
    risk: str
    requester_id: str
    justification: str
    validation_outcome: ValidationOutcome
    execution_outcome: Optional[str] = None
    demonstration: bool = False
    created_at: datetime
    updated_at: datetime
    decided_at: Optional[datetime] = None


class ProposalDetail(ProposalSummary):
    origin_ref: dict[str, Any] = Field(default_factory=dict)
    payload: dict[str, Any]
    payload_hash: str
    revision: int
    submitted_revision: Optional[int] = None
    submitted_payload_hash: Optional[str] = None
    evidence: list[EvidenceRef] = Field(default_factory=list)
    policy: PolicyDecision
    provider_type: Optional[str] = None
    connection_id: Optional[str] = None
    validation: Optional[dict[str, Any]] = None
    validated_revision: Optional[int] = None
    executed_resource_id: Optional[str] = None
    decision_rationale: Optional[str] = None
    decided_by: Optional[str] = None
    allowed_transitions: list[str] = Field(default_factory=list)


class ValidationResult(BaseModel):
    outcome: ValidationOutcome
    eligible_for_approval: bool
    eligible_for_execution: bool
    checks: list[PolicyCheck] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class GovernanceAuditEvent(BaseModel):
    id: str
    workspace_id: str
    proposal_id: Optional[str]
    actor_id: str
    category: str
    outcome: str
    action_id: Optional[str]
    summary: str
    context: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class GovernanceOverview(BaseModel):
    pending_count: int
    blocked_count: int
    recent_decisions: list[ProposalSummary]
    enabled_actions: list[ActionDefinition]
    connection_restrictions: list[str]
    recent_activity: list[GovernanceAuditEvent]


class ProposalListResponse(BaseModel):
    proposals: list[ProposalSummary]
    total: int
