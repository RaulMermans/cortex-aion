"""HTTP contracts for the platform API. Investigation payloads match the v0.2 shape."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

CapabilityState = Literal["available", "historical", "demo", "unavailable", "planned"]
ProvenanceKind = Literal[
    "synthetic_demo",
    "historical_documented",
    "live_azure",
    "unavailable",
    "planned",
    "n/a",
]


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "cortex-aion-api"
    version: str


class ProviderStatus(BaseModel):
    id: str
    available: bool
    reason: Optional[str] = None
    detail: Optional[str] = None


class SystemStatus(BaseModel):
    environment: str
    mode: str
    version: str
    api: Literal["ready"] = "ready"
    azure_configured: bool
    data_provider: ProviderStatus
    agent_provider: ProviderStatus


class Capability(BaseModel):
    id: str
    title: str
    state: CapabilityState
    provenance: ProvenanceKind
    notes: str


class CapabilitiesResponse(BaseModel):
    capabilities: list[Capability]


class WorkspaceSummary(BaseModel):
    """Sprint 01 catalog shape. Sprint 02 workspace payloads live in app.workspaces.schemas."""

    id: str
    title: str
    kind: str
    state: Literal["active", "historical", "planned"]
    notes: str


class WorkspacesResponse(BaseModel):
    workspaces: list[WorkspaceSummary]
    persistence: Literal["none", "sqlite"] = "sqlite"


class EvidenceRow(BaseModel):
    unique_key: str
    agency: str
    complaint_type: str
    status: str
    closed_date: str
    quality_reason: str


class InvestigationCase(BaseModel):
    id: str
    agency: str
    title: str
    affected: int
    agency_total: int
    exception_rate: float
    categories: dict[str, int]
    finding: str
    recommendation: str
    limitation: str
    evidence: list[dict[str, Any]] = Field(default_factory=list)


class Provenance(BaseModel):
    mode: str
    sources: list[dict[str, Any]] = Field(default_factory=list)
    scope: str


class InvestigationReport(BaseModel):
    batch_records: int
    silver_records: int
    quarantine_records: int
    closure_exceptions: int
    other_exceptions: int
    cases: list[InvestigationCase]
    provenance: Provenance


class AgentAvailability(BaseModel):
    id: str = "microsoft-foundry"
    available: bool = False
    reason: str = "not_configured"
    detail: str


class AgentMessage(BaseModel):
    conversation_id: Optional[str] = None
    workspace_id: Optional[str] = None
    content: str
    evidence_refs: list[str] = Field(default_factory=list)


class ErrorBody(BaseModel):
    detail: str
