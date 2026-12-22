from __future__ import annotations

from dataclasses import dataclass, field
from time import monotonic
from typing import Any, Protocol

from app.integrations.errors import CapabilityUnsupported, ProviderTimeout, ProviderUnavailable
from app.integrations.schemas import AssetDetail, AssetSummary, SemanticQuerySpec


@dataclass
class AdapterContext:
    connection_id: str
    workspace_id: str
    provider_type: str
    binding_config: dict[str, Any]
    authorized_resources: list[str]
    capabilities: list[str]
    max_duration_ms: int
    max_result_bytes: int
    max_rows: int
    live_enabled: bool = False
    allow_compute: bool = False
    auth: str = "cli"
    # Whole-operation limit; max_duration_ms bounds each request inside it.
    deadline: float = field(default_factory=lambda: monotonic() + 60)

    def request_timeout(self) -> float:
        left = self.deadline - monotonic()
        if left <= 0:
            raise ProviderTimeout("The provider operation exceeded its time limit.")
        return max(1.0, min(left, self.max_duration_ms / 1000))


@dataclass
class AdapterResult:
    ok: bool
    capability: str
    data: dict[str, Any] = field(default_factory=dict)
    failure_category: str | None = None
    notes: str | None = None
    duration_ms: int | None = None
    labelled_synthetic: bool = False


class IntegrationAdapter(Protocol):
    provider_type: str

    def capabilities(self) -> list[str]:
        ...

    def verify(self, context: AdapterContext) -> AdapterResult:
        ...

    def discover(self, context: AdapterContext) -> list[AssetSummary]:
        ...

    def inspect(self, context: AdapterContext, asset_id: str) -> AssetDetail:
        ...

    def semantic_query(self, context: AdapterContext, asset_id: str, spec: SemanticQuerySpec) -> AdapterResult:
        ...

    def preview(self, context: AdapterContext, asset_id: str) -> AdapterResult:
        ...

    def operations(self, context: AdapterContext) -> AdapterResult:
        ...


class UnsupportedMixin:
    provider_type = "unknown"

    def capabilities(self) -> list[str]:
        return []

    def verify(self, context: AdapterContext) -> AdapterResult:
        raise CapabilityUnsupported("Verification is not implemented for this provider.")

    def discover(self, context: AdapterContext) -> list[AssetSummary]:
        raise CapabilityUnsupported("Discovery is not implemented for this provider.")

    def inspect(self, context: AdapterContext, asset_id: str) -> AssetDetail:
        raise CapabilityUnsupported("Inspection is not implemented for this provider.")

    def semantic_query(self, context: AdapterContext, asset_id: str, spec: SemanticQuerySpec) -> AdapterResult:
        raise CapabilityUnsupported("Semantic query is not implemented for this provider.")

    def preview(self, context: AdapterContext, asset_id: str) -> AdapterResult:
        raise CapabilityUnsupported("Preview is not implemented for this provider.")

    def operations(self, context: AdapterContext) -> AdapterResult:
        raise CapabilityUnsupported("Operational observations are not implemented for this provider.")


def require_live(context: AdapterContext, *, compute: bool = False) -> None:
    if not context.live_enabled:
        raise ProviderUnavailable("Live Azure integrations are disabled. Offline adapters remain available.")
    if compute and not context.allow_compute:
        raise ProviderUnavailable("This operation can start billable compute and is not enabled.")
