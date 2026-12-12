from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.intelligence.schemas import AnalyticalFilter, AnalyticalResult
from app.workspaces.schemas import SLUG_PATTERN

EntityReadiness = Literal[
    "available",
    "unmapped",
    "unverified",
    "invalid_identity",
    "invalid_mapping",
    "registered_not_connected",
    "missing_local_data",
    "unavailable",
    "unpublished",
    "archived",
]

PropertyValueStatus = Literal["ok", "null", "unmapped", "unavailable"]
RelationshipDirection = Literal["forward", "inverse"]


class EntityPropertyDescriptor(BaseModel):
    id: str
    slug: str
    name: str
    semantic_type: str
    required: bool = False
    is_identifier: bool = False
    display_order: int = 0
    mapped: bool = False
    column_name: Optional[str] = None
    column_id: Optional[str] = None


class EntityProvenance(BaseModel):
    provider: str
    dataset_id: Optional[str] = None
    dataset_name: Optional[str] = None
    dataset_version_id: Optional[str] = None
    content_hash: Optional[str] = None
    availability: Optional[str] = None
    provenance_kind: Optional[str] = None
    mapping_status: Optional[str] = None
    ontology_revision_id: Optional[str] = None
    ontology_revision_number: Optional[int] = None


class PublishedEntity(BaseModel):
    id: str
    slug: str
    name: str
    plural_name: str
    description: Optional[str] = None
    icon: str
    identity_property_id: Optional[str] = None
    identity_confirmed: bool = False
    display_property_id: Optional[str] = None
    activity_date_property_id: Optional[str] = None
    readiness: EntityReadiness
    readiness_reason: Optional[str] = None
    record_count: Optional[int] = None
    ontology_revision_id: Optional[str] = None
    properties: list[EntityPropertyDescriptor] = Field(default_factory=list)
    provenance: EntityProvenance
    default_visible_property_ids: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class SemanticPropertyValue(BaseModel):
    property_id: str
    slug: str
    name: str
    semantic_type: str
    value: Optional[Any] = None
    formatted: Optional[str] = None
    status: PropertyValueStatus = "ok"
    column_name: Optional[str] = None


class SemanticRecord(BaseModel):
    workspace_id: str
    ontology_revision_id: str
    entity_type_id: str
    entity_slug: str
    record_identity: Optional[str] = None
    display_label: Optional[str] = None
    properties: list[SemanticPropertyValue] = Field(default_factory=list)
    dataset_id: Optional[str] = None
    dataset_version_id: Optional[str] = None
    provenance: EntityProvenance
    availability: str
    navigable: bool = True
    warnings: list[str] = Field(default_factory=list)


class RecordQueryRequest(BaseModel):
    ontology_revision_id: Optional[str] = None
    search: Optional[str] = Field(default=None, max_length=200)
    filters: list[AnalyticalFilter] = Field(default_factory=list, max_length=16)
    sort_property_id: Optional[str] = None
    sort_dir: Literal["asc", "desc"] = "asc"
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=25, ge=1, le=100)
    visible_property_ids: Optional[list[str]] = None


class RecordQueryResponse(BaseModel):
    entity: PublishedEntity
    records: list[SemanticRecord]
    page: int
    page_size: int
    total: int
    source_row_count: int
    skipped_identity_count: int = 0
    duplicate_identity_count: int = 0
    availability: str
    warnings: list[str] = Field(default_factory=list)


class RelationshipSummary(BaseModel):
    relationship_id: str
    name: str
    inverse_name: Optional[str] = None
    direction: RelationshipDirection
    cardinality: str
    source_entity_type_id: str
    target_entity_type_id: str
    other_entity_type_id: str
    other_entity_slug: str
    other_entity_name: str
    related_count: Optional[int] = None
    status: str
    provenance: EntityProvenance
    warnings: list[str] = Field(default_factory=list)


class RelatedQueryRequest(BaseModel):
    ontology_revision_id: Optional[str] = None
    relationship_id: str
    direction: Optional[RelationshipDirection] = None
    search: Optional[str] = Field(default=None, max_length=200)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=25, ge=1, le=100)


