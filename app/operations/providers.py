"""Read-only operational telemetry providers. No Azure SDK or network calls."""
from __future__ import annotations

from typing import Any, Protocol

from app.operations.schemas import ProviderHealthItem


class OperationsTelemetryProvider(Protocol):
    id: str

    def list_pipelines(self, workspace_id: str) -> list[dict[str, Any]]:
        ...

    def get_pipeline(self, workspace_id: str, pipeline_id: str) -> dict[str, Any] | None:
        ...

    def list_runs(self, workspace_id: str, pipeline_id: str | None = None) -> list[dict[str, Any]]:
        ...

    def get_run(self, workspace_id: str, run_id: str) -> dict[str, Any] | None:
        ...

    def get_pipeline_topology(self, workspace_id: str, pipeline_id: str) -> dict[str, Any] | None:
        ...

    def get_asset_lineage(self, workspace_id: str, asset_id: str | None = None) -> dict[str, Any] | None:
        ...

    def get_quality_observations(self, workspace_id: str) -> list[dict[str, Any]]:
        ...

    def get_provider_health(self, workspace_id: str) -> list[ProviderHealthItem]:
        ...


class UnconnectedAzureMonitorProvider:
    """Future ADF / Databricks / Azure Monitor adapter. Never claims verified_live."""

    id = "azure_monitor"

    def list_pipelines(self, workspace_id: str) -> list[dict[str, Any]]:
        return []

    def get_pipeline(self, workspace_id: str, pipeline_id: str) -> dict[str, Any] | None:
        return None

    def list_runs(self, workspace_id: str, pipeline_id: str | None = None) -> list[dict[str, Any]]:
        return []

    def get_run(self, workspace_id: str, run_id: str) -> dict[str, Any] | None:
        return None

    def get_pipeline_topology(self, workspace_id: str, pipeline_id: str) -> dict[str, Any] | None:
        return None

    def get_asset_lineage(self, workspace_id: str, asset_id: str | None = None) -> dict[str, Any] | None:
        return None

    def get_quality_observations(self, workspace_id: str) -> list[dict[str, Any]]:
        return []

    def get_provider_health(self, workspace_id: str) -> list[ProviderHealthItem]:
        return [
            ProviderHealthItem(
                id="azure.data_factory.monitor",
                title="Azure Data Factory monitoring",
                implementation_status="stub",
                configuration_status="not_configured",
                connectivity="unverified",
                provenance="unavailable",
                notes="Live ADF monitoring stays unconfigured. Authorized observations use the Integration Control Plane when a connection is verified.",
            ),
            ProviderHealthItem(
                id="azure.databricks.jobs",
                title="Azure Databricks jobs telemetry",
                implementation_status="stub",
                configuration_status="reference_only",
                connectivity="unverified",
                provenance="unavailable",
                notes="Databricks job APIs are not called. Historical notebook evidence is separate.",
            ),
            ProviderHealthItem(
                id="azure.monitor",
                title="Azure Monitor",
                implementation_status="stub",
                configuration_status="not_configured",
                connectivity="unverified",
                provenance="unavailable",
                notes="Azure Monitor is not queried in this sprint.",
            ),
        ]
