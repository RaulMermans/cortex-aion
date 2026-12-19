"""Normalize and validate workspace configuration without overwriting stored user values on read."""
from __future__ import annotations

from typing import Any

from app.modules.registry import MODULES, validate_enabled_modules, validate_module_order
from app.workspaces.errors import InvalidWorkspaceError
from app.workspaces.models import CONFIGURATION_VERSION
from app.workspaces.schemas import (
    DashboardConfiguration,
    DashboardWidget,
    OnboardingState,
    TerminologyOverrides,
    WorkspaceConfiguration,
    WorkspaceDisplayPreferences,
    WorkspacePreferences,
)
from app.workspaces.templates import default_dashboard_for

WIDGET_TYPES = frozenset(
    {
        "metric",
        "metric_breakdown",
        "quality_summary",
        "connection_summary",
        "recent_investigations",
        "pending_approvals",
    }
)
TERM_KEYS = ("customer", "transaction", "location", "offering")
LANDING_MODULES = {module.id for module in MODULES}


def default_widgets() -> list[DashboardWidget]:
    return [
        DashboardWidget(id="metric-primary", type="metric"),
        DashboardWidget(id="metric-breakdown", type="metric_breakdown"),
        DashboardWidget(id="quality", type="quality_summary"),
        DashboardWidget(id="connections", type="connection_summary"),
        DashboardWidget(id="investigations", type="recent_investigations"),
        DashboardWidget(id="approvals", type="pending_approvals"),
    ]


def normalize_configuration(raw: dict[str, Any] | WorkspaceConfiguration, *, industry: str = "general") -> WorkspaceConfiguration:
    payload = raw.model_dump() if isinstance(raw, WorkspaceConfiguration) else dict(raw or {})
    payload.setdefault("enabled_modules", [])
    payload["enabled_modules"] = validate_enabled_modules(list(payload.get("enabled_modules") or []))
    payload["module_order"] = validate_module_order(payload.get("module_order"), payload["enabled_modules"])
    preferences = dict(payload.get("preferences") or {})
    landing = preferences.get("default_landing") or "overview"
    if landing not in LANDING_MODULES:
        landing = "overview"
    preferences["default_landing"] = landing
    preferences.setdefault("density", "comfortable")
    payload["preferences"] = preferences
    terminology = dict(payload.get("terminology") or {})
    for key in TERM_KEYS:
        value = terminology.get(key)
        if value is None or value == "":
            terminology[key] = None
        elif not isinstance(value, str) or len(value) > 40:
            raise InvalidWorkspaceError("Terminology labels must be short display strings.")
    payload["terminology"] = terminology
    dashboard = payload.get("dashboard")
    if not dashboard:
        payload["dashboard"] = default_dashboard_for(industry).model_dump()
    else:
        payload["dashboard"] = validate_dashboard(DashboardConfiguration.model_validate(dashboard)).model_dump()
    onboarding = dict(payload.get("onboarding") or {})
    onboarding.setdefault("skipped_steps", [])
    onboarding.setdefault("dismissed", False)
    payload["onboarding"] = onboarding
    payload.setdefault("template_id", (payload.get("metadata") or {}).get("template"))
    payload.setdefault("template_version", 1 if payload.get("template_id") else None)
    payload["version"] = CONFIGURATION_VERSION
    return WorkspaceConfiguration.model_validate(payload)


def validate_dashboard(dashboard: DashboardConfiguration) -> DashboardConfiguration:
    if len(dashboard.widgets) > 12:
        raise InvalidWorkspaceError("Dashboard is limited to 12 widgets.")
    seen: set[str] = set()
    cleaned: list[DashboardWidget] = []
    for widget in dashboard.widgets:
        if widget.type not in WIDGET_TYPES:
            raise InvalidWorkspaceError(f"Unsupported dashboard widget type: {widget.type}")
        if widget.id in seen:
            raise InvalidWorkspaceError("Dashboard widget ids must be unique.")
        if widget.route or widget.component:
            raise InvalidWorkspaceError("Dashboard widgets cannot inject routes or components.")
        seen.add(widget.id)
        cleaned.append(widget)
    return DashboardConfiguration(widgets=cleaned)


def validate_terminology(overrides: TerminologyOverrides) -> TerminologyOverrides:
    data = overrides.model_dump()
    for key, value in data.items():
        if value is None:
            continue
        if not isinstance(value, str) or not value.strip() or len(value) > 40:
            raise InvalidWorkspaceError("Terminology labels must be 1–40 characters.")
        data[key] = value.strip()
    return TerminologyOverrides.model_validate(data)


def merge_user_preferences(
    workspace: WorkspaceConfiguration,
    user_raw: dict[str, Any] | None,
) -> WorkspaceDisplayPreferences:
    user = dict(user_raw or {})
    landing = user.get("default_landing") or workspace.preferences.default_landing
    if landing not in LANDING_MODULES:
        landing = workspace.preferences.default_landing
    density = user.get("density") or workspace.preferences.density
    if density not in {"comfortable", "compact"}:
        density = workspace.preferences.density
    dashboard = workspace.dashboard
    if user.get("dashboard"):
        dashboard = validate_dashboard(DashboardConfiguration.model_validate(user["dashboard"]))
    return WorkspaceDisplayPreferences(
        default_landing=landing,
        density=density,  # type: ignore[arg-type]
        dashboard=dashboard,
        source="user" if user else "workspace",
    )