class RelatedQueryResponse(BaseModel):
    relationship: RelationshipSummary
    records: list[SemanticRecord]
    page: int
    page_size: int
    total: Optional[int] = None
    warnings: list[str] = Field(default_factory=list)


class TimelineEntry(BaseModel):
    occurred_on: Optional[str] = None
    date_unknown: bool = False
    date_property_id: str
    date_property_name: str
    entity_type_id: str
    entity_slug: str
    entity_name: str
    record_identity: Optional[str] = None
    display_label: Optional[str] = None
    summary: Optional[str] = None
    dataset_id: Optional[str] = None
    dataset_version_id: Optional[str] = None
    provenance: EntityProvenance


class ContextualMetric(BaseModel):
    metric_id: str
    name: str
    slug: str
    status: str
    value: Optional[str] = None
    currency: Optional[str] = None
    unit: Optional[str] = None
    message: Optional[str] = None
    entity_type_id: Optional[str] = None
    scope: str
    result: Optional[AnalyticalResult] = None


class RecordDetail(BaseModel):
    record: SemanticRecord
    entity: PublishedEntity
    relationships: list[RelationshipSummary]
    contextual_metrics: list[ContextualMetric]
    timeline: list[TimelineEntry]
    limitations: list[str] = Field(default_factory=list)


class AgentEntityContext(BaseModel):
    workspace_id: str
    ontology_revision_id: str
    active_module: str = "customers"
    entity_type_id: str
    entity_slug: str
    record_identity: str
    display_label: Optional[str] = None
    available_relationships: list[dict[str, Any]] = Field(default_factory=list)
    available_contextual_metrics: list[dict[str, Any]] = Field(default_factory=list)
    provenance_references: list[dict[str, Any]] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    agent_status: str = "not_configured"


class ObjectSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    ontology_revision_id: Optional[str] = None
    limit_per_entity: int = Field(default=5, ge=1, le=10)
    limit: int = Field(default=20, ge=1, le=50)


class ObjectSearchHit(BaseModel):
    entity_type_id: str
    entity_slug: str
    entity_name: str
    record_identity: str
    display_label: str
    secondary_label: Optional[str] = None
    workspace_id: str
    ontology_revision_id: str
    href: str


class ObjectSearchResponse(BaseModel):
    query: str
    hits: list[ObjectSearchHit]
    truncated: bool = False
    warnings: list[str] = Field(default_factory=list)


class SegmentWriteRequest(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    slug: Optional[str] = Field(default=None, max_length=64)
    description: Optional[str] = Field(default=None, max_length=2000)
    entity_type_id: str
    ontology_revision_id: Optional[str] = None
    filters: list[AnalyticalFilter] = Field(default_factory=list)
    search: Optional[str] = None
    sort_property_id: Optional[str] = None
    sort_dir: Literal["asc", "desc"] = "asc"
    visible_property_ids: list[str] = Field(default_factory=list)

    @field_validator("slug")
    @classmethod
    def _slug(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        normalized = value.strip().lower()
        if not SLUG_PATTERN.match(normalized):
            raise ValueError("slug must be lowercase alphanumeric with hyphens")
        return normalized


class SegmentPatchRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    description: Optional[str] = None
    filters: Optional[list[AnalyticalFilter]] = None
    search: Optional[str] = None
    sort_property_id: Optional[str] = None
    sort_dir: Optional[Literal["asc", "desc"]] = None
    visible_property_ids: Optional[list[str]] = None
    status: Optional[Literal["active", "archived"]] = None
    adopt_current_revision: bool = False


class EntitySegment(BaseModel):
    id: str
    workspace_id: str
    owner_identity_id: str
    slug: str
    name: str
    description: Optional[str]
    entity_type_id: str
    ontology_revision_id: str
    current_revision_id: Optional[str] = None
    uses_current_revision: bool
    compatible: bool = True
    compatibility_notes: list[str] = Field(default_factory=list)
    filters: list[dict[str, Any]] = Field(default_factory=list)
    search: Optional[str] = None
    sort_property_id: Optional[str] = None
    sort_dir: str = "asc"
    visible_property_ids: list[str] = Field(default_factory=list)
    status: str
    created_at: datetime
    updated_at: datetime
