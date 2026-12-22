"""Analytical provider boundary. Connected sources are reached through the Integration Control Plane."""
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


def provider_for_availability(availability: str, storage_kind: str) -> tuple[str, bool, str | None]:
    if availability == "available" and storage_kind == "local_file":
        return LocalBoundedProvider.id, True, None
    if availability == "available" and storage_kind == "connection_asset":
        return "connection_adapter", True, None
    if availability == "registered_not_connected":
        return "databricks_sql", False, "Authorized Azure/Databricks data is not connected."
    if availability == "missing_local_file":
        return LocalBoundedProvider.id, False, "The pinned local dataset file is missing."
    return "unavailable", False, f"No analytical provider is available ({availability})."
