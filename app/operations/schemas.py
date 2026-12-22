from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.datasets.models import SECRET_KEYS

EvidenceProvenance = Literal[
    "locally_observed",
    "historical_documented",
    "synthetic_demonstration",
    "verified_live",
    "unavailable",
]
PipelineCategory = Literal[
    "azure_data_factory",
    "azure_databricks",
    "lakehouse_transformation",
    "local_onboarding",
    "synthetic_demonstration",
]
PipelineProviderKind = Literal[
    "azure_data_factory",
    "azure_databricks",
    "local_application",
    "synthetic_fixture",
    "external_reference",
]
RunStatus = Literal["queued", "running", "succeeded", "failed", "cancelled", "unknown"]
FreshnessBasis = Literal["last_local_import", "last_dataset_version", "last_verified_source_update"]
FreshnessState = Literal["fresh", "approaching", "stale", "unknown", "no_policy"]
AlertSeverity = Literal["info", "warning", "error"]
LineageKind = Literal[
    "source",
    "dataset",
    "dataset_version",
    "pipeline",
    "entity_mapping",
    "ontology_revision",
    "metric",
    "analytical_view",
    "entity_segment",
    "observation",
]
LineageEdgeType = Literal[
    "physical_processing",
    "declared_pipeline",
    "semantic_mapping",
    "analytical_consumption",
]


class EvidenceRef(BaseModel):
    provenance: EvidenceProvenance
    source: Optional[str] = None
    notes: Optional[str] = None
    details: dict[str, Any] = Field(default_factory=dict)


class AssetRef(BaseModel):
    kind: str
    id: Optional[str] = None
    name: str
    slug: Optional[str] = None
    notes: Optional[str] = None


class TopologyNode(BaseModel):
    id: str
    label: str
    kind: str
    description: Optional[str] = None
    asset: Optional[AssetRef] = None


class TopologyEdge(BaseModel):
    id: str
    source: str
    target: str
    dependency_type: str = "declared_pipeline"


class PipelineTopology(BaseModel):
    nodes: list[TopologyNode] = Field(default_factory=list)
    edges: list[TopologyEdge] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class StageObservation(BaseModel):
    node_id: str
    label: str
    status: Literal["succeeded", "failed", "unknown", "not_executed"] = "unknown"
    notes: Optional[str] = None


class PipelineSummary(BaseModel):
    id: str
    workspace_id: str
    name: str
    description: Optional[str]
    provider_kind: str
    category: str
    external_reference: Optional[str]
    provenance: EvidenceRef
    status: str
    latest_run_status: Optional[str] = None
    latest_run_id: Optional[str] = None
    latest_run_completed_at: Optional[datetime] = None
    provider_availability: str
    source_assets: list[AssetRef] = Field(default_factory=list)
    output_assets: list[AssetRef] = Field(default_factory=list)


class PipelineDetail(PipelineSummary):
    topology: PipelineTopology
    limitations: list[str] = Field(default_factory=list)


class PipelineRunSummary(BaseModel):
    id: str
    workspace_id: str
    pipeline_id: str
    pipeline_name: str
    run_key: str
    status: RunStatus
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    provenance: EvidenceRef
    source_reference: Optional[str] = None


