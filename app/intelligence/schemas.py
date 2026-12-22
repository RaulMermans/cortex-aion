from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.workspaces.schemas import SLUG_PATTERN

FilterOperator = Literal["eq", "neq", "contains", "gt", "gte", "lt", "lte", "is_null", "is_not_null"]
ChartType = Literal["kpi", "line", "bar", "bar_horizontal", "table"]
TimeGranularity = Literal["day", "week", "month"]
AnalyticalStatus = Literal[
    "ok",
    "empty",
    "undefined",
    "incomplete_definition",
    "invalid_metric",
    "unpublished",
    "missing_dataset",
    "provider_unavailable",
    "unverified_mapping",
    "filter_incompatible",
    "mixed_currency",
    "unresolved_currency",
    "limit_exceeded",
]

# Where a value came from, or why there is none. Uploaded files are none of live, historical or synthetic.
ExecutionMode = Literal["live", "historical", "synthetic", "uploaded", "definition_only", "unavailable", "blocked"]


class AnalyticalFilter(BaseModel):
    property_id: str
    operator: FilterOperator
    value: Optional[Any] = None


class AnalyticalQuery(BaseModel):
    metric_id: str
    ontology_revision_id: Optional[str] = None
    group_by_property_ids: list[str] = Field(default_factory=list, max_length=2)
    filters: list[AnalyticalFilter] = Field(default_factory=list, max_length=16)
    date_property_id: Optional[str] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    time_granularity: Optional[TimeGranularity] = None
    sort: Optional[Literal["value_asc", "value_desc", "key_asc", "key_desc"]] = None
    limit: Optional[int] = Field(default=None, ge=1, le=500)

    @field_validator("group_by_property_ids")
    @classmethod
    def _unique_groups(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("group_by_property_ids must be unique")
        return value


class BatchQueryRequest(BaseModel):
    queries: list[AnalyticalQuery] = Field(min_length=1, max_length=8)


class DrilldownRequest(AnalyticalQuery):
    group_key: Optional[str] = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=25, ge=1, le=100)


class ExportRequest(AnalyticalQuery):
    format: Literal["csv", "json"] = "json"


class GoldConnectRequest(BaseModel):
    agent_access: bool = False


class SeriesPoint(BaseModel):
    key: str
    label: str
    value: Optional[str] = None
    matching_row_count: int = 0
    null_count: int = 0
    evaluated_row_count: int = 0
    currency: Optional[str] = None


class AnalyticalProvenance(BaseModel):
    provider: str
    ontology_revision_id: Optional[str] = None
    ontology_revision_number: Optional[int] = None
    entity_type_id: Optional[str] = None
    dataset_id: Optional[str] = None
    dataset_version_id: Optional[str] = None
    content_hash: Optional[str] = None
    provenance_kind: Optional[str] = None
    availability: Optional[str] = None
    workspace_kind: Optional[str] = None
    connection_id: Optional[str] = None
    source_resource: Optional[str] = None
    source_version: Optional[str] = None
    observed_at: Optional[datetime] = None
    data_from: Optional[str] = None
    data_through: Optional[str] = None


class AnalyticalResult(BaseModel):
    metric_id: str
    metric_name: Optional[str] = None
    metric_slug: Optional[str] = None
    description: Optional[str] = None
    status: AnalyticalStatus
    execution_mode: ExecutionMode = "unavailable"
    reason_code: Optional[str] = None
    value: Optional[str] = None
    series: list[SeriesPoint] = Field(default_factory=list)
    unit: Optional[str] = None
    currency: Optional[str] = None
    aggregation: Optional[str] = None
    entity_type_id: Optional[str] = None
    ontology_revision_id: Optional[str] = None
    dataset_id: Optional[str] = None
    dataset_version_id: Optional[str] = None
    content_hash: Optional[str] = None
    applied_filters: list[dict[str, Any]] = Field(default_factory=list)
    source_row_count: Optional[int] = 0  # None when the provider aggregates and does not report it
    matching_row_count: int = 0
    evaluated_row_count: int = 0
    null_count: int = 0
    provenance: AnalyticalProvenance
    computed_at: datetime
    warnings: list[str] = Field(default_factory=list)
    message: Optional[str] = None
    definition_status: Optional[str] = None
    truncated: bool = False
    evidence_reference: Optional[str] = None


class CompatibleProperty(BaseModel):
    id: str
    name: str
    slug: str
    semantic_type: str


class PublishedMetric(BaseModel):
    id: str
    name: str
    slug: str
    description: Optional[str]
    entity_type_id: str
    entity_name: Optional[str] = None
    aggregation: str
    measure_property_id: Optional[str] = None
    filters: list[dict[str, Any]] = Field(default_factory=list)
    unit: Optional[str] = None
    currency_property_id: Optional[str] = None
    null_treatment: str = "skip"
    definition_status: str
    executable: bool
    status: str
    execution_mode: ExecutionMode = "unavailable"
    availability_reason: Optional[str] = None
    ontology_revision_id: Optional[str] = None
    compatible_dimensions: list[CompatibleProperty] = Field(default_factory=list)
    compatible_date_properties: list[CompatibleProperty] = Field(default_factory=list)


class OverviewResponse(BaseModel):
    workspace_id: str
    ontology_status: Literal["published", "unpublished"]
    ontology_revision_id: Optional[str] = None
    published_revision: Optional[int] = None
    kpis: list[AnalyticalResult]
    featured: Optional[AnalyticalResult] = None
    readiness: list[str] = Field(default_factory=list)
    next_action: Optional[str] = None


class ViewWriteRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    slug: Optional[str] = Field(default=None, max_length=64)
    description: Optional[str] = Field(default=None, max_length=4000)
    metric_id: str
    ontology_revision_id: Optional[str] = None
    query: AnalyticalQuery
    chart_type: ChartType = "kpi"

    @field_validator("slug")
    @classmethod
    def _slug(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        normalized = value.strip().lower()
        if not SLUG_PATTERN.match(normalized):
            raise ValueError("slug must be lowercase alphanumeric with hyphens")
        return normalized


class ViewPatchRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = Field(default=None, max_length=4000)
    metric_id: Optional[str] = None
    ontology_revision_id: Optional[str] = None
    query: Optional[AnalyticalQuery] = None
    chart_type: Optional[ChartType] = None
    status: Optional[Literal["active", "archived"]] = None
    adopt_current_revision: bool = False


class AnalyticalView(BaseModel):
    id: str
    workspace_id: str
    owner_identity_id: str
    slug: str
    name: str
    description: Optional[str]
    metric_id: str
    ontology_revision_id: str
    current_revision_id: Optional[str] = None
    uses_current_revision: bool = True
    query: dict[str, Any]
    chart_type: str
    status: str
    created_at: datetime
    updated_at: datetime
