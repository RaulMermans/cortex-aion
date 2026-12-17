"""Analytical provider boundary. Azure/Databricks providers are not implemented here."""
from __future__ import annotations

from typing import Any, Protocol


class AnalyticalProvider(Protocol):
    id: str

    def available(self) -> bool:
        ...


class LocalBoundedProvider:
    id = "local_bounded"

    def available(self) -> bool:
        return True


class DatabricksSqlProvider:
    """Future Track A aggregate provider. Agent tools keep calling IntelligenceService; this is not a second tool."""

    id = "databricks_sql"

    def available(self) -> bool:
        return False


class AzureAggregateProvider:
    id = "azure_aggregates"

    def available(self) -> bool:
        return False


def provider_for_availability(availability: str, storage_kind: str) -> tuple[str, bool, str | None]:
    if availability == "available" and storage_kind == "local_file":
        return LocalBoundedProvider.id, True, None
    if availability == "available" and storage_kind == "connection_asset":
        return "connection_adapter", True, None
    if availability == "registered_not_connected":
        return DatabricksSqlProvider.id, False, "Authorized Azure/Databricks data is not connected."
    if availability == "missing_local_file":
        return LocalBoundedProvider.id, False, "The pinned local dataset file is missing."
    return "unavailable", False, f"No analytical provider is available ({availability})."
