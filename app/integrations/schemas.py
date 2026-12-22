from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.datasets.models import SECRET_KEYS

ProviderType = Literal[
    "local",
    "synthetic",
    "databricks_sql",
    "unity_catalog",
    "adls_gen2",
    "azure_data_factory",
    "delta_gold",
    "foundry",
]
Capability = Literal["discover", "inspect", "verify", "semantic_query", "preview", "operations_observe"]
ConnectionStatus = Literal[
    "not_configured",
    "unverified",
    "verifying",
    "operational",
    "degraded",
    "unavailable",
    "disabled",
]
AssetKind = Literal["catalog", "schema", "table", "container", "path", "pipeline", "file"]


def _reject_secrets(value: str) -> str:
    lowered = value.lower()
    if any(token in lowered for token in SECRET_KEYS) or "://" in lowered or "sig=" in lowered:
        raise ValueError("Secrets, credentials and URLs are not allowed")
    return value


class BindingSummary(BaseModel):
    id: str
    name: str
    provider_type: ProviderType
    capabilities: list[str]
    eligible_resources: list[str]
    compute_sensitive: bool
    origin: str
    configured: bool
    notes: Optional[str] = None


class ConnectionPolicy(BaseModel):
    agent_access: bool = False
    capabilities: list[str] = Field(default_factory=list)
    authorized_resources: list[str] = Field(default_factory=list)
    max_duration_ms: int = Field(default=8_000, ge=250, le=60_000)
    max_result_bytes: int = Field(default=65_536, ge=1_024, le=1_048_576)
    max_rows: int = Field(default=200, ge=1, le=5_000)
    read_only: bool = True


class ConnectionWriteRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    binding_id: str = Field(min_length=2, max_length=80)
    agent_access: bool = False
    capabilities: list[str] = Field(default_factory=list, max_length=12)
    authorized_resources: list[str] = Field(default_factory=list, max_length=80)
    max_duration_ms: int = Field(default=8_000, ge=250, le=60_000)
    max_result_bytes: int = Field(default=65_536, ge=1_024, le=1_048_576)
    max_rows: int = Field(default=200, ge=1, le=5_000)

    @field_validator("name", "binding_id")
    @classmethod
    def _safe(cls, value: str) -> str:
        return _reject_secrets(value.strip())

    @field_validator("authorized_resources")
    @classmethod
    def _resources(cls, value: list[str]) -> list[str]:
        cleaned = []
        for item in value:
            text = _reject_secrets(item.strip())
            if len(text) > 240:
                raise ValueError("resource reference is too long")
            cleaned.append(text)
        return cleaned


class ConnectionPatchRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    enabled: Optional[bool] = None
    agent_access: Optional[bool] = None
    capabilities: Optional[list[str]] = None
    authorized_resources: Optional[list[str]] = None
    max_duration_ms: Optional[int] = Field(default=None, ge=250, le=60_000)
    max_result_bytes: Optional[int] = Field(default=None, ge=1_024, le=1_048_576)
    max_rows: Optional[int] = Field(default=None, ge=1, le=5_000)


class Observation(BaseModel):
    id: str
    capability: str
    outcome: str
    failure_category: Optional[str] = None
    duration_ms: Optional[int] = None
    observed_at: datetime
    stale: bool = False
    notes: Optional[str] = None


class CapabilityReadiness(BaseModel):
    """What one capability last did. A verified connection says nothing about the others."""

    capability: str
    state: Literal[
        "not_configured",
        "unverified",
        "verified",
        "restricted",
        "compute_unavailable",
        "degraded",
        "failed",
        "unsupported",
    ]
    last_observed_at: Optional[datetime] = None
    stale: bool = False
    failure_category: Optional[str] = None
    notes: Optional[str] = None


class ConnectionSummary(BaseModel):
    id: str
    workspace_id: str
    name: str
    provider_type: ProviderType
    binding_id: str
    status: ConnectionStatus
    enabled: bool
    agent_access: bool
    capabilities: list[str]
    authorized_resources: list[str]
    last_verified_at: Optional[datetime] = None
    last_verified_stale: bool = False
    compute_sensitive: bool = False
    labelled_synthetic: bool = False
    readiness: list[CapabilityReadiness] = Field(default_factory=list)
    configuration_revision: int
    updated_at: datetime


class ConnectionDetail(ConnectionSummary):
    policy: ConnectionPolicy
    binding: BindingSummary
    last_success: Optional[dict[str, Any]] = None
    last_failure: Optional[dict[str, Any]] = None
    observations: list[Observation] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class AssetSummary(BaseModel):
    id: str
    kind: AssetKind
    name: str
    qualified_name: str
    authorized: bool
    parent_id: Optional[str] = None
    notes: Optional[str] = None
    provenance: str = "synthetic_demo"


class AssetDetail(AssetSummary):
    columns: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class RegisterAssetRequest(BaseModel):
    asset_id: str = Field(min_length=1, max_length=240)
    name: Optional[str] = Field(default=None, max_length=160)
    slug: Optional[str] = Field(default=None, max_length=64)
    classification: Literal["public", "internal", "confidential", "restricted"] = "internal"
    data_policy_acknowledged: bool = False


class AuditEvent(BaseModel):
    id: str
    connection_id: Optional[str]
    actor_id: str
    category: str
    capability: Optional[str]
    outcome: str
    failure_category: Optional[str] = None
    duration_ms: Optional[int] = None
    created_at: datetime
    evidence_ref: Optional[str] = None


class SemanticQuerySpec(BaseModel):
    aggregation: str
    measure_column: Optional[str] = None
    filters: list[dict[str, Any]] = Field(default_factory=list)
    group_by_columns: list[str] = Field(default_factory=list)
    date_column: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    time_granularity: Optional[str] = None
    currency_column: Optional[str] = None
    null_treatment: str = "skip"
    sort: Optional[str] = None
    limit: Optional[int] = None
    ontology_revision_id: Optional[str] = None
    metric_id: Optional[str] = None
