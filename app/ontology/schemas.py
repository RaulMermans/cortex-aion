from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.workspaces.schemas import SLUG_PATTERN


class MetricFilterInput(BaseModel):
    property_id: Optional[str] = None
    property_slug: Optional[str] = None
    operator: Literal["eq", "neq", "contains", "gt", "gte", "lt", "lte", "is_null", "is_not_null"]
    value: Optional[Any] = None


class PropertyInput(BaseModel):
    id: Optional[str] = None
    name: str = Field(min_length=1, max_length=160)
    slug: Optional[str] = Field(default=None, max_length=64)
    description: Optional[str] = Field(default=None, max_length=2000)
    semantic_type: Literal[
        "identifier",
        "text",
        "integer",
        "decimal",
        "boolean",
        "date",
        "timestamp",
        "currency_amount",
        "currency_code",
        "category",
        "percentage",
    ]
    required: bool = False
    is_identifier: bool = False
    display_order: int = 0
    column_id: Optional[str] = None

    @field_validator("slug")
    @classmethod
    def _slug(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        normalized = value.strip().lower()
        if not SLUG_PATTERN.match(normalized):
            raise ValueError("slug must be lowercase alphanumeric with hyphens")
        return normalized


class EntityWriteRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    slug: Optional[str] = Field(default=None, max_length=64)
    plural_name: Optional[str] = Field(default=None, max_length=160)
    description: Optional[str] = Field(default=None, max_length=4000)
    icon: str = Field(default="layers", max_length=32)
    dataset_id: Optional[str] = None
    dataset_version_id: Optional[str] = None
    identity_property_slug: Optional[str] = None
    identity_confirmed: bool = False
    properties: list[PropertyInput] = Field(default_factory=list)

    @field_validator("slug")
    @classmethod
    def _slug(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        normalized = value.strip().lower()
        if not SLUG_PATTERN.match(normalized):
            raise ValueError("slug must be lowercase alphanumeric with hyphens")
        return normalized


class EntityPatchRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    plural_name: Optional[str] = Field(default=None, max_length=160)
    description: Optional[str] = Field(default=None, max_length=4000)
    icon: Optional[str] = Field(default=None, max_length=32)
    dataset_id: Optional[str] = None
    dataset_version_id: Optional[str] = None
    identity_property_slug: Optional[str] = None
    identity_confirmed: Optional[bool] = None
    properties: Optional[list[PropertyInput]] = None
    status: Optional[Literal["active", "archived"]] = None


class RelationshipWriteRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    inverse_name: Optional[str] = Field(default=None, max_length=160)
    cardinality: Literal["one_to_one", "one_to_many", "many_to_one"]
    source_entity_type_id: str
    target_entity_type_id: str
    source_property_id: str
    target_property_id: str
    description: Optional[str] = Field(default=None, max_length=4000)


class RelationshipPatchRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    inverse_name: Optional[str] = Field(default=None, max_length=160)
    cardinality: Optional[Literal["one_to_one", "one_to_many", "many_to_one"]] = None
    source_property_id: Optional[str] = None
    target_property_id: Optional[str] = None
    description: Optional[str] = Field(default=None, max_length=4000)
    status: Optional[Literal["active", "archived"]] = None


class MetricWriteRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    slug: Optional[str] = Field(default=None, max_length=64)
    description: Optional[str] = Field(default=None, max_length=4000)
    entity_type_id: str
    aggregation: Literal["count", "count_distinct", "sum", "average", "min", "max"]
    measure_property_id: Optional[str] = None
    filters: list[MetricFilterInput] = Field(default_factory=list)
    unit: Optional[str] = Field(default=None, max_length=40)
    currency_property_id: Optional[str] = None
    null_treatment: Literal["skip", "treat_as_zero"] = "skip"
    definition_status: Literal["executable", "definition_only"] = "executable"

    @field_validator("slug")
    @classmethod
    def _slug(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        normalized = value.strip().lower()
        if not SLUG_PATTERN.match(normalized):
            raise ValueError("slug must be lowercase alphanumeric with hyphens")
        return normalized


class MetricPatchRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = Field(default=None, max_length=4000)
    aggregation: Optional[Literal["count", "count_distinct", "sum", "average", "min", "max"]] = None
    measure_property_id: Optional[str] = None
    filters: Optional[list[MetricFilterInput]] = None
    unit: Optional[str] = Field(default=None, max_length=40)
    currency_property_id: Optional[str] = None
    null_treatment: Optional[Literal["skip", "treat_as_zero"]] = None
    definition_status: Optional[Literal["executable", "definition_only"]] = None
    status: Optional[Literal["draft", "active", "archived"]] = None


class MappingMigrateRequest(BaseModel):
    dataset_version_id: str


class PublishRequest(BaseModel):
    notes: Optional[str] = Field(default=None, max_length=2000)


class OntologyPatchRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = Field(default=None, max_length=4000)


class PropertyMappingSchema(BaseModel):
    column_id: str
    column_name: Optional[str] = None
    original_type: Optional[str] = None
    inferred_type: Optional[str] = None
    dataset_id: str
    dataset_version_id: str
    mapping_status: str
    compatible: Optional[bool] = None


class PropertySchema(BaseModel):
    id: str
    name: str
    slug: str
    description: Optional[str]
    semantic_type: str
    required: bool
    is_identifier: bool
    display_order: int
    mapping: Optional[PropertyMappingSchema] = None


class DatasetMappingSchema(BaseModel):
    dataset_id: str
    dataset_name: Optional[str] = None
    dataset_slug: Optional[str] = None
    dataset_version_id: str
    version_number: Optional[int] = None
    current_version_id: Optional[str] = None
    newer_version_available: bool = False
    availability: Optional[str] = None
    mapping_status: str
    schema_notes: Optional[str] = None


class EntitySummary(BaseModel):
    id: str
    slug: str
    name: str
    plural_name: str
    description: Optional[str]
    icon: str
    status: str
    identity_property_id: Optional[str]
    identity_confirmed: bool
    mapping_status: Optional[str] = None
    dataset_id: Optional[str] = None


class EntityDetail(EntitySummary):
    properties: list[PropertySchema]
    dataset_mapping: Optional[DatasetMappingSchema] = None


class RelationshipSchema(BaseModel):
    id: str
    name: str
    inverse_name: Optional[str]
    cardinality: str
    source_entity_type_id: str
    target_entity_type_id: str
    source_property_id: str
    target_property_id: str
    description: Optional[str]
    status: str
    validation_status: str
    source_entity_name: Optional[str] = None
    target_entity_name: Optional[str] = None


class MetricSchema(BaseModel):
    id: str
    name: str
    slug: str
    description: Optional[str]
    entity_type_id: str
    entity_name: Optional[str] = None
    aggregation: str
    measure_property_id: Optional[str]
    filters: list[dict[str, Any]]
    unit: Optional[str]
    currency_property_id: Optional[str]
    null_treatment: str
    status: str
    validation_status: str
    definition_status: str = "executable"
    executable: bool = False
    execution_note: str = "Published revisions are executed by the Intelligence engine when data is available."


class ValidationFinding(BaseModel):
    scope: Literal["structural", "mapping", "data"]
    status: Literal["pass", "fail", "not_evaluated", "unavailable"]
    severity: Literal["info", "warning", "error"]
    message: str
    entity_type_id: Optional[str] = None
    relationship_id: Optional[str] = None
    metric_id: Optional[str] = None
    dataset_version_id: Optional[str] = None
    counts: dict[str, int] = Field(default_factory=dict)
    evaluated_at: datetime


class ValidationReport(BaseModel):
    overall_status: Literal["valid", "invalid", "unverified", "needs_review"]
    structural_status: str
    mapping_status: str
    data_status: str
    findings: list[ValidationFinding]
    evaluated_at: datetime
    notes: list[str] = Field(default_factory=list)


class GraphNode(BaseModel):
    id: str
    slug: str
    name: str
    mapping_status: Optional[str]
    identity_confirmed: bool
    status: str


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    name: str
    cardinality: str
    validation_status: str


class OntologyGraph(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class RevisionSummary(BaseModel):
    id: str
    revision_number: int
    validation_status: str
    notes: Optional[str]
    published_by: Optional[str]
    published_at: datetime


class RevisionDetail(RevisionSummary):
    snapshot: dict[str, Any]


class SemanticContext(BaseModel):
    workspace_id: str
    ontology_id: str
    status: Literal["published", "unpublished"]
    published_revision: Optional[int]
    ontology_revision_id: Optional[str] = None
    consumption_note: str
    untrusted_author_fields: list[str]
    entities: list[dict[str, Any]]
    relationships: list[dict[str, Any]]
    metrics: list[dict[str, Any]]
    data_availability: dict[str, str]
    limitations: list[str]


class OntologyDocument(BaseModel):
    id: str
    workspace_id: str
    name: str
    description: Optional[str]
    current_revision: int
    current_revision_id: Optional[str]
    working_draft: bool
    consumption_note: str
    entities: list[EntityDetail]
    relationships: list[RelationshipSchema]
    metrics: list[MetricSchema]
    created_at: datetime
    updated_at: datetime
