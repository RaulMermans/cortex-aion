from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.schemas import WorkspaceModuleState
from app.workspaces.models import ALLOWED_ICONS, CONFIGURATION_VERSION

SLUG_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$")
HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")
WIDGET_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,62}$")


class DataProviderRef(BaseModel):
    kind: Literal[
        "not_configured",
        "configured_unverified",
        "explicit_demo",
        "historical_evidence",
        "unavailable",
        "verified_available",
    ] = "not_configured"
    reference: Optional[str] = Field(default=None, max_length=200)
    notes: Optional[str] = Field(default=None, max_length=500)


class AgentProviderRef(BaseModel):
    kind: Literal["not_configured", "configured_unverified"] = "not_configured"
    project_reference: Optional[str] = Field(
        default=None,
        max_length=200,
        description="Non-secret Foundry project label. Never a credential.",
    )


class WorkspacePreferences(BaseModel):
    default_landing: str = "overview"
    density: Literal["comfortable", "compact"] = "comfortable"


class TerminologyOverrides(BaseModel):
    customer: Optional[str] = Field(default=None, max_length=40)
    transaction: Optional[str] = Field(default=None, max_length=40)
    location: Optional[str] = Field(default=None, max_length=40)
    offering: Optional[str] = Field(default=None, max_length=40)


PresetId = Literal["executive", "finance", "operations", "analyst"]


class DashboardWidget(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=2, max_length=64)
    type: Literal[
        "metric",
        "metric_breakdown",
        "metric_trend",
        "metric_distribution",
        "pipeline_summary",
        "saved_views",
        "quality_summary",
        "connection_summary",
        "recent_investigations",
        "pending_approvals",
    ]
    metric_id: Optional[str] = Field(default=None, max_length=36)
    title: Optional[str] = Field(default=None, max_length=80)
    route: Optional[str] = None
    component: Optional[str] = None

    @field_validator("id")
    @classmethod
    def _id(cls, value: str) -> str:
        if not WIDGET_ID.match(value):
            raise ValueError("widget id must be a stable lowercase identifier")
        return value


class DashboardConfiguration(BaseModel):
    # A preset is built from the published metrics each time, so it stores no widgets.
    preset: Optional[PresetId] = None
    widgets: list[DashboardWidget] = Field(default_factory=list)


class OnboardingState(BaseModel):
    skipped_steps: list[str] = Field(default_factory=list, max_length=12)
    dismissed: bool = False


class WorkspaceConfiguration(BaseModel):
    version: int = CONFIGURATION_VERSION
    enabled_modules: list[str]
    module_order: list[str] = Field(default_factory=list)
    data_provider: DataProviderRef = Field(default_factory=DataProviderRef)
    agent_provider: AgentProviderRef = Field(default_factory=AgentProviderRef)
    metadata: dict[str, str] = Field(default_factory=dict)
    preferences: WorkspacePreferences = Field(default_factory=WorkspacePreferences)
    enabled_actions: Optional[list[str]] = None
    terminology: TerminologyOverrides = Field(default_factory=TerminologyOverrides)
    dashboard: DashboardConfiguration = Field(default_factory=DashboardConfiguration)
    onboarding: OnboardingState = Field(default_factory=OnboardingState)
    template_id: Optional[str] = Field(default=None, max_length=40)
    template_version: Optional[int] = None

    @field_validator("metadata")
    @classmethod
    def _bounded_metadata(cls, value: dict[str, str]) -> dict[str, str]:
        if len(value) > 20:
            raise ValueError("metadata is limited to 20 keys")
        for key, item in value.items():
            if len(key) > 40 or len(item) > 200:
                raise ValueError("metadata keys and values are too long")
        return value


class WorkspaceDisplayPreferences(BaseModel):
    default_landing: str = "overview"
    density: Literal["comfortable", "compact"] = "comfortable"
    dashboard: DashboardConfiguration = Field(default_factory=DashboardConfiguration)
    source: Literal["workspace", "user"] = "workspace"


class WorkspaceVisual(BaseModel):
    icon: str = "building"
    accent_color: str = "#f84800"
    short_label: Optional[str] = Field(default=None, max_length=8)

    @field_validator("icon")
    @classmethod
    def _icon(cls, value: str) -> str:
        if value not in ALLOWED_ICONS:
            raise ValueError("icon is not in the allowed set")
        return value

    @field_validator("accent_color")
    @classmethod
    def _color(cls, value: str) -> str:
        if not HEX_COLOR.match(value):
            raise ValueError("accent_color must be #RRGGBB")
        return value.lower()


class WorkspaceCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str = Field(min_length=2, max_length=64)
    industry: str = Field(min_length=2, max_length=64)
    description: Optional[str] = Field(default=None, max_length=2000)
    kind: Literal["enterprise", "synthetic", "general"] = "general"
    template: Literal["general", "retail", "hospitality", "blank"] = "general"
    visual: WorkspaceVisual = Field(default_factory=WorkspaceVisual)
    enabled_modules: Optional[list[str]] = None

    @field_validator("slug")
    @classmethod
    def _slug(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not SLUG_PATTERN.match(normalized):
            raise ValueError("slug must be lowercase alphanumeric with hyphens")
        return normalized

    @field_validator("industry")
    @classmethod
    def _industry(cls, value: str) -> str:
        return value.strip().lower()


class WorkspaceUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    industry: Optional[str] = Field(default=None, min_length=2, max_length=64)
    visual: Optional[WorkspaceVisual] = None


class WorkspaceConfigurationPatch(BaseModel):
    enabled_modules: Optional[list[str]] = None
    module_order: Optional[list[str]] = None
    data_provider: Optional[DataProviderRef] = None
    agent_provider: Optional[AgentProviderRef] = None
    metadata: Optional[dict[str, str]] = None
    preferences: Optional[WorkspacePreferences] = None
    enabled_actions: Optional[list[str]] = None
    terminology: Optional[TerminologyOverrides] = None
    dashboard: Optional[DashboardConfiguration] = None
    onboarding: Optional[OnboardingState] = None


class UserPreferencePatch(BaseModel):
    default_landing: Optional[str] = None
    density: Optional[Literal["comfortable", "compact"]] = None
    dashboard: Optional[DashboardConfiguration] = None
    restore_dashboard: bool = False


class TemplateApplyRequest(BaseModel):
    template_id: Literal["blank", "retail", "hospitality", "general"]
    confirm: bool = False


class ProviderReadiness(BaseModel):
    kind: str
    label: str
    connected: bool
    notes: str


class WorkspaceSummary(BaseModel):
    id: str
    slug: str
    name: str
    description: Optional[str]
    industry: str
    kind: str
    status: Literal["active", "archived"]
    icon: str
    accent_color: str
    short_label: Optional[str]
    configuration_version: int
    created_at: datetime
    updated_at: datetime
    archived_at: Optional[datetime]
    role: Optional[str] = None


class ResolvedTerminology(BaseModel):
    customer: str
    transaction: str
    location: str
    offering: str
    source: dict[str, str] = Field(default_factory=dict)


class WorkspaceDetail(WorkspaceSummary):
    configuration: WorkspaceConfiguration
    modules: list[WorkspaceModuleState]
    data_provider: ProviderReadiness
    agent_provider: ProviderReadiness
    seed_key: Optional[str] = None
    terminology: ResolvedTerminology
    user_preferences: WorkspaceDisplayPreferences


class WorkspacesResponse(BaseModel):
    workspaces: list[WorkspaceSummary]
    persistence: Literal["sqlite"] = "sqlite"


class WorkspaceContext(BaseModel):
    workspace_id: str
    workspace_slug: str
    workspace_name: str
    industry: str
    configuration_version: int
    enabled_modules: list[str]
    data_provider_availability: str
    agent_provider_availability: str
    active_module: Optional[str] = None
    active_route: Optional[str] = None


class PreferencesResponse(BaseModel):
    identity_id: str
    identity_name: str
    preferred_workspace_id: Optional[str] = None
    preferred_workspace_slug: Optional[str] = None


class PreferencesPatch(BaseModel):
    preferred_workspace_id: Optional[str] = None


class TemplateSummary(BaseModel):
    id: str
    version: int
    name: str
    description: str
    industry: str
    recommended_modules: list[str]
    terminology: TerminologyOverrides
    dashboard: DashboardConfiguration
    suggested_source_categories: list[str]
    onboarding_checklist: list[str]
    ontology_suggestions: list[dict[str, Any]]
    synthetic_demo: bool = False
