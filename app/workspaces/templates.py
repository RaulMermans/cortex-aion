"""Configuration presets. Templates never create datasets, agents or dashboards."""
from __future__ import annotations

from app.modules.registry import CORE_MODULE_IDS, MODULES
from app.workspaces.models import CONFIGURATION_VERSION
from app.workspaces.schemas import (
    AgentProviderRef,
    DataProviderRef,
    WorkspaceConfiguration,
    WorkspacePreferences,
)

TEMPLATE_MODULES: dict[str, tuple[str, ...]] = {
    "blank": CORE_MODULE_IDS,
    "general": (
        "overview",
        "intelligence",
        "customers",
        "investigations",
        "data.hub",
        "data.connections",
        "data.ontology",
        "data.pipelines",
        "data.quality",
        "agent",
        "automations",
        "approvals",
        "settings",
    ),
    "retail": tuple(module.id for module in MODULES),
    "hospitality": (
        "overview",
        "intelligence",
        "customers",
        "investigations",
        "data.hub",
        "data.connections",
        "data.ontology",
        "data.pipelines",
        "data.quality",
        "agent",
        "automations",
        "approvals",
        "settings",
    ),
}


def configuration_for_template(
    template: str,
    *,
    data_provider: DataProviderRef | None = None,
    enabled_modules: list[str] | None = None,
) -> WorkspaceConfiguration:
    modules = list(enabled_modules) if enabled_modules is not None else list(TEMPLATE_MODULES[template])
    return WorkspaceConfiguration(
        version=CONFIGURATION_VERSION,
        enabled_modules=modules,
        data_provider=data_provider or DataProviderRef(),
        agent_provider=AgentProviderRef(),
        metadata={"template": template},
        preferences=WorkspacePreferences(),
    )