class PipelineRunDetail(PipelineRunSummary):
    stages: list[StageObservation] = Field(default_factory=list)
    input_stats: dict[str, Any] = Field(default_factory=dict)
    output_stats: dict[str, Any] = Field(default_factory=dict)
    quality_observations: list[dict[str, Any]] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class PipelineWriteRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: Optional[str] = Field(default=None, max_length=2000)
    provider_kind: PipelineProviderKind
    category: PipelineCategory
    external_reference: Optional[str] = Field(default=None, max_length=240)
    source_assets: list[AssetRef] = Field(default_factory=list, max_length=40)
    output_assets: list[AssetRef] = Field(default_factory=list, max_length=40)
    topology: Optional[PipelineTopology] = None
    notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("external_reference", "name", "description", "notes")
    @classmethod
    def _no_secrets(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        lowered = value.lower()
        if "http://" in lowered or "https://" in lowered or "sig=" in lowered:
            raise ValueError("Pipeline metadata must not include URLs or signed tokens.")
        if any(token in lowered for token in SECRET_KEYS):
            raise ValueError("Pipeline metadata must not include credentials.")
        return value


class PipelinePatchRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = Field(default=None, max_length=2000)
    status: Optional[Literal["active", "archived"]] = None
    notes: Optional[str] = Field(default=None, max_length=2000)


class LineageNode(BaseModel):
    id: str
    kind: LineageKind
    label: str
    href: Optional[str] = None
    provenance: EvidenceProvenance
    status: Optional[str] = None
    details: dict[str, Any] = Field(default_factory=dict)


class LineageEdge(BaseModel):
    id: str
    source: str
    target: str
    edge_type: LineageEdgeType
    label: str


class LineageGraph(BaseModel):
    nodes: list[LineageNode] = Field(default_factory=list)
    edges: list[LineageEdge] = Field(default_factory=list)
    selected_id: Optional[str] = None
    upstream: list[str] = Field(default_factory=list)
    downstream: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    truncated: bool = False


class QualityRuleResult(BaseModel):
    contract_id: str
    contract_name: str
    dataset_id: str
    dataset_name: str
    dataset_slug: str
    version_id: Optional[str]
    rule_id: str
    kind: str
    column: Optional[str]
    status: str
    violation_count: Optional[int] = None
    evaluated_record_count: Optional[int] = None
    evaluated_at: Optional[datetime] = None
    evaluation_scope: Optional[str] = None
    provenance: EvidenceProvenance
    source_reference: Optional[str] = None
    description: Optional[str] = None


class QuarantineEvidence(BaseModel):
    kind: Literal["historical_summary", "contract_violations", "registered_dataset"]
    title: str
    record_count: Optional[int]
    accessible: bool
    provenance: EvidenceProvenance
    source_reference: Optional[str] = None
    notes: str
    dataset_id: Optional[str] = None
    hub_href: Optional[str] = None


class QualityOverview(BaseModel):
    datasets_total: int
    datasets_with_profiles: int
    datasets_without_profiles: int
    contracts_defined: int
    latest_validations: int
    rules_evaluated: int
    rules_passed: int
    rules_failed: int
    rules_not_evaluated: int
    mapping_observations: int
    denominators: dict[str, str]
    rules: list[QualityRuleResult] = Field(default_factory=list)
    quarantine: list[QuarantineEvidence] = Field(default_factory=list)
    schema_changes: list[dict[str, Any]] = Field(default_factory=list)
    connected_sources: list[ConnectedSourceQuality] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class FreshnessPolicyWrite(BaseModel):
    dataset_id: str
    basis: FreshnessBasis
    expected_interval_seconds: int = Field(ge=60, le=365 * 24 * 3600)
    warning_threshold_seconds: int = Field(ge=0, le=365 * 24 * 3600)
    enabled: bool = True


class FreshnessStatus(BaseModel):
    dataset_id: str
    dataset_name: str
    dataset_slug: str
    policy_id: Optional[str]
    state: FreshnessState
    basis: Optional[str] = None
    evaluated_at: datetime
    observed_at: Optional[datetime] = None
    age_seconds: Optional[int] = None
    expected_interval_seconds: Optional[int] = None
    warning_threshold_seconds: Optional[int] = None
    provenance: EvidenceProvenance
    notes: str


class OperationalAlert(BaseModel):
    id: str
    title: str
    severity: AlertSeverity
    category: str
    resource_kind: str
    resource_id: Optional[str]
    resource_label: Optional[str]
    evidence_reference: Optional[str]
    evaluated_at: Optional[datetime]
    provenance: EvidenceProvenance
    recommended_action: str
    acknowledged: bool = False
    acknowledged_at: Optional[datetime] = None
    acknowledged_by: Optional[str] = None
    active: bool = True


class AlertAckRequest(BaseModel):
    note: Optional[str] = Field(default=None, max_length=500)


class ProviderHealthItem(BaseModel):
    id: str
    title: str
    implementation_status: str
    configuration_status: str
    connectivity: str
    last_observed: Optional[datetime] = None
    provenance: EvidenceProvenance
    notes: str


class ObservedRun(BaseModel):
    """One pipeline run as its provider reported it. Kept apart from historical run evidence."""

    observation_id: str
    connection_id: str
    pipeline_name: str
    run_id: str
    status: RunStatus
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    error: Optional[str] = None
    observed_at: datetime
    provenance: EvidenceProvenance


class ObservedSource(BaseModel):
    connection_id: str
    name: str
    provenance: EvidenceProvenance
    state: str
    last_observed_at: Optional[datetime] = None
    message: Optional[str] = None


class ObservedRuns(BaseModel):
    sources: list[ObservedSource] = Field(default_factory=list)
    runs: list[ObservedRun] = Field(default_factory=list)


class ConnectedSourceQuality(BaseModel):
    dataset_id: str
    dataset_name: str
    availability: str
    state: str
    last_observed_at: Optional[datetime] = None
    failure_category: Optional[str] = None
    source_version: Optional[str] = None
    data_through: Optional[str] = None
    notes: str


class OperationsOverview(BaseModel):
    pipelines: int
    runs_with_evidence: int
    latest_outcomes: list[PipelineRunSummary] = Field(default_factory=list)
    quality_failed_rules: int
    active_alerts: int
    freshness_unknown: int
    azure_live: bool = False
    observed: ObservedRuns = Field(default_factory=ObservedRuns)
    provenance_notes: list[str] = Field(default_factory=list)


class OperationsContext(BaseModel):
    workspace_id: str
    agent_status: Literal["not_configured"] = "not_configured"
    pipelines: list[dict[str, Any]] = Field(default_factory=list)
    recent_observations: list[dict[str, Any]] = Field(default_factory=list)
    latest_quality: list[dict[str, Any]] = Field(default_factory=list)
    failed_contracts: list[dict[str, Any]] = Field(default_factory=list)
    freshness_limitations: list[str] = Field(default_factory=list)
    provider_availability: list[dict[str, Any]] = Field(default_factory=list)
    lineage_references: list[dict[str, Any]] = Field(default_factory=list)
    active_alerts: list[dict[str, Any]] = Field(default_factory=list)
    evidence_provenance: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    untrusted_fields: list[str] = Field(
        default_factory=lambda: ["pipeline.description", "observation.description", "alert.title"]
    )
