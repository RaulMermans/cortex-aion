from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.datasets.models import SECRET_KEYS
from app.intelligence.schemas import AnalyticalQuery, CompareWith

ConversationStatus = Literal["active", "archived"]
MessageRole = Literal["user", "assistant", "system"]
TurnStatus = Literal["created", "awaiting_provider", "processing", "completed", "failed", "unavailable"]
ProviderMode = Literal["foundry_unavailable", "development_harness", "foundry"]
ResourceType = Literal[
    "none",
    "metric",
    "analytical_query",
    "entity_type",
    "entity_record",
    "dataset",
    "dataset_version",
    "pipeline",
    "pipeline_run",
    "quality_contract",
    "operational_observation",
    "investigation",
    "ontology_revision",
]
HarnessScenario = Literal["horizon_metric", "retailsur_investigation", "provider_unavailable"]


def _reject_secrets(value: str) -> str:
    lowered = value.lower()
    if "http://" in lowered or "https://" in lowered or "sig=" in lowered:
        raise ValueError("URLs and signed tokens are not allowed.")
    if any(token in lowered for token in SECRET_KEYS):
        raise ValueError("Credentials are not allowed.")
    return value


class ResourceAttachment(BaseModel):
    resource_type: ResourceType = "none"
    resource_id: Optional[str] = Field(default=None, max_length=120)
    ontology_revision_id: Optional[str] = Field(default=None, max_length=36)
    dataset_version_id: Optional[str] = Field(default=None, max_length=36)
    entity_type_id: Optional[str] = Field(default=None, max_length=80)
    record_identity: Optional[str] = Field(default=None, max_length=120)
    relationship_id: Optional[str] = Field(default=None, max_length=36)
    relationship_direction: Optional[Literal["forward", "inverse"]] = None
    metric_id: Optional[str] = Field(default=None, max_length=80)
    dataset_id: Optional[str] = Field(default=None, max_length=36)
    pipeline_id: Optional[str] = Field(default=None, max_length=36)
    investigation_id: Optional[str] = Field(default=None, max_length=36)
    label: Optional[str] = Field(default=None, max_length=200)
    # For analytical_query: what to calculate, never a value. The server runs it with the agent's own permissions.
    query: Optional[AnalyticalQuery] = None
    compare: CompareWith = "none"
    point_key: Optional[str] = Field(default=None, max_length=200)
    point_split: Optional[str] = Field(default=None, max_length=200)


class ContextResolveRequest(BaseModel):
    active_module: str = Field(default="overview", max_length=40)
    resource: ResourceAttachment = Field(default_factory=ResourceAttachment)


class EvidenceReference(BaseModel):
    id: Optional[str] = None
    kind: str
    title: Optional[str] = None
    source_reference: Optional[str] = None
    resource_id: Optional[str] = None
    ontology_revision_id: Optional[str] = None
    dataset_version_id: Optional[str] = None
    provenance: Optional[str] = None
    authorized: bool = True
    verified: bool = True


class MessageCitation(BaseModel):
    evidence_id: str
    verified: bool
    kind: Optional[str] = None
    title: Optional[str] = None
    provenance: Optional[str] = None
    ontology_revision_id: Optional[str] = None
    dataset_version_id: Optional[str] = None


class ToolDefinition(BaseModel):
    name: str
    description: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    required_capability: str
    authorization: str = "workspace_member"
    read_only: bool = True
    mutation: bool = False
    max_input_bytes: int = 8_192
    max_output_items: int = 40
    error_contract: str = "structured_failure"


class ToolResult(BaseModel):
    tool_name: str
    execution_id: str
    status: Literal["ok", "failed", "unavailable", "rejected"]
    data: dict[str, Any] = Field(default_factory=dict)
    evidence_references: list[EvidenceReference] = Field(default_factory=list)
    provenance: Optional[str] = None
    limitations: list[str] = Field(default_factory=list)
    truncated: bool = False
    computed_at: datetime
    error_code: Optional[str] = None
    error_detail: Optional[str] = None


class ToolExecuteRequest(BaseModel):
    tool_name: str = Field(min_length=1, max_length=80)
    arguments: dict[str, Any] = Field(default_factory=dict)


