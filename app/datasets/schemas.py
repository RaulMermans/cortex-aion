from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from app.datasets.models import SECRET_KEYS
from app.workspaces.schemas import SLUG_PATTERN


class ExternalConfig(BaseModel):
    """Safe, non-secret external location metadata."""

    kind: Literal["azure_data_lake", "azure_databricks", "other"]
    logical_name: Optional[str] = Field(default=None, max_length=160)
    container: Optional[str] = Field(default=None, max_length=120)
    relative_path: Optional[str] = Field(default=None, max_length=400)
    format: Optional[str] = Field(default=None, max_length=40)
    provider_configuration_ref: Optional[str] = Field(default=None, max_length=200)
    catalog: Optional[str] = Field(default=None, max_length=120)
    schema_name: Optional[str] = Field(default=None, max_length=120, alias="schema")
    table: Optional[str] = Field(default=None, max_length=160)

    model_config = {"populate_by_name": True}

    @model_validator(mode="after")
    def _no_secrets_or_urls(self) -> "ExternalConfig":
        payload = self.model_dump(by_alias=True)
        for key, value in payload.items():
            if key.lower() in SECRET_KEYS:
                raise ValueError("External configuration must not include secrets.")
            if isinstance(value, str):
                lowered = value.lower()
                if "http://" in lowered or "https://" in lowered or "sig=" in lowered:
                    raise ValueError("External configuration must not include URLs or signed tokens.")
                if any(token in lowered for token in ("secret", "password", "accountkey", "sharedaccess")):
                    raise ValueError("External configuration must not include credentials.")
        if self.kind == "azure_data_lake" and not (self.container or self.relative_path or self.logical_name):
            raise ValueError("Azure Data Lake references need a logical name, container or relative path.")
        if self.kind == "azure_databricks" and not (self.table or self.logical_name):
            raise ValueError("Databricks references need a table name or logical name.")
        return self


class DeclaredColumn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    declared_type: Optional[str] = Field(default=None, max_length=80)
    description: Optional[str] = Field(default=None, max_length=500)
    nullable: Optional[bool] = None


class SourceCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: Optional[str] = Field(default=None, max_length=2000)
    source_type: Literal["local_upload", "local_fixture", "azure_data_lake", "azure_databricks", "other_external"]
    provider_kind: Literal["local_file", "synthetic_fixture", "external_reference"]
    configuration: dict[str, Any] = Field(default_factory=dict)
    external: Optional[ExternalConfig] = None

    @field_validator("configuration")
    @classmethod
    def _safe_configuration(cls, value: dict[str, Any]) -> dict[str, Any]:
        if len(value) > 30:
            raise ValueError("configuration is limited to 30 keys")
        for key, item in value.items():
            if key.lower() in SECRET_KEYS:
                raise ValueError("configuration must not include secrets")
            if not isinstance(item, (str, int, float, bool, type(None))):
                raise ValueError("configuration values must be scalars")
            if isinstance(item, str) and len(item) > 400:
                raise ValueError("configuration values are too long")
            if isinstance(item, str) and ("http://" in item.lower() or "https://" in item.lower()):
                raise ValueError("configuration must not include URLs")
        return value


class SourcePatchRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = Field(default=None, max_length=2000)
    status: Optional[Literal["active", "archived"]] = None


class DatasetCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    slug: Optional[str] = Field(default=None, min_length=2, max_length=64)
    description: Optional[str] = Field(default=None, max_length=4000)
    source_id: Optional[str] = None
    source: Optional[SourceCreateRequest] = None
    format: Literal["csv", "json", "parquet", "unknown"] = "unknown"
    classification: Literal["public", "internal", "confidential", "restricted"] = "internal"
    declared_columns: list[DeclaredColumn] = Field(default_factory=list)
    data_policy_acknowledged: bool = False

    @field_validator("slug")
    @classmethod
    def _slug(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        normalized = value.strip().lower()
        if not SLUG_PATTERN.match(normalized):
            raise ValueError("slug must be lowercase alphanumeric with hyphens")
        return normalized


class DatasetPatchRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = Field(default=None, max_length=4000)
    classification: Optional[Literal["public", "internal", "confidential", "restricted"]] = None


class PreviewFilter(BaseModel):
    column: str = Field(min_length=1, max_length=200)
    operator: Literal["eq", "neq", "contains", "gt", "gte", "lt", "lte", "is_null", "is_not_null"]
    value: Optional[Any] = None


class PreviewRequest(BaseModel):
    version_id: Optional[str] = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=25, ge=1, le=100)
    search: Optional[str] = Field(default=None, max_length=200)
    sort_by: Optional[str] = Field(default=None, max_length=200)
    sort_dir: Literal["asc", "desc"] = "asc"
    columns: Optional[list[str]] = None
    filters: list[PreviewFilter] = Field(default_factory=list)


class ContractRuleInput(BaseModel):
    id: Optional[str] = Field(default=None, max_length=64)
    kind: Literal["required_column", "expected_type", "non_null", "unique", "numeric_range", "allowed_values"]
    column: str = Field(min_length=1, max_length=200)
    expected_type: Optional[str] = None
    minimum: Optional[float] = None
    maximum: Optional[float] = None
    values: Optional[list[str]] = None


class ContractCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    rules: list[ContractRuleInput] = Field(min_length=1)


class ValidateRequest(BaseModel):
    contract_id: Optional[str] = None
    version_id: Optional[str] = None
    rules: Optional[list[ContractRuleInput]] = None


class ColumnSchema(BaseModel):
    id: str
    name: str
    ordinal: int
    original_type: Optional[str]
    inferred_type: str
    inference_origin: str
    nullable: Optional[bool]
    description: Optional[str]
    potential_identifier: bool
    inference_confidence: Optional[float]
    inference_notes: Optional[str]


class ProvenanceSchema(BaseModel):
    kind: str
    notes: str
    details: dict[str, Any] = Field(default_factory=dict)


class VersionSummary(BaseModel):
    id: str
    version_number: int
    schema_version: int
    content_hash: Optional[str]
    size_bytes: Optional[int]
    row_count: Optional[int]
    column_count: Optional[int]
    storage_reference: Optional[str]
    original_filename: Optional[str]
    provenance: ProvenanceSchema
    validation_status: str
    availability: str
    created_at: datetime
    is_current: bool = False


class SourceSummary(BaseModel):
    id: str
    workspace_id: str
    name: str
    description: Optional[str]
    source_type: str
    provider_kind: str
    configuration_version: int
    configuration: dict[str, Any]
    status: str
    created_at: datetime
    updated_at: datetime
    dataset_count: int = 0


class DatasetSummary(BaseModel):
    id: str
    workspace_id: str
    source_id: str
    source_name: str
    name: str
    slug: str
    description: Optional[str]
    format: str
    classification: str
    status: str
    availability: str
    provenance_kind: str
    current_version_id: Optional[str]
    current_version_number: Optional[int]
    row_count: Optional[int]
    column_count: Optional[int]
    created_at: datetime
    updated_at: datetime
    archived_at: Optional[datetime]


class CatalogStatistics(BaseModel):
    dataset_count: int
    available_count: int
    registered_not_connected_count: int
    archived_count: int
    source_count: int


class DatasetDetail(DatasetSummary):
    current_version: Optional[VersionSummary] = None
    warnings: list[str] = Field(default_factory=list)


class SchemaResponse(BaseModel):
    dataset_id: str
    version_id: str
    availability: str
    columns: list[ColumnSchema]
    notes: Optional[str] = None


class SchemaDiff(BaseModel):
    added: list[str]
    removed: list[str]
    type_changed: list[dict[str, str]]


class ContractSummary(BaseModel):
    id: str
    dataset_id: str
    name: str
    revision: int
    rules: list[dict[str, Any]]
    created_at: datetime
    updated_at: datetime
    latest_validation: Optional[dict[str, Any]] = None
