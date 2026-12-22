from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.workspaces.schemas import SLUG_PATTERN

FilterOperator = Literal["eq", "neq", "contains", "gt", "gte", "lt", "lte", "is_null", "is_not_null"]
ChartType = Literal["kpi", "line", "bar", "bar_horizontal", "table", "bar_stacked", "heatmap"]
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
    split_by_property_id: Optional[str] = None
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
    split: Optional[str] = None
    value: Optional[str] = None
    matching_row_count: int = 0
    null_count: int = 0
    evaluated_row_count: int = 0
    currency: Optional[str] = None
    # Days with rows inside a time bucket. None for categories and for sources that aggregate remotely.
    recorded_days: Optional[int] = None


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
    # Days inside the requested range that have rows in the source, and how much of the source's whole range has rows.
    recorded_days: Optional[int] = None
    recorded_share: Optional[float] = None


PeriodPreset = Literal["7d", "28d", "91d", "364d", "all"]
CompareWith = Literal["none", "previous_period", "previous_year"]


class AnalysisRequest(AnalyticalQuery):
    """A metric query plus the questions people ask about it."""

    period: Optional[PeriodPreset] = None
    compare: CompareWith = "none"
    drivers_property_id: Optional[str] = None
    population: Literal["series", "records"] = "series"


class RelationshipRequest(BaseModel):
    x: AnalyticalQuery
    y: AnalyticalQuery


class Period(BaseModel):
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    days: Optional[int] = None
    data_from: Optional[date] = None
    data_through: Optional[date] = None


class Comparison(BaseModel):
    status: Literal["ok", "not_requested", "not_comparable"] = "not_requested"
    basis: CompareWith = "none"
    reason: Optional[str] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    previous_value: Optional[str] = None
    change: Optional[str] = None
    change_pct: Optional[float] = None
    limitations: list[str] = Field(default_factory=list)


class Driver(BaseModel):
    key: str
    current: Optional[str] = None
    previous: Optional[str] = None
    change: Optional[str] = None
    share_of_total: Optional[float] = None


class Drivers(BaseModel):
    status: Literal["ok", "unavailable"] = "ok"
    message: Optional[str] = None
    property_id: str
    property_name: str
    additive: bool = True
    groups: list[Driver] = Field(default_factory=list)


class SeriesAnomaly(BaseModel):
    key: str
    label: str
    split: Optional[str] = None
    value: float
    expected: float
    times_typical: float


class StatisticsBlock(BaseModel):
    status: Literal["ok", "insufficient_data", "unsupported"]
    message: Optional[str] = None
    population: Optional[str] = None
    summary: Optional[dict[str, Optional[float]]] = None
    histogram: list[dict[str, float]] = Field(default_factory=list)
    moving_window: Optional[int] = None
    moving_average: list[dict[str, Any]] = Field(default_factory=list)
    trend: Optional[dict[str, Any]] = None
    anomalies: Optional[list[SeriesAnomaly]] = None
    anomaly_note: Optional[str] = None
    excluded_partial: list[str] = Field(default_factory=list)


class Insight(BaseModel):
    """A calculated observation. It never states a cause and never carries a risk score."""

    id: str
    type: Literal["period_change", "unusual_observation", "largest_driver", "concentration", "reporting_gap"]
    title: str
    metric_id: str
    metric_name: Optional[str] = None
    observed: str
    basis: str
    method: str
    query: AnalyticalQuery
    execution_mode: ExecutionMode
    source: Optional[str] = None
    observed_at: datetime
    limitations: list[str] = Field(default_factory=list)


class AnalysisResponse(BaseModel):
    result: AnalyticalResult
    period: Period
    comparison: Comparison
    previous: Optional[AnalyticalResult] = None
    drivers: Optional[Drivers] = None
    statistics: StatisticsBlock
    insights: list[Insight] = Field(default_factory=list)
    query: AnalyticalQuery


class RelationshipResponse(BaseModel):
    status: Literal["ok", "insufficient_data", "unavailable"]
    message: Optional[str] = None
    x: AnalyticalResult
    y: AnalyticalResult
    points: list[dict[str, Any]] = Field(default_factory=list)
    unmatched: int = 0
    correlation: Optional[float] = None
    reading: Optional[str] = None
    limitations: list[str] = Field(default_factory=list)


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
    source_rows: Optional[int] = None  # rows in the mapped local version, None for connected sources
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
