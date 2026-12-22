"""Data Hub domain constants. HTTP models live in schemas.py."""
from __future__ import annotations

from typing import Literal

SourceType = Literal[
    "local_upload",
    "local_fixture",
    "azure_data_lake",
    "azure_databricks",
    "other_external",
]
ProviderKind = Literal["local_file", "synthetic_fixture", "external_reference"]
DatasetFormat = Literal["csv", "json", "parquet", "unknown"]
Classification = Literal["public", "internal", "confidential", "restricted"]
DatasetStatus = Literal["active", "archived"]
SourceStatus = Literal["active", "archived"]
InferredType = Literal[
    "string",
    "integer",
    "decimal",
    "boolean",
    "date",
    "timestamp",
    "null",
    "unknown",
]
InferenceOrigin = Literal["source_native", "inferred", "declared", "unknown"]
ProvenanceKind = Literal[
    "synthetic_demo",
    "authorized_local_upload",
    "historical_documented",
    "external_unverified",
    "verified_live",
    "unavailable",
]
Availability = Literal[
    "available",
    "registered_not_connected",
    "missing_local_file",
    "unavailable",
]
ValidationStatus = Literal["accepted", "rejected", "not_applicable"]
ProfileStatus = Literal["complete", "unavailable", "missing_local_file"]
StatisticsKind = Literal["exact", "sample", "approximate", "unavailable"]
StorageKind = Literal["local_file", "connection_asset", "none"]
FilterOperator = Literal[
    "eq",
    "neq",
    "contains",
    "gt",
    "gte",
    "lt",
    "lte",
    "is_null",
    "is_not_null",
]
ContractRuleKind = Literal[
    "required_column",
    "expected_type",
    "non_null",
    "unique",
    "numeric_range",
    "allowed_values",
]
RuleResultStatus = Literal["pass", "fail", "not_evaluated"]

SUPPORTED_UPLOAD_FORMATS = frozenset({"csv", "json", "parquet"})
CSV_ENCODINGS = ("utf-8-sig", "utf-8")
CSV_DELIMITERS = (",", ";", "\t")
IDENTIFIER_RE = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"

SECRET_KEYS = frozenset(
    {
        "password",
        "secret",
        "token",
        "sas",
        "sas_token",
        "account_key",
        "connection_string",
        "signed_url",
        "access_key",
        "client_secret",
        "credential",
        "api_key",
    }
)