class WorkspaceContextBlock(BaseModel):
    workspace_id: str
    workspace_name: str
    workspace_slug: str
    actor_identity: str
    active_module: str
    provider_status: str
    harness_enabled: bool
    available_capabilities: list[str] = Field(default_factory=list)


class SemanticContextBlock(BaseModel):
    published_ontology_revision: Optional[str] = None
    published_revision_number: Optional[int] = None
    relevant_entity_types: list[dict[str, Any]] = Field(default_factory=list)
    relevant_metric_definitions: list[dict[str, Any]] = Field(default_factory=list)
    relevant_relationships: list[dict[str, Any]] = Field(default_factory=list)
    status: str = "unpublished"
    limitations: list[str] = Field(default_factory=list)


class ResourceContextBlock(BaseModel):
    selected_resource_type: ResourceType = "none"
    selected_resource_reference: Optional[str] = None
    dataset_version: Optional[str] = None
    ontology_revision_id: Optional[str] = None
    relevant_evidence: list[dict[str, Any]] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    truncated: bool = False
    untrusted_fields: list[str] = Field(default_factory=list)


class AssembledContext(BaseModel):
    workspace: WorkspaceContextBlock
    semantic: SemanticContextBlock
    resource: ResourceContextBlock
    freshness: dict[str, str] = Field(default_factory=dict)
    control: dict[str, Any] = Field(default_factory=dict)
    untrusted: dict[str, Any] = Field(default_factory=dict)


class ConversationCreateRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=160)
    resource: ResourceAttachment = Field(default_factory=ResourceAttachment)
    active_module: str = Field(default="agent", max_length=40)

    @field_validator("title")
    @classmethod
    def _title(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        return _reject_secrets(value.strip()) or None


class ConversationPatchRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=160)
    archived: Optional[bool] = None

    @field_validator("title")
    @classmethod
    def _title(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        return _reject_secrets(value.strip())


class TurnCreateRequest(BaseModel):
    content: str = Field(min_length=1, max_length=8000)
    active_module: str = Field(default="agent", max_length=40)
    resource: ResourceAttachment = Field(default_factory=ResourceAttachment)
    harness_scenario: Optional[HarnessScenario] = None
    idempotency_key: Optional[str] = Field(default=None, max_length=80)

    @field_validator("content")
    @classmethod
    def _content(cls, value: str) -> str:
        return _reject_secrets(value.strip())


class ConversationSummary(BaseModel):
    id: str
    workspace_id: str
    owner_identity: str
    title: str
    status: ConversationStatus
    provider_mode: ProviderMode
    external_conversation_ref: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    archived_at: Optional[datetime] = None
    message_count: int = 0


class ConversationMessage(BaseModel):
    id: str
    conversation_id: str
    role: MessageRole
    content: str
    delivery_status: str
    turn_id: Optional[str] = None
    created_at: datetime
    demonstration: bool = False
    citations: list[MessageCitation] = Field(default_factory=list)


class ExecutionEvent(BaseModel):
    id: str
    turn_id: str
    sequence: int
    event_type: str
    tool_name: Optional[str] = None
    status: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class AgentTurn(BaseModel):
    id: str
    conversation_id: str
    user_message_id: str
    provider_mode: ProviderMode
    status: TurnStatus
    harness_scenario: Optional[str] = None
    started_at: datetime
    completed_at: Optional[datetime] = None
    error_code: Optional[str] = None
    error_detail: Optional[str] = None
    context: AssembledContext
    events: list[ExecutionEvent] = Field(default_factory=list)
    demonstration: bool = False
    evidence_references: list[EvidenceReference] = Field(default_factory=list)


class ConversationDetail(ConversationSummary):
    messages: list[ConversationMessage] = Field(default_factory=list)
    turns: list[AgentTurn] = Field(default_factory=list)


class AgentStatusResponse(BaseModel):
    application_available: bool
    foundry_connected: bool
    harness_enabled: bool
    provider: dict[str, Any]
    tools: list[ToolDefinition] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    pending_integration: list[str] = Field(default_factory=list)
    development_mode: bool = True
    foundry_tools_enabled: bool = False
    streaming: Literal["not_implemented"] = "not_implemented"
