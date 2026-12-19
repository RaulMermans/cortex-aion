from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class WidgetResult(BaseModel):
    id: str
    type: str
    title: str
    status: Literal["ok", "unavailable", "empty", "stale"]
    message: Optional[str] = None
    provenance: Optional[str] = None
    payload: dict[str, Any] = Field(default_factory=dict)


class DashboardResponse(BaseModel):
    workspace_id: str
    widgets: list[WidgetResult]
    configuration_source: Literal["workspace", "user"] = "workspace"


class OnboardingStep(BaseModel):
    id: str
    title: str
    status: Literal["complete", "incomplete", "skipped", "blocked"]
    detail: str
    href: Optional[str] = None
    essential: bool = True


class OnboardingResponse(BaseModel):
    workspace_id: str
    ready: bool
    dismissed: bool
    steps: list[OnboardingStep]


class SavedBusinessView(BaseModel):
    id: str
    kind: Literal["analytical_view", "entity_segment"]
    name: str
    workspace_id: str
    ontology_revision_id: str
    uses_current_revision: bool
    stale: bool
    notes: list[str] = Field(default_factory=list)
    href: str


class SavedViewsResponse(BaseModel):
    workspace_id: str
    views: list[SavedBusinessView]


class IntegrationHubItem(BaseModel):
    provider_type: str
    display_name: str
    supported_capabilities: list[str]
    configuration_status: Literal[
        "not_configured",
        "registered_unverified",
        "connected_verified",
        "degraded",
        "unavailable",
        "disabled",
        "unsupported",
    ]
    verified_connectivity: str
    last_verified_at: Optional[str] = None
    workspace_connections: list[dict[str, Any]] = Field(default_factory=list)
    authorized_operations: list[str] = Field(default_factory=list)
    restrictions: list[str] = Field(default_factory=list)
    setup_requirements: list[str] = Field(default_factory=list)
    binding_ids: list[str] = Field(default_factory=list)


class IntegrationHubResponse(BaseModel):
    workspace_id: str
    live_integrations_enabled: bool
    providers: list[IntegrationHubItem]
    extension_notes: list[str]
