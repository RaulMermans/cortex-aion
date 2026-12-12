"""Data providers wrap existing NYC 311 adapters; they do not ingest or transform."""
from __future__ import annotations

from typing import Any, Protocol

from app.domain import investigate
from app.schemas import Capability
from app.source import load_batch


class DataProvider(Protocol):
    id: str

    def capabilities(self) -> list[Capability]:
        ...

    def nyc311_investigation(self) -> dict[str, Any]:
        ...


class Nyc311DataProvider:
    """Uses `app.source.load_batch` so demo and azure stay on one code path."""

    id = "nyc311"

    def __init__(self, mode: str) -> None:
        self.mode = mode

    def capabilities(self) -> list[Capability]:
        if self.mode == "demo":
            nyc_state, nyc_prov, nyc_notes = (
                "demo",
                "synthetic_demo",
                "Synthetic closure-integrity fixture. Not municipal records.",
            )
        else:
            nyc_state, nyc_prov, nyc_notes = (
                "available",
                "live_azure",
                "Reads two configured historical Parquet parts. Failures return 503.",
            )
        return [
            Capability(
                id="workspace.engine",
                title="Workspace engine",
                state="available",
                provenance="n/a",
                notes="Persistent SQLite application state. Not the enterprise lakehouse.",
            ),
            Capability(
                id="data.hub",
                title="Data Hub",
                state="available",
                provenance="n/a",
                notes="Workspace-scoped dataset catalog, local onboarding and inspection. Azure is not required.",
            ),
            Capability(
                id="metrics.engine",
                title="Semantic analytics",
                state="available",
                provenance="n/a",
                notes="Bounded local execution of published metric definitions. Azure aggregation is not connected.",
            ),
            Capability(
                id="data.operations",
                title="Data operations visibility",
                state="available",
                provenance="n/a",
                notes=(
                    "Local, historical and synthetic operational evidence. Live Azure telemetry is not connected."
                ),
            ),
            Capability(
                id="workspace.retailsur",
                title="RetailSur enterprise lakehouse",
                state="historical",
                provenance="historical_documented",
                notes="Validated in Databricks. Not served by this API. No in-app financial KPIs.",
            ),
            Capability(
                id="investigation.nyc311",
                title="NYC 311 closure integrity (legacy)",
                state=nyc_state,  # type: ignore[arg-type]
                provenance=nyc_prov,  # type: ignore[arg-type]
                notes=nyc_notes + " Accessible on legacy routes only; not a default workspace.",
            ),
            Capability(
                id="agent.aion",
                title="Aion Agent",
                state="unavailable",
                provenance="planned",
                notes="Foundry-native agent is out of Sprint 02. Provider reports not_configured.",
            ),
        ]

    def nyc311_investigation(self) -> dict[str, Any]:
        silver, quarantine, provenance = load_batch()
        return {**investigate(silver, quarantine), "provenance": provenance}
